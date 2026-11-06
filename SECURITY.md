# Security reporting and boundaries

Report suspected vulnerabilities privately to the repository owner through GitHub's private vulnerability reporting when enabled. Include the affected release and a reproduction using synthetic records; do not attach live customer data or credentials to a public issue.

This release provides scoped API credentials, exact tenant filters, PostgreSQL row policies, separate migration/runtime/reporting identities, strict payload validation, bounded requests/streams, and protected operational metrics. A reporting principal's mapping is selected by PostgreSQL `session_user`, so changing a user-editable session variable cannot switch its tenant or data mode.

The application trusts authorized producers to label stages, payer responsibility, outcomes and provenance correctly. A compromised producer can misreport its own scope's facts. `provider_reported` and invoice `paid` are producer claims, not independent provider or bank attestation. Host administrators and the migration identity control the database. The deployment owner must configure HTTPS, private networking, database CA validation, secret access, backups, monitoring and organizational data policy.

Raw prompts, completions, patient names, email addresses and arbitrary JSON are not fields in the event contract. Pseudonymous journey/provider references can still be sensitive; restrict producer/reporting identities and retention accordingly.


The v1.2 SDK binds each spool to an endpoint and credential digest and refuses ambiguous legacy queues. The API bounds upload time as well as bytes, redacts transient database errors and preserves strict acknowledgement semantics. Backups have an integrity manifest and a CI restore rehearsal; operators must still configure off-host encryption, retention and actual recovery objectives. See [the production guide](docs/PRODUCTION_READINESS.md).
