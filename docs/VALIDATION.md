# Validation record — 31 October 2026

| Check | Observed result |
|---|---|
| New API/SDK/configuration/report tests | **42 passed**, 33 skipped because PostgreSQL integration services were unavailable locally or the check is PostgreSQL-specific |
| Preserved v0.7 research/pilot tests | **35 passed** |
| HTTP/SDK end-to-end smoke | **Passed**: 100 synthetic demo journeys, 256 telemetry requests, accounting aggregates reconciled, durable spool drained |
| SSE reconnect | **Passed** over loopback HTTP; replay continued after the supplied committed cursor |
| PBIR validation | **61 JSON documents** validated against cached, checksummed Microsoft schemas; all visual fields resolve to the model contract |
| Microsoft tabular model parser | **Passed**: 8 DirectQuery tables, 27 measures, 6 resolved relationships |
| Python lint and formatting | **Passed** with locked Ruff |
| Dependency advisory lookup | No known vulnerabilities returned for the locked runtime requirements at validation time; this is not a security certification |
| Compose source validation | Both Compose files passed the official Compose JSON schema |
| Release credential/file scan | Passed before packaging |
| PostgreSQL RLS/Redis integration | **Not run locally**; executable tests and isolated services are configured in GitHub Actions |
| Docker image build/runtime | **Not run locally** because a Docker daemon was unavailable; CI includes an image build |
| Native Power BI Desktop render/publish | **Not run in Linux**; required in the Windows deployment acceptance process |
| Actual customer/provider source | **Not connected**; requires the operator's authorized producer and reporting credentials |
| Representative production load and recovery | **Not claimed**; must be measured in the intended environment |

The HTTP smoke used generated demo records and a temporary SQLite database. It demonstrates the HTTP and durable-delivery path without substituting synthetic records for live evidence. The preserved research inputs remain separately identified as synthetic.

The TMDL check used Microsoft's `TmdlSerializer` through the supplied `tools/ValidateModel` project. It validates parsing, table/partition metadata and resolved relationships; it does not execute DAX against a Power BI engine or render visuals. The final Desktop pass must exercise the datasource, DAX results, visuals and actual capacity refresh policy.

