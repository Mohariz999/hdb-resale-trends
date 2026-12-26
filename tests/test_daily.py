"""The daily flow: ingest and publish against an in-memory bucket."""

import gzip
import json
from datetime import UTC, date, datetime

import pytest
from botocore.exceptions import ClientError
from fakes import FakeS3

from hdb.contract import COLUMNS, ContractError
from hdb.ingest import ingest, replay
from hdb.publish import PublishError, publish

TODAY = date(2026, 12, 26)
NOW = datetime(2026, 12, 26, tzinfo=UTC)
ROW = "ANG MO KIO,3 ROOM,108,ANG MO KIO AVE 4,01 TO 03,67,New Generation,1978,60 years 07 months,250000"


def csv(*months):
    return "\n".join([",".join(COLUMNS), *(f"{m},{ROW}" for m in months)]).encode()


class Source:
    def __init__(self, updated="t1", body=None):
        self.updated, self.body, self.downloads = updated, body or csv("2017-01", "2026-12"), 0

    def last_updated(self):
        return self.updated

    def download(self):
        self.downloads += 1
        return self.body


def finish_build(s3, result):
    """What the CodeBuild job leaves behind."""
    prefix = f"builds/{result['build_id']}"
    manifest = {"raw_key": result["raw_key"], "raw_rows": result["rows"], "tables": {"dim_town": 1, "dim_date": 2}}
    manifest["site"] = ["trends.json", "sales/bedok.json"]
    s3.objects[f"{prefix}/manifest.json"] = json.dumps(manifest).encode()
    for table in manifest["tables"]:
        s3.objects[f"{prefix}/tables/{table}.parquet"] = b"parquet"
    for name in manifest["site"]:
        s3.objects[f"{prefix}/site/{name}"] = b"{}"


def published(s3, source):
    result = ingest(s3, "b", TODAY, source)
    finish_build(s3, result)
    publish(s3, "b", "site", result, NOW)
    return result


def test_first_run_saves_the_snapshot():
    s3 = FakeS3()
    result = ingest(s3, "b", TODAY, Source())
    assert result["changed"] and result["rows"] == 2
    assert result["raw_key"] == f"raw/snapshot_date=2026-12-26/{result['sha256'][:12]}.csv.gz"
    assert gzip.decompress(s3.objects[result["raw_key"]]) == csv("2017-01", "2026-12")


def test_nothing_is_downloaded_when_the_source_has_not_changed():
    s3, source = FakeS3(), Source()
    published(s3, source)
    assert ingest(s3, "b", TODAY, source) == {"changed": False}
    assert source.downloads == 1


def test_new_timestamp_with_the_same_content_is_not_a_change():
    s3 = FakeS3()
    published(s3, Source("t1"))
    assert ingest(s3, "b", TODAY, Source("t2")) == {"changed": False}


def test_data_from_a_failed_build_is_tried_again_without_a_second_copy():
    s3 = FakeS3()
    first = ingest(s3, "b", TODAY, Source())  # build fails, so nothing is published
    second = ingest(s3, "b", TODAY, Source())
    assert second == first
    assert s3.writes == [first["raw_key"]]


def test_bad_snapshot_is_not_saved():
    s3 = FakeS3()
    published(s3, Source("t1", csv(*["2017-01"] * 200, "2026-12")))
    before = dict(s3.objects)
    with pytest.raises(ContractError, match="row count fell"):
        ingest(s3, "b", TODAY, Source("t2", csv("2017-01", "2026-12")))
    assert s3.objects == before


def test_replay_reads_the_stored_snapshot_and_the_next_daily_run_rebuilds():
    old = "raw/snapshot_date=2026-11-02/abc.csv.gz"
    s3 = FakeS3({old: gzip.compress(csv("2017-01", "2026-11"))})
    published(s3, Source())
    result = replay(s3, "b", old)
    assert result["raw_key"] == old and result["build_id"].startswith("2026-11-02-")
    finish_build(s3, result)
    publish(s3, "b", "site", result, NOW)
    assert ingest(s3, "b", TODAY, Source())["changed"]


def test_replay_rejects_other_keys():
    with pytest.raises(ValueError, match="unexpected raw key"):
        replay(FakeS3(), "b", "published/latest.json")


def test_latest_is_written_last():
    s3 = FakeS3()
    result = published(s3, Source())
    assert s3.writes[-1] == "published/latest.json"
    latest = json.loads(s3.objects["published/latest.json"])
    assert latest["path"] == f"published/{result['build_id']}/"
    assert f"{latest['path']}tables/dim_town.parquet" in s3.objects
    assert s3.copies[-2:] == ["site/data/trends.json", "site/data/sales/bedok.json"]


@pytest.mark.parametrize("damage", ["no manifest", "wrong rows", "missing table", "missing site file"])
def test_incomplete_build_leaves_the_current_version_alone(damage):
    s3 = FakeS3()
    published(s3, Source())
    before = s3.objects["published/latest.json"]
    result = ingest(s3, "b", TODAY, Source("t2", csv("2017-01", "2026-12", "2026-12")))
    finish_build(s3, result)
    prefix = f"builds/{result['build_id']}"
    if damage == "no manifest":
        del s3.objects[f"{prefix}/manifest.json"]
    elif damage == "wrong rows":
        result["rows"] += 1
    elif damage == "missing table":
        del s3.objects[f"{prefix}/tables/dim_date.parquet"]
    else:
        del s3.objects[f"{prefix}/site/sales/bedok.json"]
    with pytest.raises((PublishError, ClientError)):
        publish(s3, "b", "site", result, NOW)
    assert s3.objects["published/latest.json"] == before
