"""
Load stage: writes clean, transformed rows into the RAW schema of the
warehouse.

The warehouse engine is DuckDB (warehouse.duckdb, a single local file) so the
whole pipeline runs with zero external accounts. The SQL in sql/staging,
sql/warehouse, and sql/marts is written in portable ANSI SQL and is what you
would paste into Snowflake worksheets essentially unchanged -- see
snowflake_sync.py for the actual Snowflake-connector path, which is used
instead of DuckDB automatically when SNOWFLAKE_* env vars are set.

Loads are idempotent: each table has a primary key, and loading a batch
deletes any existing rows with the same keys before inserting, so re-running
the pipeline against the same raw partitions (or a partial rerun after a
failure) never creates duplicates.
"""

import os

import duckdb

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAREHOUSE_PATH = os.path.join(BASE_DIR, "warehouse.duckdb")

RAW_SCHEMAS = {
    "customers": ("customer_id", """
        customer_id VARCHAR, first_name VARCHAR, last_name VARCHAR, email_domain VARCHAR,
        state VARCHAR, credit_tier VARCHAR, signup_date DATE
    """),
    "retailers": ("retailer_id", """
        retailer_id VARCHAR, retailer_name VARCHAR, primary_category VARCHAR,
        region VARCHAR, onboarded_date DATE
    """),
    "products": ("product_id", """
        product_id VARCHAR, product_category VARCHAR, product_name VARCHAR, avg_retail_price DOUBLE
    """),
    "applications": ("application_id", """
        application_id VARCHAR, customer_id VARCHAR, retailer_id VARCHAR, product_id VARCHAR,
        application_date DATE, product_category VARCHAR, purchase_amount DOUBLE,
        risk_score DOUBLE, risk_band VARCHAR, approval_status VARCHAR, decision_reason VARCHAR,
        application_channel VARCHAR, days_since_application INTEGER, ticket_size_band VARCHAR
    """),
    "risk_scores": ("risk_score_id", """
        risk_score_id VARCHAR, application_id VARCHAR, customer_id VARCHAR, risk_score DOUBLE,
        risk_band VARCHAR, score_date DATE, model_version VARCHAR
    """),
    "leases": ("lease_id", """
        lease_id VARCHAR, application_id VARCHAR, customer_id VARCHAR, retailer_id VARCHAR,
        product_category VARCHAR, lease_amount DOUBLE, lease_start_date DATE,
        lease_term_weeks INTEGER, weekly_payment_amount DOUBLE, lease_status VARCHAR,
        is_delinquent_or_charged_off BOOLEAN
    """),
    "payments": ("payment_id", """
        payment_id VARCHAR, lease_id VARCHAR, payment_number INTEGER, due_date DATE,
        paid_date DATE, payment_amount DOUBLE, payment_status VARCHAR,
        days_past_due INTEGER, is_late_or_missed BOOLEAN
    """),
}


def get_connection():
    con = duckdb.connect(WAREHOUSE_PATH)
    con.execute("CREATE SCHEMA IF NOT EXISTS RAW")
    con.execute("CREATE SCHEMA IF NOT EXISTS STAGING")
    con.execute("CREATE SCHEMA IF NOT EXISTS ANALYTICS")
    con.execute("CREATE SCHEMA IF NOT EXISTS MARTS")
    return con


def ensure_raw_tables(con):
    for table, (_, cols) in RAW_SCHEMAS.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS RAW.{table} ({cols})")


def load_known_ids(con, schema: str, table: str, key_field: str) -> set:
    try:
        rows = con.execute(f"SELECT {key_field} FROM {schema}.{table}").fetchall()
        return {r[0] for r in rows}
    except duckdb.CatalogException:
        return set()


def upsert(con, table: str, rows: list) -> int:
    """Deletes any existing rows sharing a primary key with the incoming
    batch, then inserts the batch -- an idempotent load."""
    if not rows:
        return 0
    key_field, _ = RAW_SCHEMAS[table]
    columns = list(rows[0].keys())
    keys = [r[key_field] for r in rows]

    placeholders = ",".join(["?"] * len(keys))
    con.execute(f"DELETE FROM RAW.{table} WHERE {key_field} IN ({placeholders})", keys)

    col_list = ", ".join(columns)
    val_placeholders = ", ".join(["?"] * len(columns))
    con.executemany(
        f"INSERT INTO RAW.{table} ({col_list}) VALUES ({val_placeholders})",
        [[r[c] for c in columns] for r in rows],
    )
    return len(rows)


def execute(con, sql: str, params=None):
    """DuckDB connections support .execute() directly; this thin wrapper
    just gives pipeline.py an engine-agnostic call (see snowflake_sync.py's
    version, which has to go through a cursor instead)."""
    return con.execute(sql, params) if params is not None else con.execute(sql)


def executemany(con, sql: str, rows: list) -> None:
    con.executemany(sql, rows)


def run_sql_file(con, path: str) -> None:
    with open(path) as f:
        lines = f.readlines()
    # strip full-line "--" comments before splitting on ";" so a semicolon
    # inside prose commentary (e.g. "for local dev; on Snowflake...") isn't
    # mistaken for a statement terminator
    code_only = "\n".join(line for line in lines if not line.strip().startswith("--"))
    for statement in [s.strip() for s in code_only.split(";") if s.strip()]:
        con.execute(statement)
