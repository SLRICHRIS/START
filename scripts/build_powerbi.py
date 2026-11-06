"""Deterministically generate a Git-friendly PBIP/TMDL/PBIR project. No credentials or data."""

import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1] / "powerbi"
MODEL = ROOT / "START.SemanticModel"
REPORT = ROOT / "START.Report"
BASE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"

TABLES = {
    "Governance": (
        "governance",
        {
            "event_id": "string",
            "data_mode": "string",
            "occurred_at": "dateTime",
            "observation_date": "dateTime",
            "team": "string",
            "service": "string",
            "access_route": "string",
            "approval_status": "string",
            "approval_reference": "string",
            "funding_basis": "string",
            "funding_reference": "string",
            "claimed_provider": "string",
            "claimed_model": "string",
            "model_evidence": "string",
            "model_reference": "string",
            "data_classification": "string",
            "data_review_status": "string",
            "data_review_reference": "string",
            "approved_budget_status": "string",
            "fallback_service": "string",
            "fallback_approval_status": "string",
            "fallback_reference": "string",
            "allowance_unit": "string",
            "allowance_remaining": "double",
            "allowance_limit": "double",
            "usage_evidence": "string",
            "input_tokens": "int64",
            "output_tokens": "int64",
            "total_tokens": "int64",
            "enterprise_charge_usd": "double",
            "charge_reference": "string",
            "reporting_source": "string",
            "is_unapproved": "int64",
            "approval_unknown": "int64",
            "is_third_party": "int64",
            "sensitive_unapproved": "int64",
            "external_after_exhaustion": "int64",
            "exhausted_without_fallback": "int64",
            "has_usage": "int64",
            "has_charge": "int64",
            "suggested_action": "string",
        },
    ),
    "Usage": (
        "usage",
        {
            "event_id": "string",
            "journey_id": "string",
            "data_mode": "string",
            "occurred_at": "dateTime",
            "usage_date": "dateTime",
            "ingested_at": "dateTime",
            "platform": "string",
            "stakeholder": "string",
            "stakeholder_step": "string",
            "stage": "string",
            "payer": "string",
            "beneficiary": "string",
            "provider": "string",
            "model": "string",
            "service_tier": "string",
            "status": "string",
            "usage_evidence": "string",
            "input_tokens": "int64",
            "output_tokens": "int64",
            "cached_input_tokens": "int64",
            "cache_write_tokens": "int64",
            "reasoning_output_tokens": "int64",
            "total_tokens": "int64",
            "latency_ms": "int64",
            "estimated_cost_usd": "double",
            "has_usage": "int64",
            "is_priced": "int64",
            "is_error": "int64",
            "ingestion_delay_ms": "double",
        },
    ),
    "Journeys": (
        "journeys",
        {
            "journey_id": "string",
            "data_mode": "string",
            "occurred_at": "dateTime",
            "journey_date": "dateTime",
            "platform": "string",
            "stakeholder": "string",
            "policy_arm": "string",
            "experiment_id": "string",
        },
    ),
    "Outcomes": (
        "outcomes",
        {
            "event_id": "string",
            "journey_id": "string",
            "data_mode": "string",
            "occurred_at": "dateTime",
            "booked": "boolean",
            "fulfilled": "boolean",
            "retained": "boolean",
            "resolved": "boolean",
            "revenue_usd": "double",
            "non_ai_variable_cost_usd": "double",
            "reported_pre_ai_contribution_usd": "double",
        },
    ),
    "Invoices": (
        "invoices",
        {
            "event_id": "string",
            "data_mode": "string",
            "provider": "string",
            "payer": "string",
            "period_start": "dateTime",
            "period_end": "dateTime",
            "amount_usd": "double",
            "settlement": "string",
        },
    ),
    "Stage": ("stages", {"stage": "string", "stage_order": "int64"}),
    "Stakeholder": ("stakeholders", {"stakeholder": "string", "stakeholder_label": "string"}),
    "Date": ("dates", {"date": "dateTime"}),
    "Freshness": (
        "freshness",
        {
            "data_mode": "string",
            "queried_at": "dateTime",
            "latest_ingested_at": "dateTime",
            "latest_occurred_at": "dateTime",
            "ingest_idle_seconds": "double",
            "total_requests": "int64",
        },
    ),
}

