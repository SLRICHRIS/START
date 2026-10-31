"""Write pg_dump binary bytes safely on Windows or Linux. Does not delete or replace backups."""

import subprocess
from datetime import UTC, datetime
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / ".private/backups" / ("start-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + ".dump")
out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
with out.open("xb") as f:
    result = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "db",
            "pg_dump",
            "-U",
            "start_owner",
            "-d",
            "start",
            "--format=custom",
        ],
        cwd=root,
        stdout=f,
        stderr=subprocess.PIPE,
    )
if result.returncode:
    out.unlink()
    raise SystemExit("Backup failed; verify database availability and operator permissions")
out.chmod(0o600)
print("Backup written:", out)
