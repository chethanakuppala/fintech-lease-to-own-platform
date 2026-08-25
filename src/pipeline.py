"""
Pipeline orchestrator:

    Extract -> Validate -> Clean/Transform -> Quality checks -> Load (RAW)
        -> SQL: STAGING -> ANALYTICS (fact/dim) -> MARTS -> Log results

Rerunnable and incremental: each table's extract only reads raw partitions
newer than its stored watermark (src/watermark.py), and every load is an
idempotent upsert (src/load.py), so running this twice in a row on the same
data is a no-op the second time, and dropping in a new day's raw partition
only processes the new rows.

Usage:
    python3 src/pipeline.py              # incremental (default), local DuckDB warehouse
    python3 src/pipeline.py --full       # ignore watermarks, reload everything
    LOAD_ENGINE=snowflake python3 src/pipeline.py   # load into real Snowflake instead
                                                     # (requires SNOWFLAKE_* env vars --
                                                     # see CLOUD_SETUP.md)
"""

import csv
import json
import os
import sys
import uuid
from datetime import date, datetime, timezone

import extract
import transform
import validate
from dotenv_loader import load_dotenv
from watermark import set_watermark

load_dotenv()

if os.environ.get("LOAD_ENGINE", "duckdb").lower() == "snowflake":
    import snowflake_sync as load
else:
    import load

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REJECTED_DIR = os.path.join(BASE_DIR, "data", "rejected")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
SQL_DIR = os.path.join(BASE_DIR, "sql")

AS_OF = date(2026, 8, 25)


def write_rejected(table: str, run_id: str, rejected: list) -> str:
    if not rejected:
        return ""
    out_dir = os.path.join(REJECTED_DIR, table)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"run_{run_id}.csv")
    fieldnames = list(rejected[0].keys())
    for row in rejected[1:]:
        for k in row.keys():
            if k not in fieldnames:
                fieldnames.append(k)
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rejected)
    return out_path


def reason_breakdown(rejected: list) -> dict:
    counts = {}
    for row in rejected:
        reason = row.get("reject_reason", "unknown")
        counts[reason] = counts.get(reason, 0) + 1
    return counts


def print_table_report(table: str, extracted: int, loaded: int, rejected: list) -> None:
    print(f"\n[{table}]")
    print(f"  {extracted:>8,} records extracted")
    print(f"  {loaded:>8,} passed validation and loaded")
    print(f"  {len(rejected):>8,} quarantined")
    for reason, count in sorted(reason_breakdown(rejected).items(), key=lambda kv: -kv[1]):
        print(f"      {reason:<38} {count:>6,}")