MEASURES = {
    "Observed Service Uses": ("COUNTROWS(Governance)", "#,0"),
    "Third Party Uses": ("SUM(Governance[is_third_party])", "#,0"),
    "Unapproved Uses": ("SUM(Governance[is_unapproved])", "#,0"),
    "Unknown Approval Uses": ("SUM(Governance[approval_unknown])", "#,0"),
    "Sensitive Unapproved Uses": ("SUM(Governance[sensitive_unapproved])", "#,0"),
    "External Uses After Exhaustion": ("SUM(Governance[external_after_exhaustion])", "#,0"),
    "Exhausted Without Approved Fallback": ("SUM(Governance[exhausted_without_fallback])", "#,0"),
    "Governance Usage Coverage": ("DIVIDE(SUM(Governance[has_usage]), [Observed Service Uses])", "0.0%"),
    "Governance Charge Coverage": ("DIVIDE(SUM(Governance[has_charge]), [Observed Service Uses])", "0.0%"),
    "Known Reported Service Charge USD": ("SUM(Governance[enterprise_charge_usd])", "$#,0.0000"),
    "Requests": ("COUNTROWS(Usage)", "#,0"),
    "Known Tokens": ("SUM(Usage[total_tokens])", "#,0"),
    "Usage Coverage": ("DIVIDE(SUM(Usage[has_usage]), [Requests])", "0.0%"),
    "Known Estimated Cost USD": ("SUM(Usage[estimated_cost_usd])", "$#,0.0000"),
    "Unpriced Requests": ("[Requests] - SUM(Usage[is_priced])", "#,0"),
    "Pricing Coverage": ("DIVIDE(SUM(Usage[is_priced]), [Requests])", "0.0%"),
    "Complete Estimated Cost USD": (
        "IF([Unpriced Requests] = 0, COALESCE([Known Estimated Cost USD], 0), BLANK())",
        "$#,0.0000",
    ),
    "Cost per Priced Request USD": ("DIVIDE([Known Estimated Cost USD], SUM(Usage[is_priced]))", "$0.000000"),
    "Error Rate": ("DIVIDE(SUM(Usage[is_error]), [Requests])", "0.0%"),
    "P95 Latency ms": ("PERCENTILEX.INC(Usage, Usage[latency_ms], 0.95)", "#,0"),
    "Mean Ingestion Delay ms": ("AVERAGE(Usage[ingestion_delay_ms])", "#,0"),
    "Cached Input Share": (
        "IF(COUNT(Usage[cached_input_tokens]) = SUM(Usage[has_usage]), DIVIDE(SUM(Usage[cached_input_tokens]), SUM(Usage[input_tokens])), BLANK())",
        "0.0%",
    ),
    "Eligible Journeys": ("COUNTROWS(Journeys)", "#,0"),
    "Final Outcomes": ("COUNTROWS(Outcomes)", "#,0"),
    "Outcome Coverage": ("DIVIDE([Final Outcomes], [Eligible Journeys])", "0.0%"),
    "Reported Bookings": ("CALCULATE(COUNTROWS(Outcomes), Outcomes[booked] = TRUE())", "#,0"),
    "Reported Fulfilments": ("CALCULATE(COUNTROWS(Outcomes), Outcomes[fulfilled] = TRUE())", "#,0"),
    "Reported Retentions": ("CALCULATE(COUNTROWS(Outcomes), Outcomes[retained] = TRUE())", "#,0"),
    "Booking Rate All Eligible": ("DIVIDE([Reported Bookings], [Eligible Journeys])", "0.0%"),
    "Reported Revenue USD": ("SUM(Outcomes[revenue_usd])", "$#,0.00"),
    "Reported Pre AI Contribution USD": ("SUM(Outcomes[reported_pre_ai_contribution_usd])", "$#,0.00"),
    "Reported Invoice Amount USD": ("SUM(Invoices[amount_usd])", "$#,0.00"),
    "Reported Paid Amount USD": (
        'CALCULATE(SUM(Invoices[amount_usd]), Invoices[settlement] = "paid")',
        "$#,0.00",
    ),
    "Cohort Metered Cost USD": (
        """VAR Cohort = VALUES(Journeys[journey_id])
VAR Calls = CALCULATETABLE(Usage, REMOVEFILTERS('Date'), REMOVEFILTERS(Stage), TREATAS(Cohort, Usage[journey_id]), Usage[payer] = "enterprise_metered")
RETURN IF(COUNTROWS(FILTER(Calls, Usage[is_priced] = 0)) > 0, BLANK(), COALESCE(SUMX(Calls, Usage[estimated_cost_usd]), 0))""",
        "$#,0.0000",
    ),
    "Cohort Contribution Before Fixed Fees USD": (
        """VAR Cost = [Cohort Metered Cost USD]
RETURN IF([Outcome Coverage] = 1 && NOT ISBLANK(Cost), [Reported Pre AI Contribution USD] - Cost, BLANK())""",
        "$#,0.00",
    ),
    "Ingest Idle Seconds": ("MAX(Freshness[ingest_idle_seconds])", "#,0"),
    "Data Mode": ('SELECTEDVALUE(Freshness[data_mode], "UNCONFIGURED")', None),
}


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def tag(value):
    return str(uuid5(NAMESPACE_URL, "https://start-tokenomics.local/" + value))


