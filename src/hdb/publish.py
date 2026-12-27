"""Publish Lambda: make a finished build the current version.

Copy all tables and website files to fresh paths before switching either pointer. The public
pointer goes first so a failed switch leaves the private baseline available for the next retry.
"""

import json
import logging
import os
from datetime import UTC, datetime

from hdb import storage

log = logging.getLogger()
log.setLevel(logging.INFO)


class PublishError(RuntimeError):
    """The build is missing or does not match the snapshot it should come from."""


def publish(s3, bucket: str, site_bucket: str, ingest: dict, now: datetime) -> dict:
    build_id = ingest["build_id"]
    manifest = storage.read_json(s3, bucket, f"builds/{build_id}/manifest.json")
    if manifest is None:
        raise PublishError(f"build {build_id} has no manifest")
    if manifest["raw_key"] != ingest["raw_key"] or manifest["raw_rows"] != ingest["rows"]:
        raise PublishError(f"build {build_id} does not match its snapshot")

    for table in manifest["tables"]:
        s3.copy_object(
            Bucket=bucket,
            Key=f"published/{build_id}/tables/{table}.parquet",
            CopySource={"Bucket": bucket, "Key": f"builds/{build_id}/tables/{table}.parquet"},
        )

    site_prefix = f"data/versions/{build_id}/"
    for name in manifest["site"]:
        s3.copy_object(
            Bucket=site_bucket,
            Key=f"{site_prefix}{name}",
            CopySource={"Bucket": bucket, "Key": f"builds/{build_id}/site/{name}"},
        )

    latest = {
        **manifest,
        "rows": ingest["rows"],
        "monthly_rows": ingest.get("monthly_rows"),
        "sha256": ingest["sha256"],
        "source_updated_at": ingest["source_updated_at"],
        "published_at": now.isoformat(timespec="seconds"),
        "path": f"published/{build_id}/",
        "site_prefix": site_prefix,
    }
    s3.put_object(
        Bucket=site_bucket,
        Key="data/current.json",
        Body=json.dumps({"build_id": build_id}).encode(),
        ContentType="application/json",
        CacheControl="public, max-age=300",
    )
    storage.write_json(s3, bucket, storage.LATEST_KEY, latest)
    log.info("published %s with %s rows", build_id, ingest["rows"])
    return {"build_id": build_id}


def handler(event, context):
    import boto3

    env = os.environ
    return publish(boto3.client("s3"), env["DATA_BUCKET"], env["SITE_BUCKET"], event, datetime.now(UTC))
