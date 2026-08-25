"""
Tiny watermark store used for incremental loading.

Each table gets a `last_loaded_partition` (an S3-style "year=/month=/day="
string) written after a successful run. The next run only extracts
partitions that landed after the watermark, so re-running the pipeline
never re-reads or re-loads data it already processed -- the same mechanism
a Snowflake COPY INTO with a stage-file manifest or an Airflow watermark
table would use in production.

Stored at logs/watermark.json.
"""

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATERMARK_PATH = os.path.join(BASE_DIR, "logs", "watermark.json")


def load_watermarks() -> dict:
    if not os.path.exists(WATERMARK_PATH):
        return {}
    with open(WATERMARK_PATH) as f:
        return json.load(f)


def save_watermarks(watermarks: dict) -> None:
    os.makedirs(os.path.dirname(WATERMARK_PATH), exist_ok=True)
    with open(WATERMARK_PATH, "w") as f:
        json.dump(watermarks, f, indent=2, sort_keys=True)


def get_watermark(table: str) -> str:
    return load_watermarks().get(table, "")


def set_watermark(table: str, partition: str) -> None:
    wm = load_watermarks()
    current = wm.get(table, "")
    if partition > current:
        wm[table] = partition
        save_watermarks(wm)
