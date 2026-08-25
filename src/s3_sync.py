"""
Optional real-S3 path. The pipeline itself reads/writes data/raw/ on the
local filesystem, laid out exactly like an S3 bucket
(<table>/year=YYYY/month=MM/day=DD/*.csv) -- this script is what actually
pushes that local landing zone to S3 and pulls it back, for anyone who wants
to run this project against a real bucket instead of (or in addition to) the
local stand-in.

Not wired into src/pipeline.py by design: the pipeline reads data/raw/
directly so the whole project runs with zero AWS account required. Point it
at S3 by running `python3 src/s3_sync.py push` before generate_data.py's
output would otherwise just sit locally, and/or `pull` to hydrate data/raw/
from a bucket someone else populated.

Requires: pip install -r requirements-cloud.txt
Env vars:
    S3_BUCKET      (required)   e.g. fintech-bi-project
    AWS_REGION     (optional, defaults to boto3's configured default)

Usage:
    python3 src/s3_sync.py push   # upload data/raw/ -> s3://$S3_BUCKET/raw/
    python3 src/s3_sync.py pull   # download s3://$S3_BUCKET/raw/ -> data/raw/
"""

import os
import sys

from dotenv_loader import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")


def _client():
    import boto3
    return boto3.client("s3", region_name=os.environ.get("AWS_REGION"))


def push(bucket: str) -> None:
    client = _client()
    n = 0
    for root, _dirs, files in os.walk(RAW_DIR):
        for fname in files:
            local_path = os.path.join(root, fname)
            key = "raw/" + os.path.relpath(local_path, RAW_DIR).replace(os.sep, "/")
            client.upload_file(local_path, bucket, key)
            print(f"  s3://{bucket}/{key}")
            n += 1
    print(f"\nUploaded {n} files to s3://{bucket}/raw/")


def pull(bucket: str) -> None:
    client = _client()
    paginator = client.get_paginator("list_objects_v2")
    n = 0
    for page in paginator.paginate(Bucket=bucket, Prefix="raw/"):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            rel = key[len("raw/"):]
            local_path = os.path.join(RAW_DIR, rel)
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            client.download_file(bucket, key, local_path)
            print(f"  {local_path}")
            n += 1
    print(f"\nDownloaded {n} files from s3://{bucket}/raw/")


if __name__ == "__main__":
    bucket = os.environ.get("S3_BUCKET")
    if not bucket:
        sys.exit("Set S3_BUCKET before running s3_sync.py")
    if len(sys.argv) != 2 or sys.argv[1] not in ("push", "pull"):
        sys.exit("Usage: python3 src/s3_sync.py [push|pull]")
    (push if sys.argv[1] == "push" else pull)(bucket)
