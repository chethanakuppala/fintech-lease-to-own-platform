# Power BI build guide

`dashboard.html` (built by `build_dashboard.py`) is a self-contained stand-in
for the Power BI report described here, so the project is fully viewable
without a Power BI license. This guide is what to actually build in Power BI
Desktop against the same 5 datamarts, either from `fintech_powerbi_source.xlsx`
(quick path, no warehouse connection needed) or live against `warehouse.duckdb`
/ a real Snowflake `MARTS` schema (production path).

## 1. Connect

**Quick path (Excel source).** Power BI Desktop → Get Data → Excel workbook →
select `fintech_powerbi_source.xlsx` → Navigator → check all 5 tables → Load.
Each sheet was written as a native Excel Table by `build_powerbi_source.py`,
so Power BI picks up typed columns and table names automatically.

**Production path (live Snowflake).** Get Data → Snowflake → enter the
account identifier → Warehouse: (your compute warehouse) → Database: your
database → select the `MARTS` schema → check the same 5 tables → DirectQuery
or Import. This is the mode you'd actually run in an interview follow-up:
same datamarts, same DAX below, just a live connector instead of a workbook.
Point-in-time note: on DuckDB locally, re-running `src/export_marts.py` after
a pipeline run refreshes the Excel source; on Snowflake, a scheduled refresh
(Power BI Service gateway, or just re-publish) picks up new data with zero
model changes, because the marts are the contract, not the raw tables.

## 2. Model relationships

The 5 marts are pre-aggregated (built by the SQL in `sql/marts/`), so this is
intentionally a **thin, mostly-flat model** rather than a full star schema in
Power BI itself — the star schema (`ANALYTICS.DIM_*` / `ANALYTICS.FACT_*`)
already happened in the warehouse. Relationships needed:

| From | To | Cardinality | Notes |
|---|---|---|---|
| `mart_retailer_performance[primary_category]` | `mart_revenue_performance[product_category]` | many-to-one | lets a category slicer filter both retailer and category visuals together |

Everything else stands alone — no relationship needed between
`mart_risk_performance`, `mart_executive_summary`, or `mart_data_quality` and
anything else, since each answers a self-contained question.

## 3. DAX measures

Create these as a `_Measures` table (New Table → `_Measures = { }` as a
placeholder, then add each as a measure against it) so they aren't tied to
one visual's underlying table:

```dax
Approval Rate =
DIVIDE(SUM(mart_retailer_performance[approvals]), SUM(mart_retailer_performance[applications]))

Conversion Rate =
DIVIDE(SUM(mart_retailer_performance[conversions]), SUM(mart_retailer_performance[approvals]))

Default Rate =
DIVIDE(SUM(mart_risk_performance[charged_off_leases]), SUM(mart_risk_performance[leases]))

Delinquency Rate =
DIVIDE(
    SUMX(mart_risk_performance, mart_risk_performance[delinquency_rate_pct] * mart_risk_performance[payments]),
    SUM(mart_risk_performance[payments])
)

Total Lease Volume = SUM(mart_retailer_performance[lease_volume])

Pipeline Success Rate =
DIVIDE(SUM(mart_data_quality[records_loaded]), SUM(mart_data_quality[records_extracted]))

Records Rejected = SUM(mart_data_quality[records_rejected])

Risk Band Approval Rate =
DIVIDE(SUM(mart_risk_performance[approvals]), SUM(mart_risk_performance[applications]))
```

`mart_data_quality` carries both per-table summary rows (`reject_reason` is
blank) and per-defect-type breakdown rows (`records_extracted`/`loaded`/
`rejected` are blank, `reject_reason`/`reject_count` are populated) — the same
row shape `sql/marts/05_mart_data_quality.sql` produces from
`ANALYTICS.PIPELINE_RUN_LOG`. Add two calculated columns to disambiguate them
for visuals:

```dax
Row Type = IF(ISBLANK(mart_data_quality[reject_reason]), "Table Summary", "Defect Breakdown")
```

Filter the "Records processed by table" visual to `Row Type = "Table Summary"`
and the "Quarantined by defect type" visual to `Row Type = "Defect Breakdown"`.

## 4. Pages

**Page 1 — Executive Overview.** Source: `mart_executive_summary` (1 row).
- KPI cards: Applications, Approval Rate, Approved → Lease Conversion,
  Total Lease Volume, Default Rate, Delinquency Rate
- Funnel chart: Applications → Approvals → Leases (3 explicit measures/columns,
  since the mart is already 1 row — use a matrix or 3 stacked KPI cards if a
  native funnel visual isn't installed)
- Card visual: Payments Collected

**Page 2 — Risk.** Source: `mart_risk_performance` (5 rows, one per risk band).
- Clustered bar: Approval Rate by `risk_band`
- Clustered bar: Delinquency Rate by `risk_band`
- Clustered bar: Default Rate by `risk_band`
- Table: full mart detail (applications, approvals, leases, lease_volume,
  avg_risk_score) for the numbers behind every chart
- Sort every visual by `risk_band` ascending (A → E) via Sort by Column

**Page 3 — Retailers.** Source: `mart_retailer_performance` (150 rows).
- Bar chart: Top 15 retailers by Approval Rate (visual-level filter, Top N)
- Bar chart: Top 15 retailers by Total Lease Volume
- Scatter: `avg_risk_score` (x) vs Approval Rate (y), sized by `applications`,
  colored by `primary_category` — shows the risk-vs-approval relationship
  retailer by retailer
- Slicer: `region`, `primary_category`
- Table: full retailer detail, sortable by any column

**Page 4 — Data Quality.** Source: `mart_data_quality`.
- KPI cards: Records Extracted, Records Loaded, Records Rejected, Pipeline
  Success Rate
- Bar chart: `records_extracted` / `records_loaded` / `records_rejected` by
  `table_name` (filtered to `Row Type = "Table Summary"`)
- Bar chart: `reject_count` by `reject_reason` (filtered to
  `Row Type = "Defect Breakdown"`)
- Table: pipeline run history (`run_id`, `run_timestamp`, and the totals),
  showing that a rerun against unchanged data extracts zero new records

This page is the one that demonstrates data-engineering judgment rather than
just dashboard design — it's the same story `dashboard.html`'s Data Quality
tab tells, and the same underlying `ANALYTICS.PIPELINE_RUN_LOG` table both
pull from.

## 5. Formatting notes

- Format every `*_rate_pct` / `*_pct` column as a percentage with 1 decimal
  in Power Query (they're stored as plain numbers, e.g. `41.5`, not `0.415`
  — either divide by 100 in Power Query or set the display format's units
  accordingly and keep it consistent across pages).
- `lease_volume`, `payments_collected` → currency, 0 decimals, thousands
  separator.
- Risk band colors: use an ordinal sequential ramp (light → dark, one hue)
  across A → E rather than 5 unrelated categorical colors — band severity is
  ordered, and the color should say so. See `references/palette.md` in the
  `dataviz` skill for the exact ramp used in `dashboard.html`
  (`--risk-A` … `--risk-E`).
