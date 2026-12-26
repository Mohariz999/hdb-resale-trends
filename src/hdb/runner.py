"""Entry point for the AWS CodeBuild job: snapshot from S3 -> build and test -> results to S3.

Reads DATA_BUCKET, RAW_KEY and BUILD_ID from the environment. Output goes to builds/<BUILD_ID>/,
and the manifest is uploaded last, so a folder without one is an unfinished build.
"""

import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path

from hdb.build import build

RAW_KEY = re.compile(r"raw/snapshot_date=(\d{4}-\d{2}-\d{2})/[^/]+\.csv\.gz")


def run(s3, bucket: str, raw_key: str, build_id: str) -> dict:
    match = RAW_KEY.fullmatch(raw_key)
    if not match:
        raise ValueError(f"unexpected raw key: {raw_key}")

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        csv_path = work / "snapshot.csv.gz"
        s3.download_file(bucket, raw_key, str(csv_path))
        manifest = build(csv_path, work / "out", date.fromisoformat(match[1]), work / "hdb.duckdb")
        manifest |= {"build_id": build_id, "raw_key": raw_key}

        prefix = f"builds/{build_id}"
        for path in sorted((work / "out" / "tables").glob("*.parquet")):
            s3.upload_file(str(path), bucket, f"{prefix}/tables/{path.name}")
        s3.put_object(
            Bucket=bucket,
            Key=f"{prefix}/manifest.json",
            Body=json.dumps(manifest, indent=2).encode(),
            ContentType="application/json",
        )
    return manifest


def main() -> None:
    import boto3

    env = os.environ
    print(json.dumps(run(boto3.client("s3"), env["DATA_BUCKET"], env["RAW_KEY"], env["BUILD_ID"])))


if __name__ == "__main__":
    main()
