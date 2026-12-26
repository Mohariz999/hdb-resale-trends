"""Publish Lambda: make a finished build the current version.

Tables are copied to published/<build_id>/ first and published/latest.json is replaced last. That
one write is the switch, so readers see either the old version or the new one, never a mix.
"""

import logging
import os
from datetime import UTC, datetime

from hdb import storage

log = logging.getLogger()
log.setLevel(logging.INFO)


class PublishError(RuntimeError):
    """The build is missing or does not match the snapshot it should come from."""


def publish(s3, bucket: str, ingest: dict, now: datetime) -> dict:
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

    latest = {
        **manifest,
        "rows": ingest["rows"],
        "sha256": ingest["sha256"],
        "source_updated_at": ingest["source_updated_at"],
        "published_at": now.isoformat(timespec="seconds"),
        "path": f"published/{build_id}/",
    }
    storage.write_json(s3, bucket, storage.LATEST_KEY, latest)
    log.info("published %s with %s rows", build_id, ingest["rows"])
    return {"build_id": build_id}


def handler(event, context):
    import boto3

    return publish(boto3.client("s3"), os.environ["DATA_BUCKET"], event, datetime.now(UTC))
