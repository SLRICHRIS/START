# Publish START to GitHub

## Recommended repository metadata

- **Name:** `START-Tokenomics`
- **Description:** `START: Stage-wise Token Analysis and Results Tracking. Synthetic AI token economics, multi-sided platform funnels, payer attribution and causal-policy evaluation.`
- **Visibility:** Private at initial publication, then review before making public
- **Topics:** `ai-tokenomics`, `product-analytics`, `data-engineering`, `causal-inference`, `synthetic-data`, `multi-sided-platforms`, `streamlit`, `sqlite`
- **License:** Choose deliberately. No license is added automatically.

## Windows publishing (automated CLI)

1. Extract the `START-Tokenomics-GitHub.zip` archive.
2. Open the `START-Tokenomics-GitHub` folder in VS Code and open PowerShell there.
3. Install Git and GitHub CLI (if missing); run `gh auth login`.
4. Confirm your Git identity is configured: `git config --global user.name` and `git config --global user.email`; set them if blank.
5. Run `./scripts/publish.ps1`. The script initializes a new repository, commits the project and creates a **private** repository on GitHub.
6. GitHub Actions will run source-integrity, rebuild and tests. Wait for the workflow result before using project outcomes.

## Manual alternative (without GitHub CLI)

1. Create an **empty private** repository named `START-Tokenomics` at https://github.com/new; do **not** pre-add a README or .gitignore.
2. Open a terminal in the extracted project directory and run:

```bash
git init -b main
git add .
git commit -m "Initial START synthetic research release"
git remote add origin https://github.com/YOUR_USERNAME/START-Tokenomics.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your own GitHub username and authenticate via a supported GitHub method. If GitHub asks for a password for HTTPS, use your normal approved authentication flow; never commit credentials.

## Optional Streamlit deployment

For a publicly shareable app, you can deploy `app.py` from the repository via Streamlit Community Cloud after reviewing repo visibility and supported hosting options. The app reads committed synthetic marts and has no secrets or external API calls. Set entrypoint to `app.py`; `requirements.txt` includes the necessary app dependencies. A deployed URL cannot be inferred until the deployment is actually completed.

## What never goes into version control

Actual enterprise keys, personal medical or financial information, real customer chat logs, external AI conversations without consent, proprietary billing files, or employer datasets. Keep all protected telemetry in governed private storage.

## START v0.7 controlled pilot

`pilot_app.py` adds an optional local consent-based model usage study. It is **not ready to host publicly**: use local Streamlit with a secured API key and stable assignment secret only. The existing `app.py` remains the publicly shareable **synthetic-only dashboard**. Read [REAL_TELEMETRY_PILOT.md](REAL_TELEMETRY_PILOT.md) for the live opt-in configuration and payer limitations. Never upload `private/start_pilot.sqlite` or provider API tokens.