def semantic_model():
    dump(
        ROOT / "START.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": "START.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    dump(MODEL / "definition.pbism", {"version": "4.0", "settings": {}})
    definition = MODEL / "definition"
    definition.mkdir(parents=True, exist_ok=True)
    (definition / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1601\n")
    refs = "\n".join("\tref table " + ("'Date'" if t == "Date" else t) for t in TABLES)
    (definition / "model.tmdl").write_text(
        "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n\tdiscourageImplicitMeasures\n\n"
        + refs
        + "\n\n\tref expression Server\n\tref expression Database\n"
    )
    (definition / "expressions.tmdl").write_text(
        'expression Server = "localhost:5432" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\nexpression Database = "start" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
    )
    for table, (view, columns) in TABLES.items():
        name = "'Date'" if table == "Date" else table
        lines = [f"table {name}", f"\tlineageTag: {tag(table)}", ""]
        if table == "Usage":
            for measure, (dax, fmt) in MEASURES.items():
                lines.append(f"\tmeasure '{measure}' =")
                lines.extend("\t\t\t" + line for line in dax.splitlines())
                if fmt:
                    lines.append("\t\tformatString: " + fmt)
                lines += ["\t\tdisplayFolder: START metrics", f"\t\tlineageTag: {tag(measure)}", ""]
        for column, kind in columns.items():
            lines += [
                f"\tcolumn {column}",
                f"\t\tdataType: {kind}",
                f"\t\tlineageTag: {tag(table + '/' + column)}",
                "\t\tsummarizeBy: none",
                f"\t\tsourceColumn: {column}",
            ]
            if kind == "dateTime":
                lines.append(
                    "\t\tformatString: "
                    + (
                        "yyyy-MM-dd"
                        if column in {"date", "usage_date", "journey_date"}
                        else "yyyy-MM-dd HH:mm:ss"
                    )
                )
            if table == "Stage" and column == "stage":
                lines.append("\t\tsortByColumn: stage_order")
            lines.append("")
        lines += [
            f"\tpartition {table} = m",
            "\t\tmode: directQuery",
            "\t\tsource =",
            "\t\t\t\tlet",
            "\t\t\t\t    Source = PostgreSQL.Database(Server, Database, [CreateNavigationProperties=false]),",
            f'\t\t\t\t    Data = Source{{[Schema="reporting",Item="{view}"]}}[Data]',
            "\t\t\t\tin",
            "\t\t\t\t    Data",
            "",
        ]
        file = definition / "tables" / (table + ".tmdl")
        file.parent.mkdir(exist_ok=True)
        file.write_text("\n".join(lines), encoding="utf-8")
    relationships = [
        ("Usage.stage", "Stage.stage"),
        ("Usage.stakeholder", "Stakeholder.stakeholder"),
        ("Journeys.stakeholder", "Stakeholder.stakeholder"),
        ("Outcomes.journey_id", "Journeys.journey_id"),
        ("Usage.usage_date", "'Date'.date"),
        ("Journeys.journey_date", "'Date'.date"),
        ("Governance.observation_date", "'Date'.date"),
    ]
    (definition / "relationships.tmdl").write_text(
        "\n\n".join(
            f"relationship {tag(a + '->' + b)}\n\tfromColumn: {a}\n\ttoColumn: {b}\n\tcrossFilteringBehavior: oneDirection"
            for a, b in relationships
        )
        + "\n"
    )


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def projection(entity, prop, measure=False):
    return {
        "field": {
            "Measure" if measure else "Column": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }
        },
        "queryRef": entity + "." + prop,
        "nativeQueryRef": prop,
    }


def visual(page, key, kind, roles, x, y, w, h, title):
    name = hashlib.sha256((page + key).encode()).hexdigest()[:20]
    value = {
        "$schema": BASE + "visualContainer/2.4.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": y + x, "height": h, "width": w, "tabOrder": y + x},
        "visual": {
            "visualType": kind,
            "query": {"queryState": {role: {"projections": fields} for role, fields in roles.items()}},
            "visualContainerObjects": {
                "title": [
                    {
                        "properties": {
                            "show": literal("true"),
                            "text": literal("'" + title + "'"),
                            "fontSize": literal("12D"),
                        }
                    }
                ],
                "background": [
                    {
                        "properties": {
                            "show": literal("true"),
                            "color": {"solid": {"color": literal("'#FFFFFF'")}},
                            "transparency": literal("0D"),
                        }
                    }
                ],
                "border": [
                    {
                        "properties": {
                            "show": literal("true"),
                            "color": {"solid": {"color": literal("'#DCE4EE'")}},
                            "radius": literal("10D"),
                        }
                    }
                ],
            },
            "drillFilterOtherVisuals": True,
        },
    }
    if kind == "card":
        value["visual"]["objects"] = {
            "categoryLabels": [{"properties": {"show": literal("false")}}],
            "labels": [
                {
                    "properties": {
                        "fontSize": literal("26D"),
                        "color": {"solid": {"color": literal("'#14243B'")}},
                    }
                }
            ],
        }
    dump(REPORT / "definition/pages" / page / "visuals" / name / "visual.json", value)


