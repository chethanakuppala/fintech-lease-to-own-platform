"""
Tiny watermark store used for incremental loading.

Each table gets a `last_loaded_partition` (an S3-style "year=/month=/day="
string) written after a successful run. The next run only extracts
partitions that landed after the watermark, so re-running the pipeline
never re-reads or re-loads data it already processed -- the same mechanism
a Snowflake COPY INTO with a stage-file manifest or an Airflow watermark
table would use in production.

Watermarks are namespaced per warehouse engine (keyed by LOAD_ENGINE, see
pipeline.py) -- the DuckDB warehouse and a real Snowflake warehouse are
different destinations with independent load history, so a partition
already loaded into one is still "new" for the other. Without this, running
the pipeline once locally and then once with LOAD_ENGINE=snowflake would
see every partition as already-loaded and extract nothing.

Stored at logs/watermark.json.
"""

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATERMARK_PATH = os.path.join(BASE_DIR, "logs", "watermark.json")


def _engine() -> str:
    return os.environ.get("LOAD_ENGINE", "duckdb").lower()


def load_watermarks() -> dict:
    if not os.path.exists(WATERMARK_PATH):
        return {}
    with open(WATERMARK_PATH) as f:
        all_engines = json.load(f)
    return all_engines.get(_engine(), {})


def save_watermarks(watermarks: dict) -> None:
    os.makedirs(os.path.dirname(WATERMARK_PATH), exist_ok=True)
    all_engines = {}
    if os.path.exists(WATERMARK_PATH):
        with open(WATERMARK_PATH) as f:
            all_engines = json.load(f)
    all_engines[_engine()] = watermarks
    with open(WATERMARK_PATH, "w") as f:
        json.dump(all_engines, f, indent=2, sort_keys=True)


def get_watermark(table: str) -> str:
    return load_watermarks().get(table, "")


def set_watermark(table: str, partition: str) -> None:
    wm = load_watermarks()
    current = wm.get(table, "")
    if partition > current:
        wm[table] = partition
        save_watermarks(wm)
