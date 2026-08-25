"""
Reads the MARTS.* tables (and the pipeline run log) out of warehouse.duckdb
and writes:

  datamart_exports/*.csv   -- one small CSV per datamart, the Power BI /
                               Excel source data (also read by build_powerbi_source.py)
  dashboard_data.json       -- aggregates consumed by build_dashboard.py

Run this after src/pipeline.py has populated the warehouse.

Usage: python3 src/export_marts.py
"""

import json
import os

import duckdb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAREHOUSE_PATH = os.path.join(BASE_DIR, "warehouse.duckdb")
EXPORT_DIR = os.path.join(BASE_DIR, "datamart_exports")

MARTS = [
    "MART_EXECUTIVE_SUMMARY",
    "MART_RISK_PERFORMANCE",
    "MART_RETAILER_PERFORMANCE",
    "MART_REVENUE_PERFORMANCE",
    "MART_DATA_QUALITY",
]


def main():
    con = duckdb.connect(WAREHOUSE_PATH, read_only=True)
    os.makedirs(EXPORT_DIR, exist_ok=True)

    tables = {}
    for mart in MARTS:
        df = con.execute(f"SELECT * FROM MARTS.{mart}").fetchdf()
        out_path = os.path.join(EXPORT_DIR, f"{mart.lower()}.csv")
        df.to_csv(out_path, index=False)
        tables[mart] = df
        print(f"  wrote {len(df):>6,} rows -> datamart_exports/{mart.lower()}.csv")

    monthly = con.execute("""
        SELECT
            STRFTIME(application_date, '%Y-%m') AS year_month,
            COUNT(*) AS applications,
            SUM(is_approved) AS approvals,
            SUM(converted_to_lease) AS conversions
        FROM ANALYTICS.FACT_APPLICATIONS
        GROUP BY 1 ORDER BY 1
    """).fetchdf()

    dq_by_table = con.execute("""
        SELECT table_name, SUM(records_extracted) AS extracted, SUM(records_loaded) AS loaded,
               SUM(records_rejected) AS rejected
        FROM ANALYTICS.PIPELINE_RUN_LOG
        WHERE reject_reason IS NULL  -- summary rows only; breakdown rows carry no totals
        GROUP BY table_name
    """).fetchdf()

    dq_by_reason = con.execute("""
        SELECT reject_reason, SUM(reject_count) AS n
        FROM ANALYTICS.PIPELINE_RUN_LOG
        WHERE reject_reason IS NOT NULL
        GROUP BY reject_reason ORDER BY n DESC
    """).fetchdf()

    run_history = con.execute("""
        SELECT run_id, run_timestamp, SUM(records_extracted) AS extracted,
               SUM(records_loaded) AS loaded, SUM(records_rejected) AS rejected
        FROM ANALYTICS.PIPELINE_RUN_LOG
        WHERE reject_reason IS NULL  -- summary rows only; breakdown rows carry no totals
        GROUP BY run_id, run_timestamp ORDER BY run_timestamp
    """).fetchdf()

    summary = tables["MART_EXECUTIVE_SUMMARY"].to_dict(orient="records")[0]

    data = {
        "executive_summary": summary,
        "risk_performance": tables["MART_RISK_PERFORMANCE"].to_dict(orient="records"),
        "retailer_performance": tables["MART_RETAILER_PERFORMANCE"].to_dict(orient="records"),
        "revenue_performance": tables["MART_REVENUE_PERFORMANCE"].to_dict(orient="records"),
        "monthly_trend": monthly.to_dict(orient="records"),
        "data_quality": {
            "by_table": dq_by_table.to_dict(orient="records"),
            "by_reason": dq_by_reason.to_dict(orient="records"),
            "run_history": run_history.to_dict(orient="records"),
        },
    }

    out_path = os.path.join(BASE_DIR, "dashboard_data.json")
    with open(out_path, "w") as f:
        json.dump(data, f, indent=2, default=str)
    print("\nwrote dashboard_data.json")

    con.close()


if __name__ == "__main__":
    main()