def report():
    dump(
        REPORT / "definition.pbir",
        {"version": "4.0", "datasetReference": {"byPath": {"path": "../START.SemanticModel"}}},
    )
    dump(
        REPORT / "definition/version.json",
        {"$schema": BASE + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
    )
    dump(
        REPORT / "definition/report.json",
        {
            "$schema": BASE + "report/3.1.0/schema.json",
            "themeCollection": {
                "baseTheme": {
                    "name": "CY24SU10",
                    "reportVersionAtImport": {"visual": "1.8.0", "report": "2.0.0", "page": "1.3.0"},
                    "type": "SharedResources",
                }
            },
        },
    )
    pages = [
        (
            "01_executive",
            "01 · Executive overview",
            [
                "Requests",
                "Known Tokens",
                "Known Estimated Cost USD",
                "Pricing Coverage",
                "Booking Rate All Eligible",
                "Data Mode",
            ],
        ),
        (
            "02_stakeholders",
            "02 · Stakeholder and stage economics",
            [
                "Requests",
                "Eligible Journeys",
                "Reported Bookings",
                "Reported Fulfilments",
                "Reported Retentions",
                "Outcome Coverage",
            ],
        ),
        (
            "03_reliability",
            "03 · Reliability and token accounting",
            [
                "Usage Coverage",
                "Error Rate",
                "P95 Latency ms",
                "Cached Input Share",
                "Mean Ingestion Delay ms",
                "Data Mode",
            ],
        ),
        (
            "04_finance",
            "04 · Contribution and payer ledger",
            [
                "Reported Revenue USD",
                "Reported Pre AI Contribution USD",
                "Cohort Metered Cost USD",
                "Cohort Contribution Before Fixed Fees USD",
                "Reported Invoice Amount USD",
                "Reported Paid Amount USD",
            ],
        ),
        (
            "05_governance",
            "05 · Evidence, coverage and freshness",
            [
                "Unpriced Requests",
                "Pricing Coverage",
                "Usage Coverage",
                "Outcome Coverage",
                "Ingest Idle Seconds",
                "Data Mode",
            ],
        ),
        (
            "06_third_party",
            "06 · Third-party usage and credit governance",
            [
                "Observed Service Uses",
                "Third Party Uses",
                "Unapproved Uses",
                "External Uses After Exhaustion",
                "Exhausted Without Approved Fallback",
                "Governance Charge Coverage",
            ],
        ),
    ]
    dump(
        REPORT / "definition/pages/pages.json",
        {
            "$schema": BASE + "pagesMetadata/1.0.0/schema.json",
            "pageOrder": [p[0] for p in pages],
            "activePageName": pages[0][0],
        },
    )
    for name, title, cards in pages:
        dump(
            REPORT / "definition/pages" / name / "page.json",
            {
                "$schema": BASE + "page/2.0.0/schema.json",
                "name": name,
                "displayName": title,
                "displayOption": "FitToPage",
                "width": 1440,
                "height": 900,
                "objects": {
                    "background": [
                        {
                            "properties": {
                                "color": {"solid": {"color": literal("'#F3F6FB'")}},
                                "transparency": literal("0D"),
                            }
                        }
                    ]
                },
            },
        )
        visual(
            name,
            "date",
            "slicer",
            {"Values": [projection("Date", "date")]},
            24,
            12,
            680 if name == "04_finance" else 900,
            70,
            "Service use observation date · UTC"
            if name == "06_third_party"
            else "Journey cohort / usage date · UTC",
        )
        visual(
            name,
            "actor",
            "slicer",
            {
                "Values": [
                    projection("Governance", "team")
                    if name == "06_third_party"
                    else projection("Stakeholder", "stakeholder_label")
                ]
            },
            728 if name == "04_finance" else 948,
            12,
            320 if name == "04_finance" else 468,
            70,
            "Team" if name == "06_third_party" else "Stakeholder",
        )
        if name == "04_finance":
            visual(
                name,
                "billing-period",
                "slicer",
                {"Values": [projection("Invoices", "period_start")]},
                1072,
                12,
                344,
                70,
                "Invoice billing period start",
            )
        for i, measure in enumerate(cards):
            visual(
                name,
                f"kpi{i}",
                "card",
                {"Values": [projection("Usage", measure, True)]},
                24 + i * 234,
                102,
                220,
                140,
                measure,
            )
        if name == "01_executive":
            visual(
                name,
                "coststage",
                "clusteredBarChart",
                {
                    "Category": [projection("Stage", "stage")],
                    "Y": [projection("Usage", "Known Estimated Cost USD", True)],
                },
                24,
                264,
                680,
                300,
                "Known estimated cost by canonical stage",
            )
            visual(
                name,
                "trend",
                "lineChart",
                {"Category": [projection("Date", "date")], "Y": [projection("Usage", "Requests", True)]},
                728,
                264,
                688,
                300,
                "Requests by UTC usage date",
            )
            cols = [
                projection("Stage", "stage"),
                projection("Usage", "Requests", True),
                projection("Usage", "Known Tokens", True),
                projection("Usage", "Known Estimated Cost USD", True),
                projection("Usage", "Pricing Coverage", True),
            ]
        elif name == "02_stakeholders":
            visual(
                name,
                "axes",
                "tableEx",
                {
                    "Values": [
                        projection("Usage", c)
                        for c in ["stakeholder", "stakeholder_step", "stage", "payer", "beneficiary"]
                    ]
                    + [
                        projection("Usage", m, True)
                        for m in ["Requests", "Known Tokens", "Known Estimated Cost USD"]
                    ]
                },
                24,
                264,
                1392,
                300,
                "Five stakeholder funnels mapped to canonical stages",
            )
            cols = [projection("Journeys", "policy_arm")] + [
                projection("Usage", m, True)
                for m in [
                    "Eligible Journeys",
                    "Reported Bookings",
                    "Booking Rate All Eligible",
                    "Outcome Coverage",
                ]
            ]
        elif name == "03_reliability":
            visual(
                name,
                "models",
                "tableEx",
                {
                    "Values": [projection("Usage", "provider"), projection("Usage", "model")]
                    + [
                        projection("Usage", m, True)
                        for m in ["Requests", "Error Rate", "Usage Coverage", "P95 Latency ms"]
                    ]
                },
                24,
                264,
                1392,
                300,
                "Provider and model reliability · no prompt content",
            )
            cols = [
                projection("Usage", "usage_evidence"),
                projection("Usage", "Requests", True),
                projection("Usage", "Known Tokens", True),
            ]
        elif name == "04_finance":
            visual(
                name,
                "payer",
                "tableEx",
                {
                    "Values": [projection("Usage", "payer")]
                    + [
                        projection("Usage", m, True)
                        for m in ["Requests", "Known Estimated Cost USD", "Pricing Coverage"]
                    ]
                },
                24,
                264,
                1392,
                300,
                "Estimated inference costs by declared payer · separate from invoices",
            )
            cols = [
                projection("Invoices", c)
                for c in ["provider", "payer", "period_start", "period_end", "settlement"]
            ] + [projection("Usage", "Reported Invoice Amount USD", True)]
        elif name == "06_third_party":
            visual(
                name,
                "services",
                "tableEx",
                {
                    "Values": [
                        projection("Governance", c)
                        for c in [
                            "service",
                            "access_route",
                            "approval_status",
                            "funding_basis",
                            "model_evidence",
                        ]
                    ]
                    + [
                        projection("Usage", m, True)
                        for m in [
                            "Observed Service Uses",
                            "Sensitive Unapproved Uses",
                            "Governance Usage Coverage",
                            "Known Reported Service Charge USD",
                            "Governance Charge Coverage",
                        ]
                    ]
                },
                24,
                264,
                1392,
                300,
                "Reported service uses only · charges separate from estimates and invoices",
            )
            cols = [
                projection("Governance", c)
                for c in [
                    "event_id",
                    "occurred_at",
                    "service",
                    "approved_budget_status",
                    "fallback_service",
                    "fallback_approval_status",
                    "allowance_unit",
                    "allowance_remaining",
                    "allowance_limit",
                    "suggested_action",
                ]
            ]
        else:
            visual(
                name,
                "evidence",
                "clusteredBarChart",
                {
                    "Category": [projection("Usage", "usage_evidence")],
                    "Y": [projection("Usage", "Requests", True)],
                },
                24,
                264,
                680,
                300,
                "Producer-supplied evidence class",
            )
            visual(
                name,
                "missing",
                "clusteredBarChart",
                {
                    "Category": [projection("Usage", "model")],
                    "Y": [projection("Usage", "Unpriced Requests", True)],
                },
                728,
                264,
                688,
                300,
                "Models requiring a matched rate version",
            )
            cols = [
                projection("Freshness", c)
                for c in [
                    "data_mode",
                    "queried_at",
                    "latest_ingested_at",
                    "latest_occurred_at",
                    "ingest_idle_seconds",
                ]
            ]
        visual(
            name,
            "detail",
            "tableEx",
            {"Values": cols},
            24,
            588,
            1392,
            288,
            "Allowance snapshots are not additive · association does not establish causation"
            if name == "06_third_party"
            else "Detail and evidence · rates and outcomes remain independently auditable",
        )
    dump(
        ROOT / "START.theme.json",
        {
            "name": "START",
            "dataColors": ["#137C8B", "#3156C8", "#E6A23C", "#8B5CF6", "#DC6577", "#56748F"],
            "background": "#F3F6FB",
            "foreground": "#14243B",
            "tableAccent": "#137C8B",
        },
    )
    dump(
        ROOT / "model-contract.json",
        {
            "tables": {t: list(cols) for t, (_, cols) in TABLES.items()},
            "measures": list(MEASURES),
            "native_desktop_validation": "not_run_in_linux",
            "automatic_page_refresh": "enable_in_desktop_and_verify_capacity_policy",
        },
    )


if __name__ == "__main__":
    semantic_model()
    report()
    print(
        f"Generated START.pbip, {len(TABLES)} DirectQuery tables, {len(MEASURES)} measures and six report pages"
    )
