# START controlled real-telemetry pilot: setup and evidence boundaries

## What it is

The new `pilot_app.py` is an opt-in, self-contained **fictional-store** task-assistance experiment. It complements, and never contaminates, the original **100% synthetic** `app.py` and synthetic research warehouse.

- **Experimental unit**: a pseudonymous local participant (random UUID, HMAC pseudonym in database).
- **Assignment**: deterministic 50/50 randomized pre-request assignment using a *constant secret* per experiment to `baseline` (scripted FAQ) or `ai_assist` (one model call).
- **Tasks**: four fixed, public, fictional e-commerce policy questions; two are at Consideration, one at Fulfilment, one at Support. No real shopping actions or financial transactions occur.
- **Primary pilot endpoint**: an **explicit participant-reported** question-resolution label (`yes`/`no`) after seeing the answer. It is not booking conversion, purchase, actual customer retention, or verified service quality.
- **No user-generated raw messages**; task and prompt templates are bundled static text, reducing accidental sensitive input and improving repeatability.
- **API request data**: provider response ID, request ID when returned, model, timestamps, latency, input tokens, cached input, output tokens, reasoning-output token subset and cache writes, if provided. These are **provider-reported**, not independently provider-invoiced.
- **Payer**: a configurable declared class. The ledger records `configured_unverified`, NOT enterprise payment proof.
- **Pricing**: versioned optional illustration of a provider tariff for matched model/tier. Price estimates are **not invoices**; unsupported model, service tier, or cache-write patterns yield unknown cost, never a fake $0.
- **Privacy**: only pseudonymous metadata is stored in `private/start_pilot.sqlite` (gitignored). Never write API key, names, prompts, responses, IPs or email addresses to DB.

## Run with zero inference charges (demo only)

```bash
python -m pip install -r requirements-app.txt
streamlit run pilot_app.py
```

With `START_PILOT_LIVE=0` (the default), `ai_assist` uses a **fixture**, labeled as such in every row. This is a software demo; **zero provider-measured responses exist**. Baseline remains baseline. These data are not real AI telemetry.

## Run with your own OpenAI account (may incur charges)

Set the following environment variables **privately, outside the repository**:

```
START_PILOT_LIVE=1
OPENAI_API_KEY=<your personal API key>
START_PILOT_ASSIGNMENT_SECRET=<long, randomly generated and stable secret>
START_PILOT_MODEL=gpt-6-luna
START_PILOT_PAYER_CLASS=consumer_funded
```

Adjust the payer category only when evidence supports it. Your personal credential is **not automatically an enterprise cost**. Valid categories: `enterprise_metered`, `enterprise_subscription`, `vendor_funded`, `partner_funded`, `consumer_funded`, `unknown`.

For example, in PowerShell after you have loaded the key securely from your own secret store:

```powershell
$env:START_PILOT_LIVE="1"
$env:START_PILOT_ASSIGNMENT_SECRET="set-a-secure-persistent-study-secret"
$env:START_PILOT_PAYER_CLASS="consumer_funded"
streamlit run pilot_app.py
```

Do not paste the actual credential into files shared publicly or into ChatGPT. Model access and prices vary by API account and billing tier; if the model is inaccessible choose another supported model. No rate matching means `estimated_cost_usd=NULL`.

**API endpoint**: fixed `https://api.openai.com/v1/responses`; no arbitrary remote URLs, no browser-side key. The request explicitly sets `store:false` and `max_output_tokens:220`. Consult current API provider retention policies; `store:false` is not a universal zero-retention guarantee. Only run with adult opt-in participants, fictional tasks and approved data governance.

## Validate and export only aggregates

```bash
python -m unittest discover -s tests -p 'test_pilot.py' -v
python scripts/pilot_report.py --db private/start_pilot.sqlite --out private/pilot_aggregate.csv
```

The CSV separately groups `provider_reported`, `fixture`, `baseline_no_api`, and `provider_error` provenance. Never combine their token counts as if they were all observed measurements.

For a real-world customer funnel study, add consented outcome instrumentation with verified conversions; pre-register recruitment and experiment rules; protect raw telemetry under access control; and reconcile provider organization billing exports with local request IDs and time windows. Real billing reconciliation is **not implemented** in this pilot.

## Threat model and limitations

- A public Streamlit deployment of the pilot would need authentication, rate limiting, managed secrets, secure storage, retention rules and privacy disclosures. **Do not deploy this local pilot publicly as-is**.
- Self-selection and repeat browser sessions limit the causal interpretation even with pre-request random assignment.
- Labels are subjective; a scripted baseline may be superior/inferior for individual tasks.
- An API failure can still incur charges; error logs do not claim token values when the provider fails to return usage.
- The source pricing snapshot is not independently validated against an actual invoice; cached-write charges and other billing line items are not estimated unless supported.
- The answer content is displayed transiently to the participant, not persisted in the ledger. The provider processes the fixed prompt under its own policy.

## Official references

- Responses API: https://developers.openai.com/api/reference/python/resources/responses/methods/create
- Current API pricing: https://developers.openai.com/api/docs/pricing

## SQL research view

See `pilot/analysis.sql` for an example provenance-aware grouping of trial counts, input/output/cache tokens, costs and reported outcomes. It preserves the distinct grain of each trial and reports outcome response-rate denominators explicitly. Consult both the trial ledger and `pilot/analysis.sql` before exporting summary figures for any presentation.
