#!/usr/bin/env bash
set -euo pipefail
REPO_NAME="${1:-START-Tokenomics}"
command -v gh >/dev/null || { echo 'Install GitHub CLI: https://cli.github.com/'; exit 1; }
command -v git >/dev/null || { echo 'Install git first'; exit 1; }
gh auth status
if [ ! -d .git ]; then git init -b main; fi
git add .
git diff --cached --check
git commit -m 'Initial START tokenomics research testbed'
gh repo create "$REPO_NAME" --private --source . --remote origin --push
echo 'Private GitHub repository created. Review before making it public.'
