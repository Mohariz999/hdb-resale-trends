"""Ingest Lambda: save a new, checked snapshot to S3 and say whether there is anything to build.

Normal run (event {}): compares data.gov.sg with what is currently published. A build that failed
yesterday was never published, so the same data counts as new again today.

Replay (event {"raw_key": "raw/snapshot_date=.../....csv.gz"}): rebuilds from a stored snapshot.
"""

import gzip
import hashlib
import logging
import os
import re
from datetime import date, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from hdb import contract, datagov, storage

log = logging.getLogger()
log.setLevel(logging.INFO)

RAW_KEY = re.compile(r"raw/snapshot_date=(\d{4}-\d{2}-\d{2})/[0-9A-Za-z_-]+\.csv\.gz")


def _result(raw_key: str, summary: contract.Summary, day: date, source_updated_at: str | None) -> dict:
    return {
        "changed": True,
        "raw_key": raw_key,
        "build_id": f"{day}-{uuid4().hex}",
        "rows": summary.rows,
        "monthly_rows": summary.monthly_rows,
        "sha256": summary.sha256,
        "source_updated_at": source_updated_at,
    }


def replay(s3, bucket: str, raw_key: str) -> dict:
    match = RAW_KEY.fullmatch(raw_key)
    if not match:
        raise ValueError(f"unexpected raw key: {raw_key}")
    day = date.fromisoformat(match[1])
    body = gzip.decompress(s3.get_object(Bucket=bucket, Key=raw_key)["Body"].read())
    # No source time: the next daily run then sees a difference and publishes current data again.
    return _result(raw_key, contract.check(body, day), day, None)


def ingest(s3, bucket: str, today: date, source=datagov) -> dict:
    published = storage.read_json(s3, bucket, storage.LATEST_KEY) or {}

    source_updated_at = source.last_updated()
    # Upgrade a legacy publication once, even if the source hasn't changed.
    versioned = "site_prefix" in published
    if versioned and source_updated_at == published.get("source_updated_at"):
        log.info("no update since %s", source_updated_at)
        return {"changed": False}

    body = source.download()
    if versioned and hashlib.sha256(body).hexdigest() == published.get("sha256"):
        log.info("updated at %s, but the content is the same", source_updated_at)
        return {"changed": False}

    previous_months = published.get("monthly_rows")
    if previous_months is None and published.get("raw_key"):
        # Older manifests have only the total. Recover the baseline once from the saved CSV.
        key = published["raw_key"]
        previous = gzip.decompress(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
        previous_months = contract.check(previous, date.fromisoformat(published["snapshot_date"])).monthly_rows
    summary = contract.check(body, today, published.get("rows"), previous_months)
    raw_key = f"raw/snapshot_date={today}/{summary.sha256[:12]}.csv.gz"
    created = storage.put_if_absent(s3, bucket, raw_key, gzip.compress(body, mtime=0))
    log.info("%s rows, %s %s", summary.rows, "saved" if created else "already had", raw_key)
    return _result(raw_key, summary, today, source_updated_at)


def handler(event, context):
    import boto3

    s3, bucket = boto3.client("s3"), os.environ["DATA_BUCKET"]
    if event.get("raw_key"):
        return replay(s3, bucket, event["raw_key"])
    return ingest(s3, bucket, datetime.now(ZoneInfo("Asia/Singapore")).date())
