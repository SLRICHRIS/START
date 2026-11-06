# Power BI connection and publishing

The deliverable is a native **PBIP project**, appropriate for source control, with a TMDL semantic model and six PBIR report pages. It contains no customer data, cached model, provider credentials or PostgreSQL password. A PBIX binary is not fabricated in this Linux environment.

## Open locally

1. Complete the README startup steps and create a reporting principal for the chosen tenant and `live` or `demo` mode.
2. Use a current Windows Power BI Desktop release supporting PBIP, TMDL and PBIR. Enable the corresponding preview features if the installed release requires them, then restart Desktop.
3. Open `powerbi/START.pbip`. Set the `Server` parameter to `localhost:5432` and `Database` to `start` under **Transform data → Manage parameters**. For a remote database, use its private gateway-resolvable hostname.
4. Choose PostgreSQL **Database** authentication and the generated reporting username/password. Credentials belong in Desktop's protected credential store and in the service connection after publishing.
5. Apply changes and open all six pages. If a native schema/render difference appears with the installed Desktop version, correct it in Desktop and save the updated text project before release. Microsoft JSON-schema validation is already available in the repository; it is not a native rendering test.
6. Optionally import `START.theme.json` via **View → Themes → Browse for themes**.

All nine model tables use DirectQuery over PostgreSQL views. No Import table is used for the dashboard's live facts. The reporting login is read-only and mapped at the database to exactly one tenant and mode. It cannot change this mapping by editing Power Query parameters or PostgreSQL session settings.

## Refresh

In each report page's formatting pane, enable **Page refresh → Auto page refresh** and begin with a **10-second** interval for a local demonstration or an appropriately configured dedicated capacity. This interval is an operator setting, not a guaranteed achieved latency. Keep the reporting workload bounded with the date slicer; use Performance Analyzer to inspect queries.

Microsoft's current documentation states that shared/Pro capacity enforces a **30-minute minimum** for automatic page refresh. Dedicated Fabric/Premium/PPU behavior depends on administrator settings, and query runtime can lengthen the observed refresh interval. Desktop can use shorter intervals. A continuously open report page, a healthy source, a reachable gateway and suitable capacity are all needed for frequent visual updates.

The **Ingest Idle Seconds** card is the age of the newest ingested event, not a heartbeat from an upstream application. A quiet but healthy source can have a large value. Latest event time and ingestion time are available separately on the governance page.

On the finance page, the billing-period slicer filters invoice records independently. The cohort date slicer does not allocate or prorate invoices into journey cohorts. The before-fixed-fees contribution card and invoice cards retain these separate accounting boundaries.

## Publish

1. Use the organization's approved Power BI workspace. A report datasource identity represents one START tenant/mode; do not share that identity across customer workspaces.
2. Publish from Desktop and configure the PostgreSQL connection credentials in the Power BI service.
3. For a private database, configure an on-premises or VNet gateway that can reach it. Keep PostgreSQL off the public Internet; Docker's local port binding is for development.
4. Configure the allowed page-refresh interval in the workspace's capacity and verify it on the published report. Test gateway restart and expired credential behavior.
5. Validate with a demo event and then with one legitimate live telemetry event. Confirm the mode banner and the expected tenant before granting viewers access.

## Native acceptance

Open and save the project in Desktop, refresh all pages, check every visual, confirm foldable PostgreSQL queries, test stakeholder/date slicers, verify blank unknown-cost cards, and confirm that the source's read-only identity cannot query another tenant. Record the Desktop version and the measured visual freshness in the deployment acceptance record. These checks require Windows Desktop and the operator's authenticated service environment.

Official references, checked for this implementation:

- [PBIP projects](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview)
- [PBIR report definitions](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report)
- [TMDL overview](https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview)
- [PostgreSQL connector](https://learn.microsoft.com/en-us/power-query/connectors/postgresql)
- [DirectQuery](https://learn.microsoft.com/en-us/power-bi/connect-data/desktop-directquery-about)
- [Automatic page refresh and capacity limits](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-automatic-page-refresh)


The sixth page filters observations by UTC observation date and team. Its service-use ledger is independent of journey cohorts and inference/invoice accounting. Do not sum allowance snapshots or treat site credits as model tokens. Reported service charges are shown alongside charge coverage; missing charges remain blank. See [governance metrics and limits](THIRD_PARTY_GOVERNANCE.md).
