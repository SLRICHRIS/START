# Publish START to GitHub

The repository includes the API/SDK, Docker deployment, Power BI text project, tests and CI. Operational credentials, live data, report caches and PBIX snapshots are excluded. The package has not automatically been published to a new remote repository.

Install GitHub CLI, run `gh auth login`, and configure your Git commit identity. From the extracted project on Windows:

```powershell
.\scripts\publish.ps1 -Repository "SLRICHRIS/START-Tokenomics"
```

This runs the release check, creates a local Git repository if needed and creates a **private** GitHub repository. It stops if that remote repository already exists. The shell equivalent is `bash scripts/publish.sh SLRICHRIS/START-Tokenomics`.

For an existing repository, make a reviewed branch in its normal checkout, copy the release files into that checkout while preserving `.git`, run the checks and open a pull request. The scripts do not overwrite an existing remote, change its visibility or force-push.

After the first push, inspect **Actions → API, PostgreSQL security and Power BI validation**. This workflow starts isolated PostgreSQL 17 and Redis services and runs the database isolation tests that are skipped in a local environment without these services. The workflow also validates the Power BI JSON and TMDL and builds the API image. A workflow file being present does not mean a remote run has already passed.

Before changing visibility, inspect the tracked files with `git ls-files` and run `python scripts/release_check.py`. Select a reuse license appropriate for the new source and preserved research material. The current release does not silently grant new rights to the research archive.

