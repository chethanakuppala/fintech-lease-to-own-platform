"""
Optional real-Snowflake load path, implementing the same interface as
load.py (get_connection / ensure_raw_tables / load_known_ids / upsert /
run_sql_file) so it's a drop-in replacement -- point src/pipeline.py at this
module instead of load.py and every extract/validate/transform stage, the
SQL in sql/staging|warehouse|marts, and the reject/watermark logic are
unchanged. That substitutability is the point: the warehouse engine is a
swappable implementation detail behind one small interface, not something
baked into the pipeline logic.

Uses a real Snowflake MERGE for idempotent upserts (load.py's DuckDB path
uses DELETE + INSERT, which is the local-engine equivalent of the same idea).

Requires: pip install -r requirements-cloud.txt
Env vars (all required):
    SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, SNOWFLAKE_PASSWORD,
    SNOWFLAKE_WAREHOUSE, SNOWFLAKE_DATABASE
Optional:
    SNOWFLAKE_ROLE

To switch the pipeline over:
    # in src/pipeline.py
    import snowflake_sync as load   # instead of: import load
"""

import os

from dotenv_loader import load_dotenv
from load import RAW_SCHEMAS  # reuse the one schema definition, don't duplicate it

load_dotenv()


def get_connection():
    import snowflake.connector

    # use "?" placeholders (qmark) instead of the connector's pyformat
    # default, so the same parameterized SQL in pipeline.py and this
    # module works unchanged against both DuckDB and Snowflake
    snowflake.connector.paramstyle = "qmark"

    con = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        role=os.environ.get("SNOWFLAKE_ROLE"),
    )
    cur = con.cursor()
    for schema in ("RAW", "STAGING", "ANALYTICS", "MARTS"):
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    return con


def ensure_raw_tables(con) -> None:
    cur = con.cursor()
    for table, (_, cols) in RAW_SCHEMAS.items():
        cur.execute(f"CREATE TABLE IF NOT EXISTS RAW.{table} ({cols})")


def load_known_ids(con, schema: str, table: str, key_field: str) -> set:
    cur = con.cursor()
    try:
        cur.execute(f"SELECT {key_field} FROM {schema}.{table}")
        return {row[0] for row in cur.fetchall()}
    except Exception:
        return set()


def upsert(con, table: str, rows: list) -> int:
    """MERGE-based idempotent load: stage the batch into a temp table, then
    MERGE it into RAW.<table> on the primary key."""
    if not rows:
        return 0
    key_field, cols_ddl = RAW_SCHEMAS[table]
    columns = list(rows[0].keys())
    cur = con.cursor()

    stage = f"RAW._STAGE_{table}"
    cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {stage} ({cols_ddl})")

    col_list = ", ".join(columns)
    placeholders = ", ".join(["?"] * len(columns))
    cur.executemany(
        f"INSERT INTO {stage} ({col_list}) VALUES ({placeholders})",
        [[r[c] for c in columns] for r in rows],
    )

    set_clause = ", ".join(f"t.{c} = s.{c}" for c in columns if c != key_field)
    insert_cols = ", ".join(columns)
    insert_vals = ", ".join(f"s.{c}" for c in columns)
    cur.execute(f"""
        MERGE INTO RAW.{table} t
        USING {stage} s
        ON t.{key_field} = s.{key_field}
        WHEN MATCHED THEN UPDATE SET {set_clause}
        WHEN NOT MATCHED THEN INSERT ({insert_cols}) VALUES ({insert_vals})
    """)
    cur.execute(f"DROP TABLE IF EXISTS {stage}")
    return len(rows)


def execute(con, sql: str, params=None):
    """Snowflake connections don't support .execute() directly the way
    DuckDB's do -- always go through a cursor."""
    cur = con.cursor()
    cur.execute(sql, params) if params is not None else cur.execute(sql)
    return cur


def executemany(con, sql: str, rows: list) -> None:
    con.cursor().executemany(sql, rows)


def run_sql_file(con, path: str) -> None:
    with open(path) as f:
        lines = f.readlines()
    code_only = "\n".join(line for line in lines if not line.strip().startswith("--"))
    cur = con.cursor()
    for statement in [s.strip() for s in code_only.split(";") if s.strip()]:
        cur.execute(statement)
