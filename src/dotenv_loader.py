"""
Minimal `.env` loader -- no external dependency. If a `.env` file exists at
the repo root, populates os.environ from it for any key not already set in
the real shell environment (real env vars always win). `.env` is gitignored
and never committed; `.env.example` documents the variables the cloud sync
scripts (s3_sync.py, snowflake_sync.py) and pipeline.py's LOAD_ENGINE switch
read.
"""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")


def load_dotenv() -> None:
    if not os.path.exists(ENV_PATH):
        return
    with open(ENV_PATH) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)
