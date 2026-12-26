import gzip
import subprocess
from pathlib import Path

import pytest

from hdb.runner import run

SAMPLE = Path(__file__).parent / "fixtures" / "sample.csv"
KEY = "raw/snapshot_date=2026-12-26/abc123.csv.gz"


class FakeS3:
    def __init__(self, body: str):
        self.body = body
        self.written = []

    def download_file(self, bucket, key, path):
        Path(path).write_bytes(gzip.compress(self.body.encode()))

    def upload_file(self, path, bucket, key):
        assert Path(path).stat().st_size > 0
        self.written.append(key)

    def put_object(self, Bucket, Key, Body, ContentType):  # noqa: N803
        self.written.append(Key)


def test_uploads_tables_then_the_manifest_last():
    s3 = FakeS3(SAMPLE.read_text())
    manifest = run(s3, "bucket", KEY, "b1")
    assert manifest["raw_rows"] == 130
    assert manifest["snapshot_date"] == "2026-12-26"
    assert len(s3.written) == 7
    assert s3.written[-1] == "builds/b1/manifest.json"


def test_failed_build_uploads_nothing():
    s3 = FakeS3(SAMPLE.read_text().replace("4 ROOM", "4 RM", 1))
    with pytest.raises(subprocess.CalledProcessError):
        run(s3, "bucket", KEY, "b1")
    assert s3.written == []


def test_rejects_an_unexpected_key():
    with pytest.raises(ValueError, match="unexpected raw key"):
        run(FakeS3(""), "bucket", "raw/../secrets.csv.gz", "b1")
