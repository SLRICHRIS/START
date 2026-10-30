# Contributing

Use Python 3.12+, install `requirements-dev.lock` with hash checking and install this package with `--no-deps -e .`. Work with synthetic data and separate demo credentials. Do not commit `.private/`, `.env`, provider payload bodies, caches or native PBIX data snapshots.

Run Ruff, pytest, the PBIR validator, the optional Microsoft TOM parser and `scripts/release_check.py` before proposing a change. PostgreSQL integration tests need isolated database/Redis URLs as shown in CI. Changes to row policies, idempotency, money, event grains or cohort denominators require meaningful integration tests. Add a new Alembic revision for every future schema change; never edit an applied revision in a deployed environment.

Rebuild report source with `python scripts/build_powerbi.py`, then validate it. This generator owns the generated PBIP/TMDL/PBIR files; preserve manual native edits in the generator or explicitly remove the generator ownership before accepting them. Refresh Microsoft's cached schemas only with `python scripts/validate_powerbi.py --refresh-schemas` and review the schema changes/checksums. Final visual QA uses Windows Power BI Desktop.

Regenerate hash locks with `uv pip compile pyproject.toml --generate-hashes -o requirements.lock` and the corresponding `--extra dev` command when changing dependencies. Do not update production rate cards using invented or unverified market prices.

