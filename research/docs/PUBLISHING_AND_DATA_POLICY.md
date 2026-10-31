# Publishing and data-use policy

## What is in this GitHub package

The included inputs, analysis tables, and dashboard contain only synthetic simulations. This is a research testbed: neither observations from companies nor vendor invoices. Upstream external assistant token use and payer identity are not inferred.

## Visibility and licensing

- The publishing scripts choose a **private** repository by default.
- No software/data license is granted until the project owner intentionally chooses one. Do not add an unapproved license.
- If making the repository public, check third-party license restrictions before adding other datasets. Original synthetic data and scripts are bundled in this project; other source corpora remain separate.
- Do not publish API keys, `.env` files, customer/patient information, private business metrics or non-consented chat transcripts.

## Limits to validity

- Policy ITT estimates validate a simulated randomized design. They do not establish token expenditure causes conversion gains.
- Fixed subscription allocation and a fictional ₹84/USD rate are scenario assumptions.
- The model excludes marketplace interference and clinically appropriate service outcomes.
- Revenue attributed to an external AI referral requires independent evidence. Source labels alone cannot prove referral causation.

## Moving from simulation to real telemetry

1. Agree on legal basis, authorization scopes and pseudonymized IDs.
2. Preserve request IDs, stage, model, token category, payer contract and pricing version.
3. Link journey outcomes with fixed observation windows and separate real invoice ledgers.
4. Pre-register intervention assignment and causal estimands; account for cross-side interference.
5. Keep protected production datasets outside public version control.

## Real telemetry pilot boundary (v0.7)

No real API measurement or genuine customer outcome has been included in this repository. The optional `pilot_app.py` is a locally run, consent-based, fictional-task study. Its ledger belongs under `private/` and **must not be committed or publicly deployed**. Only use provider credentials in protected environment variables and do not infer a company's costs from a personal key. No external-AI upstream ChatGPT inference can be observed through this local pilot.
