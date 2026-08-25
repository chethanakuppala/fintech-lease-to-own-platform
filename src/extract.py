"""
Extract stage: reads raw, partitioned "landing zone" files (data/raw/<table>/
year=YYYY/month=MM/day=DD/*.csv) -- the local stand-in for an S3 raw bucket
used throughout this pipeline (see s3_sync.py for the optional real-S3 path).

Only partitions strictly newer than the table's stored watermark are
returned, which is what makes the pipeline incremental: a full historical
load and a same-day incremental drop both flow through this one function.
"""

import csv
import os

from watermark import get_watermark

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")


def list_partitions(table: str) -> list:
    """Returns sorted (partition_key, dir_path) tuples for a table, e.g.
    ("year=2026/month=08/day=24", ".../data/raw/applications/year=2026/month=08/day=24")."""
    table_dir = os.path.join(RAW_DIR, table)
    if not os.path.isdir(table_dir):
        return []
    partitions = []
    for year_dir in sorted(os.listdir(table_dir)):
        y_path = os.path.join(table_dir, year_dir)
        if not os.path.isdir(y_path):
            continue
        for month_dir in sorted(os.listdir(y_path)):
            m_path = os.path.join(y_path, month_dir)
            if not os.path.isdir(m_path):
                continue
            for day_dir in sorted(os.listdir(m_path)):
                d_path = os.path.join(m_path, day_dir)
                if not os.path.isdir(d_path):
                    continue
                key = f"{year_dir}/{month_dir}/{day_dir}"
                partitions.append((key, d_path))
    return sorted(partitions)


def new_partitions(table: str) -> list:
    """Partitions not yet loaded, per the stored watermark."""
    wm = get_watermark(table)
    return [(key, path) for key, path in list_partitions(table) if key > wm]


def read_csv_rows(dir_path: str) -> list:
    rows = []
    for fname in sorted(os.listdir(dir_path)):
        if not fname.endswith(".csv"):
            continue
        with open(os.path.join(dir_path, fname), newline="") as f:
            reader = csv.DictReader(f)
            rows.extend(reader)
    return rows


def extract_table(table: str, incremental: bool = True) -> tuple:
    """Returns (rows, partition_keys_read). If incremental, only reads
    partitions newer than the watermark; otherwise reads everything."""
    partitions = new_partitions(table) if incremental else list_partitions(table)
    rows = []
    keys_read = []
    for key, path in partitions:
        rows.extend(read_csv_rows(path))
        keys_read.append(key)
    return rows, keys_read
