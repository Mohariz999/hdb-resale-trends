"""Small S3 helpers shared by the Lambdas."""

import json

from botocore.exceptions import ClientError

LATEST_KEY = "published/latest.json"  # points readers at the current version


def _code(exc: ClientError) -> str:
    return exc.response["Error"]["Code"]


def read_json(s3, bucket: str, key: str) -> dict | None:
    """The parsed object, or None if it does not exist."""
    try:
        return json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
    except ClientError as exc:
        if _code(exc) == "NoSuchKey":
            return None
        raise


def write_json(s3, bucket: str, key: str, value: dict) -> None:
    body = json.dumps(value, indent=2).encode()
    s3.put_object(Bucket=bucket, Key=key, Body=body, ContentType="application/json")


def put_if_absent(s3, bucket: str, key: str, body: bytes) -> bool:
    """Write the object unless the key is taken. S3 makes the check, so stored files never change."""
    try:
        s3.put_object(Bucket=bucket, Key=key, Body=body, IfNoneMatch="*")
        return True
    except ClientError as exc:
        if _code(exc) == "PreconditionFailed":
            return False
        raise
