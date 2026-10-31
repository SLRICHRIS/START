"""Inspect files that Git would include; private operational state must never enter a release."""

import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
if (root / ".git").exists():
    data = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=root
    )
    files = [root / s for s in data.decode().split("\0") if s]
else:
    files = [
        p
        for p in root.rglob("*")
        if p.is_file()
        and not any(
            x in p.parts for x in [".private", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".git"]
        )
    ]
errors = []
for path in files:
    relative = path.relative_to(root)
    if path.name == ".env" or ".private" in relative.parts or ".pbi" in relative.parts:
        errors.append(str(relative))
    if path.stat().st_size < 2_000_000 and path.suffix in {
        ".py",
        ".json",
        ".yml",
        ".yaml",
        ".md",
        ".sql",
        ".env",
    }:
        text = path.read_text(errors="ignore")
        if re.search(
            r"(?:start_(?:live|demo)_[A-Za-z0-9_-]{40,}|sk-[A-Za-z0-9_-]{32,}|ghp_[A-Za-z0-9]{30,})", text
        ):
            errors.append(str(relative) + ": potential credential")
if errors:
    raise SystemExit("Release blocked: " + ", ".join(errors))
print(f"Release file/credential check passed ({len(files)} candidate files)")
