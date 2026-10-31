# START project architecture

## Objective and boundary

START studies where AI inference is consumed throughout multi-sided stakeholder journeys, who pays, who benefits, and how **assigned AI policies** may change funnel outcomes. In this release, every record is simulated.

```mermaid
flowchart TD
    A[Four immutable synthetic input snapshots] --> B[SHA-256 input verification]
    B --> C[Typed validation and reconciliation]
    C --> D[User-clustered policy ITT analysis]
    C --> E[Stage and stakeholder token profiles]
    C --> F[Cost payer and subscription ledger]
    D --> G[Gold CSV marts and SQLite]
    E --> G
    F --> G
    G --> H[Streamlit exploration and Excel dashboard]
    G --> I[Independent tests and CI]
```

## Practical data grains

| Layer | Grain | Important constraint |
|---|---|---|
| `inputs/journey_mart.csv.gz` | Eligible journey | Exactly one outcome record per journey |
| `inputs/requests.csv.gz` | AI API request | Several requests can belong to one journey |
| `inputs/stage_progression.csv` | Platform × stage | Entry counts; not user-level conversion |
| `inputs/subscriptions.csv.gz` | Fictional platform-month invoice | Never multiply across requests |
| `gold/stage_profile.csv` | Stage | Stage share and intensity have different denominators |
| `gold/stakeholder_stage_profile.csv` | Platform × actor × beneficiary × stage | Allocation convention, not measured welfare |
| `gold/payer_ledger.csv` | Inference payer category | Subscriptions separate from provider cost |
| `gold/causal_policy_itt.csv` | Outcome × assigned-policy contrast | No per-token causality |

## START diagnostic stakeholder axes

The STAR-derived five-axis illustration is a **generic research template for diagnostics**, not asserted company operations:

| Patient | Doctor | Phlebotomist | Laboratory | Corporate client |
|---|---|---|---|---|
| Discovery | Onboarding | Onboarding | Order receipt | Enquiry |
| Booking | Activation | Availability | Acceptance | Package selection |
| Collection | Referral | Assignment | Processing | Confirmation |
| Report | Review | Collection | Validation | Fulfilment |
| Retention | Repeat referral | Handoff | Release | Renewal |

Not every platform has these five axes. The dataset uses six **fictional** platform archetypes, with role definitions matched to each service configuration.

## Evidence and privacy

- Always label dashboard charts **Synthetic / simulated**.
- No personal secrets, medical histories, actual customer transcripts, real contracts, or real invoices are included.
- No claims about specific real companies are supported.
- Do not attach real enterprise telemetry to a public GitHub repository. Use private storage and aggregation policies.
- External assistant token counts and exact upstream financial burden are unavailable, not zero.
