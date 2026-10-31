# Run in PowerShell after installing and signing in to GitHub CLI (gh auth login).
# The default is a PRIVATE repository. No GitHub account secrets are stored in this project.
param([string]$RepoName = "START-Tokenomics")
$ErrorActionPreference = "Stop"
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "Install GitHub CLI: https://cli.github.com/" }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Install Git: https://git-scm.com/" }
gh auth status
if ($LASTEXITCODE -ne 0) { throw "Authenticate first with: gh auth login" }
if (-not (Test-Path '.git')) { git init -b main }
git add .
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw "Whitespace checks failed." }
git commit -m "Initial START tokenomics research testbed" 
gh repo create $RepoName --private --source . --remote origin --push
if ($LASTEXITCODE -ne 0) { throw "Repository creation/push failed. Check the GitHub CLI output." }
Write-Host "Published to your private GitHub account. Review data policies before changing visibility."