def run(incremental: bool = True) -> dict:
    run_id = uuid.uuid4().hex[:12]
    run_timestamp = datetime.now(timezone.utc).isoformat()

    con = load.get_connection()
    load.ensure_raw_tables(con)
    load.execute(con, """
        CREATE TABLE IF NOT EXISTS ANALYTICS.PIPELINE_RUN_LOG (
            run_id VARCHAR, run_timestamp TIMESTAMP, table_name VARCHAR,
            records_extracted INTEGER, records_loaded INTEGER, records_rejected INTEGER,
            reject_reason VARCHAR, reject_count INTEGER
        )
    """)

    run_summary = {"run_id": run_id, "run_timestamp": run_timestamp, "tables": {}}
    watermarks_advanced = {}

    def log_and_load(table: str, raw_rows: list, keys_read: list, valid_rows: list, rejected_rows: list,
                      key_field: str, upsert_rows: list = None):
        loaded_rows = upsert_rows if upsert_rows is not None else valid_rows
        n_loaded = load.upsert(con, table, loaded_rows)
        rej_path = write_rejected(table, run_id, rejected_rows)
        print_table_report(table, len(raw_rows), n_loaded, rejected_rows)

        # one summary row per table (reject_reason IS NULL) carrying the
        # extracted/loaded/rejected totals, plus one row per distinct
        # reject reason (reject_reason/reject_count only) -- kept separate
        # so SUM(records_extracted) doesn't get multiplied by the number of
        # distinct defect types found in a batch
        breakdown = reason_breakdown(rejected_rows)
        log_rows = [(run_id, run_timestamp, table, len(raw_rows), n_loaded, len(rejected_rows), None, None)]
        log_rows += [(run_id, run_timestamp, table, None, None, None, reason, cnt)
                     for reason, cnt in breakdown.items()]
        load.executemany(
            con, "INSERT INTO ANALYTICS.PIPELINE_RUN_LOG VALUES (?, ?, ?, ?, ?, ?, ?, ?)", log_rows
        )
        run_summary["tables"][table] = {
            "records_extracted": len(raw_rows), "records_loaded": n_loaded,
            "records_rejected": len(rejected_rows), "reject_breakdown": breakdown,
            "rejected_file": os.path.relpath(rej_path, BASE_DIR) if rej_path else None,
        }
        if keys_read:
            watermarks_advanced[table] = max(keys_read)

    print("=" * 70)
    print(f"PIPELINE RUN {run_id}  ({run_timestamp} UTC)")
    print("=" * 70)

    # --- Dimensions --------------------------------------------------
    cust_raw, cust_keys = extract.extract_table("customers", incremental)
    cust_valid, cust_rej = validate.validate_customers(cust_raw)
    log_and_load("customers", cust_raw, cust_keys, cust_valid, cust_rej, "customer_id")

    ret_raw, ret_keys = extract.extract_table("retailers", incremental)
    ret_valid, ret_rej = validate.validate_retailers(ret_raw)
    log_and_load("retailers", ret_raw, ret_keys, ret_valid, ret_rej, "retailer_id")

    prod_raw, prod_keys = extract.extract_table("products", incremental)
    prod_valid, prod_rej = validate.validate_products(prod_raw)
    log_and_load("products", prod_raw, prod_keys, prod_valid, prod_rej, "product_id")

    known_customer_ids = load.load_known_ids(con, "RAW", "customers", "customer_id")
    known_retailer_ids = load.load_known_ids(con, "RAW", "retailers", "retailer_id")

    # --- Applications --------------------------------------------------
    app_raw, app_keys = extract.extract_table("applications", incremental)
    already_loaded_app_ids = load.load_known_ids(con, "RAW", "applications", "application_id")
    app_valid, app_rej_validation = validate.validate_applications(
        app_raw, known_customer_ids, known_retailer_ids, already_loaded_app_ids
    )
    app_clean, app_rej_category = transform.transform_applications(app_valid, AS_OF)
    app_rejected = app_rej_validation + app_rej_category
    log_and_load("applications", app_raw, app_keys, app_clean, app_rejected, "application_id")

    known_application_ids = load.load_known_ids(con, "RAW", "applications", "application_id")

    # --- Risk scores --------------------------------------------------
    risk_raw, risk_keys = extract.extract_table("risk_scores", incremental)
    risk_valid, risk_rej = validate.validate_risk_scores(risk_raw, known_application_ids)
    risk_clean = transform.transform_risk_scores(risk_valid)
    log_and_load("risk_scores", risk_raw, risk_keys, risk_clean, risk_rej, "risk_score_id")

    # --- Leases --------------------------------------------------
    lease_raw, lease_keys = extract.extract_table("leases", incremental)
    lease_valid, lease_rej = validate.validate_leases(lease_raw, known_application_ids)
    lease_clean = transform.transform_leases(lease_valid)
    log_and_load("leases", lease_raw, lease_keys, lease_clean, lease_rej, "lease_id")

    known_lease_ids = load.load_known_ids(con, "RAW", "leases", "lease_id")

    # --- Payments --------------------------------------------------
    pay_raw, pay_keys = extract.extract_table("payments", incremental)
    pay_valid, pay_rej = validate.validate_payments(pay_raw, known_lease_ids)
    pay_clean = transform.transform_payments(pay_valid)
    log_and_load("payments", pay_raw, pay_keys, pay_clean, pay_rej, "payment_id")

    con.commit() if hasattr(con, "commit") else None

    # --- SQL: STAGING -> ANALYTICS -> MARTS --------------------------------
    print("\n" + "=" * 70)
    print("Running SQL transformations (STAGING -> ANALYTICS -> MARTS)")
    print("=" * 70)
    for subdir in ("staging", "warehouse", "marts"):
        d = os.path.join(SQL_DIR, subdir)
        for fname in sorted(os.listdir(d)):
            if fname.endswith(".sql"):
                print(f"  running sql/{subdir}/{fname}")
                load.run_sql_file(con, os.path.join(d, fname))

    # --- Watermarks --------------------------------------------------
    for table, partition_key in watermarks_advanced.items():
        set_watermark(table, partition_key)

    # --- Reconciliation & totals --------------------------------------------------
    total_extracted = sum(t["records_extracted"] for t in run_summary["tables"].values())
    total_loaded = sum(t["records_loaded"] for t in run_summary["tables"].values())
    total_rejected = sum(t["records_rejected"] for t in run_summary["tables"].values())
    run_summary["totals"] = {
        "records_extracted": total_extracted, "records_loaded": total_loaded,
        "records_rejected": total_rejected,
    }
    assert total_loaded + total_rejected == total_extracted, "reconciliation check failed"

    print("\n" + "=" * 70)
    print("RECONCILIATION")
    print("=" * 70)
    print(f"  Raw records extracted: {total_extracted:>10,}")
    print(f"  Loaded to warehouse:   {total_loaded:>10,}")
    print(f"  Rejected/quarantined:  {total_rejected:>10,}")
    print(f"  {'-' * 30}")
    print(f"  Total:                 {total_loaded + total_rejected:>10,}")
    print(f"\n  Pipeline success rate: {100.0 * total_loaded / total_extracted:.2f}%" if total_extracted else "")

    os.makedirs(LOGS_DIR, exist_ok=True)
    run_log_path = os.path.join(LOGS_DIR, f"run_{run_id}.json")
    with open(run_log_path, "w") as f:
        json.dump(run_summary, f, indent=2, default=str)
    latest_path = os.path.join(LOGS_DIR, "latest_run.json")
    with open(latest_path, "w") as f:
        json.dump(run_summary, f, indent=2, default=str)

    con.close()
    print(f"\nRun log written to {os.path.relpath(run_log_path, BASE_DIR)}")
    return run_summary


if __name__ == "__main__":
    full = "--full" in sys.argv
    run(incremental=not full)
