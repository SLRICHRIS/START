import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .analytics import stages, usage_stats
from .config import Settings, settings
from .contracts import (
    STEPS,
    GovernanceBatch,
    IngestAck,
    InvoiceBatch,
    JourneyBatch,
    OutcomeBatch,
    RateBatch,
    UsageBatch,
)
from .database import make_engine, scope_session
from .governance import governance_stats
from .ingest import persist_batch
from .models import (
    APIKey,
    GovernanceObservation,
    Inference,
    Invoice,
    Journey,
    Outbox,
    Outcome,
    RateCard,
    SchemaVersion,
)
from .security import Principal, RateLimiter, authenticate, aware

REQUESTS = Counter("start_http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("start_http_duration_seconds", "HTTP request time", ["route"])
logger = logging.getLogger("start.api")
bearer = HTTPBearer(auto_error=False)


class RequestBoundary:
    def __init__(self, app, max_bytes, timeout_seconds=10):
        self.app, self.max_bytes, self.timeout_seconds = app, max_bytes, timeout_seconds

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id, started = str(uuid4()), time.monotonic()
        scope["start_request_id"] = request_id
        body, size = bytearray(), 0
        replayed = False
        status = 500

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        async def safe_send(msg):
            nonlocal status
            if msg["type"] == "http.response.start":
                status = msg["status"]
                msg["headers"] = list(msg.get("headers", [])) + [
                    (b"x-request-id", request_id.encode()),
                    (b"cache-control", b"no-store"),
                    (b"x-content-type-options", b"nosniff"),
                ]
            await send(msg)

        try:
            try:
                async with asyncio.timeout(self.timeout_seconds):
                    while True:
                        msg = await receive()
                        if msg["type"] == "http.disconnect":
                            status = 499
                            return
                        size += len(msg.get("body", b""))
                        if size > self.max_bytes:
                            break
                        body.extend(msg.get("body", b""))
                        if not msg.get("more_body", False):
                            break
            except TimeoutError:
                response = JSONResponse({"detail": "Request body timeout", "request_id": request_id}, 408)
                return await response(scope, receive, safe_send)
            if size > self.max_bytes:
                response = JSONResponse({"detail": "Request body too large", "request_id": request_id}, 413)
                return await response(scope, receive, safe_send)
            await self.app(scope, replay, safe_send)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            REQUESTS.labels(scope["method"], route, str(status)).inc()
            LATENCY.labels(route).observe(time.monotonic() - started)


def get_session(request: Request):
    with Session(request.app.state.engine) as session:
        yield session


def principal(
    request: Request,
    credential: HTTPAuthorizationCredentials | None = Depends(bearer),
    s: Session = Depends(get_session),
):
    if credential is None or credential.scheme.lower() != "bearer":
        raise HTTPException(401, "Bearer credential required", headers={"WWW-Authenticate": "Bearer"})
    return authenticate(s, credential.credentials, request.app.state.config, request.app.state.limiter)


def require(scope):
    def check(p: Principal = Depends(principal)):
        if scope not in p.scopes:
            raise HTTPException(403, "Credential lacks the required scope")
        return p

    return check


def window(since: datetime | None = Query(None), until: datetime | None = Query(None)):
    end = until or datetime.now(UTC)
    start = since or end - timedelta(days=7)
    if start.tzinfo is None or end.tzinfo is None or start >= end or end - start > timedelta(days=31):
        raise HTTPException(422, "Use timezone-aware timestamps and a positive interval of at most 31 days")
    return start.astimezone(UTC), end.astimezone(UTC)


def create_app(config: Settings | None = None):
    config = config or settings()

    @asynccontextmanager
    async def lifespan(app):
        app.state.config = config
        app.state.engine = make_engine(config.database_url.get_secret_value())
        app.state.limiter = RateLimiter(config)
        try:
            if config.env == "production":
                with app.state.engine.connect() as c:
                    row = c.execute(
                        text(
                            "SELECT session_user, rolsuper, rolbypassrls FROM pg_roles WHERE rolname=session_user"
                        )
                    ).one()
                    if row[0] != "start_app" or row[1] or row[2]:
                        raise RuntimeError("Production API must use the non-owner start_app login")
                    owns_data = c.scalar(
                        text(
                            "SELECT EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind IN ('r','p') AND pg_has_role(c.relowner,'MEMBER')) OR pg_has_role((SELECT datdba FROM pg_database WHERE datname=current_database()),'MEMBER')"
                        )
                    )
                    if owns_data:
                        raise RuntimeError(
                            "Production runtime cannot own, or inherit ownership of, database data"
                        )
            yield
        finally:
            app.state.engine.dispose()
            if app.state.limiter.redis:
                app.state.limiter.redis.close()

    app = FastAPI(
        title="START Telemetry API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if config.enable_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if config.enable_docs else None,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.allowed_hosts)
    app.add_middleware(
        RequestBoundary, max_bytes=config.max_body_bytes, timeout_seconds=config.body_timeout_seconds
    )

    @app.exception_handler(OperationalError)
    @app.exception_handler(PoolTimeout)
    async def database_unavailable(request, exc):
        logger.error(
            "database_unavailable request_id=%s exception=%s",
            request.scope.get("start_request_id"),
            type(exc).__name__,
        )
        return JSONResponse(
            {
                "detail": "Database temporarily unavailable",
                "request_id": request.scope.get("start_request_id"),
            },
            503,
            headers={"Retry-After": "5"},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Validation responses omit the submitted values, which could contain accidentally supplied text.
        return JSONResponse(
            {
                "detail": [{"loc": list(e["loc"]), "type": e["type"], "msg": e["msg"]} for e in exc.errors()],
                "request_id": request.scope.get("start_request_id"),
            },
            422,
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request, exc):
        logger.error(
            "request_failed request_id=%s exception=%s",
            request.scope.get("start_request_id"),
            type(exc).__name__,
        )
        return JSONResponse(
            {"detail": "Internal service error", "request_id": request.scope.get("start_request_id")}, 500
        )

    @app.get("/health/live", tags=["health"])
    def live():
        return {"status": "alive", "version": __version__}

    @app.get("/health/ready", tags=["health"])
    def ready(request: Request):
        try:
            with Session(request.app.state.engine) as s:
                if s.scalar(select(SchemaVersion.value).where(SchemaVersion.name == "schema")) != "2":
                    raise ValueError("schema mismatch")
            if request.app.state.limiter.redis:
                request.app.state.limiter.redis.ping()
        except Exception:
            raise HTTPException(503, "Dependency unavailable") from None
        return {"status": "ready"}

    @app.get("/v1/metadata", tags=["read"])
    def metadata(p: Principal = Depends(require("read"))):
        return {
            "tenant_id": p.tenant_id,
            "data_mode": p.data_mode,
            "stakeholder_funnels": STEPS,
            "cost_currency": "USD",
            "provenance": "Producer-supplied telemetry; provider_reported is an evidence claim, not independent attestation.",
        }

    @app.post("/v1/journeys", status_code=201, response_model=IngestAck, tags=["ingest"])
    def journeys(body: JourneyBatch, request: Request, p=Depends(require("ingest")), s=Depends(get_session)):
        return persist_batch(s, p, body.events, Journey, "journey", config.max_event_age_days)

    @app.post("/v1/telemetry", status_code=201, response_model=IngestAck, tags=["ingest"])
    def telemetry(body: UsageBatch, request: Request, p=Depends(require("ingest")), s=Depends(get_session)):
        return persist_batch(s, p, body.events, Inference, "usage", config.max_event_age_days)

    @app.post("/v1/outcomes", status_code=201, response_model=IngestAck, tags=["ingest"])
    def outcomes(body: OutcomeBatch, request: Request, p=Depends(require("ingest")), s=Depends(get_session)):
        return persist_batch(s, p, body.events, Outcome, "outcome", config.max_event_age_days)

    @app.post("/v1/rates", status_code=201, response_model=IngestAck, tags=["finance"])
    def rates(body: RateBatch, request: Request, p=Depends(require("prices")), s=Depends(get_session)):
        return persist_batch(s, p, body.events, RateCard, "rate", config.max_event_age_days)

    @app.post("/v1/invoices", status_code=201, response_model=IngestAck, tags=["finance"])
    def invoices(body: InvoiceBatch, request: Request, p=Depends(require("finance")), s=Depends(get_session)):
        return persist_batch(s, p, body.events, Invoice, "invoice", config.max_event_age_days)

    @app.get("/v1/analytics/summary", tags=["read"])
    def summary(p=Depends(require("read")), s=Depends(get_session), dates=Depends(window)):
        return usage_stats(s, p, *dates)

    @app.post("/v1/governance", status_code=201, response_model=IngestAck, tags=["ingest"])
    def governance(body: GovernanceBatch, p=Depends(require("ingest")), s=Depends(get_session)):
        return persist_batch(
            s, p, body.events, GovernanceObservation, "governance", config.max_event_age_days
        )

    @app.get("/v1/analytics/governance", tags=["read"])
    def governance_summary(p=Depends(require("read")), s=Depends(get_session), dates=Depends(window)):
        return governance_stats(s, p, *dates)

    @app.get("/v1/analytics/stages", tags=["read"])
    def stage_summary(p=Depends(require("read")), s=Depends(get_session), dates=Depends(window)):
        return {"data_mode": p.data_mode, "rows": stages(s, p, *dates)}

    @app.get("/v1/metrics", tags=["observe"])
    def metrics(p=Depends(require("observe"))):
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/v1/stream", tags=["read"])
    def stream(
        request: Request,
        after: int = Query(0, ge=0, le=9223372036854775807),
        last_event_id: str | None = Header(None),
        p=Depends(require("read")),
    ):
        if last_event_id is not None:
            try:
                after = max(after, int(last_event_id))
                if not 0 <= after <= 9223372036854775807:
                    raise ValueError
            except ValueError:
                raise HTTPException(422, "Invalid Last-Event-ID") from None

        def fetch(cursor):
            with Session(request.app.state.engine) as s:
                key = s.get(APIKey, p.key_id)
                if key is None or key.revoked_at or aware(key.expires_at) <= datetime.now(UTC):
                    return None
                scope_session(s, p.tenant_id, p.data_mode)
                return list(
                    s.execute(
                        select(Outbox.sequence, Outbox.event_id, Outbox.kind)
                        .where(
                            Outbox.tenant_id == p.tenant_id,
                            Outbox.data_mode == p.data_mode,
                            Outbox.sequence > cursor,
                        )
                        .order_by(Outbox.sequence)
                        .limit(100)
                    ).mappings()
                )

        release = request.app.state.limiter.stream_lease(p.key_id)

        async def generate_rows():
            cursor, deadline = after, time.monotonic() + 55
            while time.monotonic() < deadline and not await request.is_disconnected():
                rows = await asyncio.to_thread(fetch, cursor)
                if rows is None:
                    yield "event: credential_expired\ndata: {}\n\n"
                    return
                for row in rows:
                    cursor = row["sequence"]
                    payload = json.dumps(
                        {"event_id": row["event_id"], "kind": row["kind"], "data_mode": p.data_mode}
                    )
                    yield f"id: {cursor}\nevent: committed\ndata: {payload}\n\n"
                if not rows:
                    yield ": heartbeat\n\n"
                    await asyncio.sleep(1)
            yield "event: reconnect\ndata: {}\n\n"

        async def generate():
            try:
                async for chunk in generate_rows():
                    yield chunk
            finally:
                release()

        return StreamingResponse(
            generate(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
        )

    return app
