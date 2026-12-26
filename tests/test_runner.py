import gzip
import subprocess
from pathlib import Path

import pytest
from fakes import FakeS3

from hdb.runner import run

SAMPLE = (Path(__file__).parent / "fixtures" / "sample.csv").read_text()
KEY = "raw/snapshot_date=2026-12-26/abc123.csv.gz"


def bucket(body: str) -> FakeS3:
    return FakeS3({KEY: gzip.compress(body.encode())})


def test_uploads_tables_then_the_manifest_last():
    s3 = bucket(SAMPLE)
    manifest = run(s3, "bucket", KEY, "b1")
    assert manifest["raw_rows"] == 130
    assert manifest["snapshot_date"] == "2026-12-26"
    assert manifest["tables"]["fct_sale_revisions"] == 0
    assert len([key for key in s3.writes if "/tables/" in key]) == 7
    assert "trends.json" in manifest["site"]
    assert {f"builds/b1/site/{name}" for name in manifest["site"]} <= set(s3.objects)
    assert s3.writes[-1] == "builds/b1/manifest.json"


def test_failed_build_uploads_nothing():
    s3 = bucket(SAMPLE.replace("4 ROOM", "4 RM", 1))
    with pytest.raises(subprocess.CalledProcessError):
        run(s3, "bucket", KEY, "b1")
    assert s3.writes == []


def test_rejects_an_unexpected_key():
    with pytest.raises(ValueError, match="unexpected raw key"):
        run(bucket(""), "bucket", "raw/../secrets.csv.gz", "b1")
