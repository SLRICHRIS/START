"""Local privacy-minimising SQLite event ledger. No prompt or generated text stored."""
from __future__ import annotations
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import uuid
from .core import STAGES, ARM_NAMES, PAYER_CLASSES, EVIDENCE_CLASSES, validate_payer

DDL = """
CREATE TABLE IF NOT EXISTS trials (
 trial_id TEXT PRIMARY KEY,
 pseudonymous_participant_id TEXT NOT NULL,
 assignment_unit TEXT NOT NULL DEFAULT 'participant',
 experiment_id TEXT NOT NULL,
 task_id TEXT NOT NULL,
 stakeholder TEXT NOT NULL,
 stage TEXT NOT NULL,
 arm TEXT NOT NULL,
 source_class TEXT NOT NULL,
 provider TEXT,
 model_requested TEXT,
 model_reported TEXT,
 provider_response_id TEXT,
 provider_request_id TEXT,
 provider_status TEXT,
 status TEXT NOT NULL,
 started_at_utc TEXT NOT NULL,
 completed_at_utc TEXT,
 latency_ms INTEGER,
 input_tokens INTEGER,
 output_tokens INTEGER,
 cached_input_tokens INTEGER,
 reasoning_output_tokens INTEGER,
 cache_write_tokens INTEGER,
 total_tokens INTEGER,
 estimated_cost_usd TEXT,
 price_book_version TEXT,
 pricing_verified INTEGER NOT NULL DEFAULT 0,
 payer_class TEXT NOT NULL,
 payer_evidence TEXT NOT NULL DEFAULT 'configured_unverified',
 resolved INTEGER,
 outcome_recorded_at_utc TEXT,
 consent_version TEXT NOT NULL,
 FOREIGN KEY(task_id) REFERENCES tasks(task_id),
 CHECK(status IN ('success','api_error','missing_usage','incomplete')),
 CHECK(resolved IS NULL OR resolved IN (0,1)),
 CHECK(latency_ms IS NULL OR latency_ms >= 0),
 CHECK(input_tokens IS NULL OR input_tokens >= 0),
 CHECK(output_tokens IS NULL OR output_tokens >= 0),
 CHECK(cached_input_tokens IS NULL OR cached_input_tokens >= 0),
 CHECK(reasoning_output_tokens IS NULL OR reasoning_output_tokens >= 0),
 CHECK(cache_write_tokens IS NULL OR cache_write_tokens >= 0),
 CHECK(total_tokens IS NULL OR total_tokens >= 0),
 CHECK(input_tokens IS NULL OR cached_input_tokens <= input_tokens),
 CHECK(output_tokens IS NULL OR reasoning_output_tokens <= output_tokens),
 CHECK(input_tokens IS NULL OR output_tokens IS NULL OR total_tokens = input_tokens + output_tokens),
 CHECK(NOT (source_class='provider_reported' AND provider_response_id IS NULL))
);
CREATE TABLE IF NOT EXISTS tasks (task_id TEXT PRIMARY KEY, stage TEXT NOT NULL, stakeholder TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_trials_stage ON trials(stage, source_class);
CREATE INDEX IF NOT EXISTS idx_trials_experiment ON trials(experiment_id, arm);
"""

def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def connect(dbpath: str | Path):
    path = Path(dbpath)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.executescript(DDL)
    from .core import TASKS
    conn.executemany("INSERT OR IGNORE INTO tasks (task_id, stage, stakeholder) VALUES (?,?,?)",
                     [(k, v['stage'], v['stakeholder']) for k, v in TASKS.items()])
    conn.commit()
    return conn


def record_trial(conn, fields: dict):
    validate_payer(fields["payer_class"])
    if fields["arm"] not in ARM_NAMES or fields["stage"] not in STAGES or fields["source_class"] not in EVIDENCE_CLASSES:
        raise ValueError("unrecognized arm, stage or evidence provenance")
    if fields["source_class"] == "provider_reported" and (not fields.get("provider_response_id") or fields.get("input_tokens") is None):
        raise ValueError("provider-reported trials must contain response id and usage")
    if fields["source_class"] == "fixture" and fields.get("payer_evidence") == "billing_verified":
        raise ValueError("fixture data cannot be invoice-verified")
    if fields["payer_evidence"] not in ("configured_unverified", "invoice_reconciled"):
        raise ValueError("unrecognized payer evidence")
    if fields["source_class"] == "baseline_no_api" and (fields["arm"] != "baseline" or fields.get("total_tokens") != 0):
        raise ValueError("baseline has zero API tokens and baseline treatment only")
    if fields["source_class"] != "provider_reported" and fields["payer_evidence"] == "invoice_reconciled":
        raise ValueError("only provider-reported usage may be invoice reconciled")
    cols = list(fields)
    conn.execute(f"INSERT INTO trials ({','.join(cols)}) VALUES ({','.join(['?']*len(cols))})", [fields[k] for k in cols])
    conn.commit()


def record_outcome(conn, trial_id: str, resolved: int):
    if resolved not in (0,1) or isinstance(resolved,bool):
        raise ValueError("explicit binary task-resolution label required")
    with conn:
        cursor = conn.execute("UPDATE trials SET resolved=?, outcome_recorded_at_utc=? WHERE trial_id=? AND resolved IS NULL AND status='success'",
                              (resolved, now_utc(), trial_id))
        if cursor.rowcount != 1:
            raise ValueError("unknown trial, duplicate outcome, or unsuccessful response")


def rows_for_analysis(conn, source_class: str | None = None):
    if source_class:
        if source_class not in EVIDENCE_CLASSES: raise ValueError("invalid source class")
        return [dict(x) for x in conn.execute("SELECT * FROM trials WHERE source_class=?", (source_class,))]
    return [dict(x) for x in conn.execute("SELECT * FROM trials")]
