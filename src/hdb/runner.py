"""Entry point for the AWS CodeBuild job: snapshot from S3 -> build and test -> results to S3.

Reads DATA_BUCKET, RAW_KEY and BUILD_ID from the environment. Output goes to builds/<BUILD_ID>/,
and the manifest is uploaded last, so a folder without one is an unfinished build.

Revisions are found by comparing with the published version's baseline: the newest snapshot whose
differences are already recorded. The findings and the new baseline are published together with the
tables, so a failed build loses nothing: the next one compares across the gap.
"""

import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path

from hdb import storage
from hdb.build import Snapshot, build

RAW_KEY = re.compile(r"raw/snapshot_date=(\d{4}-\d{2}-\d{2})/[^/]+\.csv\.gz")
REVISIONS = "fct_sale_revisions"
# Kept when the publish step copies the files to the website: browsers and CloudFront ask again after
# five minutes, so new data shows up without clearing any cache.
SITE_HEADERS = {"ContentType": "application/json", "CacheControl": "public, max-age=300"}


def _day(raw_key: str) -> date:
    match = RAW_KEY.fullmatch(raw_key)
    if not match:
        raise ValueError(f"unexpected raw key: {raw_key}")
    return date.fromisoformat(match[1])


def _is_newer(s3, bucket: str, raw_key: str, baseline: str) -> bool:
    """Snapshots are never overwritten, so the time S3 stored them gives their order. Replaying an
    older one must not log differences backwards."""
    stored = [s3.head_object(Bucket=bucket, Key=key)["LastModified"] for key in (raw_key, baseline)]
    return stored[0] > stored[1]


def run(s3, bucket: str, raw_key: str, build_id: str) -> dict:
    day = _day(raw_key)
    published = storage.read_json(s3, bucket, storage.LATEST_KEY) or {}
    baseline = published.get("revisions_baseline") or published.get("raw_key") or raw_key
    compare = raw_key != baseline and _is_newer(s3, bucket, raw_key, baseline)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def fetch(key: str, name: str) -> Path:
            s3.download_file(bucket, key, str(work / name))
            return work / name

        current = Snapshot(fetch(raw_key, "current.csv.gz"), day)
        previous = Snapshot(fetch(baseline, "previous.csv.gz"), _day(baseline)) if compare else None
        history = None
        if REVISIONS in published.get("tables", {}):
            history = fetch(f"{published['path']}tables/{REVISIONS}.parquet", "history.parquet")

        manifest = build(current, work / "out", work / "hdb.duckdb", previous, history)
        manifest |= {
            "build_id": build_id,
            "raw_key": raw_key,
            "revisions_baseline": raw_key if compare else baseline,
        }

        prefix = f"builds/{build_id}"
        for path in sorted((work / "out" / "tables").glob("*.parquet")):
            s3.upload_file(str(path), bucket, f"{prefix}/tables/{path.name}")
        site = work / "out" / "site"
        manifest["site"] = sorted(path.relative_to(site).as_posix() for path in site.rglob("*.json"))
        for name in manifest["site"]:
            s3.upload_file(str(site / name), bucket, f"{prefix}/site/{name}", ExtraArgs=SITE_HEADERS)
        storage.write_json(s3, bucket, f"{prefix}/manifest.json", manifest)
    return manifest


def main() -> None:
    import boto3

    env = os.environ
    print(json.dumps(run(boto3.client("s3"), env["DATA_BUCKET"], env["RAW_KEY"], env["BUILD_ID"])))


if __name__ == "__main__":
    main()
