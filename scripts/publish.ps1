param([Parameter(Mandatory=$true)][string]$Repository)
$ErrorActionPreference = "Stop"
if ($Repository -notmatch '^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$') { throw "Use owner/repository" }
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "Install GitHub CLI and run gh auth login" }
python scripts/release_check.py
if ($LASTEXITCODE -ne 0) { throw "Release check failed" }
if (-not (Test-Path .git)) {
    git init --initial-branch=main
    git add .
    git commit -m "Build START telemetry API and Power BI reporting"
}
gh repo view $Repository --json nameWithOwner 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) { throw "Repository exists. Set its remote and push a reviewed branch manually." }
gh repo create $Repository --private --source . --remote origin --push
if ($LASTEXITCODE -ne 0) { throw "GitHub publication did not complete" }

