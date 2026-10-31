#!/usr/bin/env bash
set -euo pipefail
repo=${1:?Usage: scripts/publish.sh owner/repository}
[[ "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || exit 2
cd "$(dirname "$0")/.."
python scripts/release_check.py
if [[ ! -d .git ]]; then
  git init --initial-branch=main
  git add .
  git commit -m 'Build START telemetry API and Power BI reporting'
fi
if gh repo view "$repo" --json nameWithOwner >/dev/null 2>&1; then
  echo 'Repository exists. Set its remote and push a reviewed branch manually.' >&2
  exit 1
fi
gh repo create "$repo" --private --source . --remote origin --push

