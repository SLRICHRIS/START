"""Reject drift between generators and committed API/Power BI artifacts."""

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    "docs/api/openapi.json",
    "powerbi/START.Report",
    "powerbi/START.SemanticModel",
    "powerbi/START.pbip",
    "powerbi/START.theme.json",
    "powerbi/model-contract.json",
]


def snapshot():
    paths = []
    for name in TARGETS:
        path = ROOT / name
        paths.extend(path.rglob("*") if path.is_dir() else [path])
    return {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.is_file()
    }


def main():
    before = snapshot()
    for script in ["export_openapi.py", "build_powerbi.py"]:
        subprocess.run([sys.executable, str(ROOT / "scripts" / script)], cwd=ROOT, check=True)
    after = snapshot()
    changed = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))
    if changed:
        raise SystemExit("Generated artifacts were stale: " + ", ".join(changed))
    print("Generated API and Power BI artifacts reproduce exactly")


if __name__ == "__main__":
    main()
