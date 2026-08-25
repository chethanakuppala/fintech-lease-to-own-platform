import duckdb

import load
import validate


def make_customers(n):
    return [{
        "customer_id": f"CUST-{i:06d}", "first_name": "Jane", "last_name": "Doe",
        "email_domain": "gmail.com", "state": "TX", "credit_tier": "Subprime",
        "signup_date": "2025-01-01",
    } for i in range(1, n + 1)]


def test_extracted_equals_loaded_plus_rejected():
    rows = make_customers(5)
    rows.append(rows[0])  # duplicate

    valid, rejected = validate.validate_customers(rows)
    assert len(valid) + len(rejected) == len(rows)
    assert len(rejected) == 1
    assert rejected[0]["reject_reason"] == "duplicate_id"


def test_upsert_is_idempotent():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA RAW")
    load.ensure_raw_tables(con)

    rows = make_customers(5)
    n_loaded = load.upsert(con, "customers", rows)
    assert n_loaded == 5
    count_after_first_load = con.execute("SELECT COUNT(*) FROM RAW.customers").fetchone()[0]
    assert count_after_first_load == 5

    # re-loading the exact same batch must not create duplicate rows
    load.upsert(con, "customers", rows)
    count_after_second_load = con.execute("SELECT COUNT(*) FROM RAW.customers").fetchone()[0]
    assert count_after_second_load == 5


def test_upsert_replaces_changed_row_by_key():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA RAW")
    load.ensure_raw_tables(con)

    rows = make_customers(1)
    load.upsert(con, "customers", rows)

    updated = [{**rows[0], "state": "CA"}]
    load.upsert(con, "customers", updated)

    result = con.execute("SELECT state FROM RAW.customers WHERE customer_id = ?", [rows[0]["customer_id"]]).fetchall()
    assert len(result) == 1
    assert result[0][0] == "CA"
