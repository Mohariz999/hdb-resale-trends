"""The daily flow: ingest and publish against an in-memory bucket."""

import gzip
import json
from datetime import UTC, date, datetime

import pytest
from botocore.exceptions import ClientError
from fakes import FakeS3
from test_contract import MONTHS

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
        self.updated, self.body, self.downloads = updated, body or csv(*MONTHS), 0

    def last_updated(self):
        return self.updated

    def download(self):
        self.downloads += 1
        return self.body


def finish_build(s3, result):
    """What the CodeBuild job leaves behind."""
    prefix = f"builds/{result['build_id']}"
    manifest = {
        "build_id": result["build_id"],
        "raw_key": result["raw_key"],
        "raw_rows": result["rows"],
        "snapshot_date": TODAY.isoformat(),
        "tables": {"dim_town": 1, "dim_date": 2},
    }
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
    assert result["changed"] and result["rows"] == 120
    assert result["raw_key"] == f"raw/snapshot_date=2026-12-26/{result['sha256'][:12]}.csv.gz"
    assert gzip.decompress(s3.objects[result["raw_key"]]) == csv(*MONTHS)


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
    assert second["build_id"] != first["build_id"]
    assert second["raw_key"] == first["raw_key"]
    assert second["sha256"] == first["sha256"]
    assert s3.writes == [first["raw_key"]]


def test_bad_snapshot_is_not_saved():
    s3 = FakeS3()
    published(s3, Source("t1", csv(*MONTHS, *MONTHS)))
    before = dict(s3.objects)
    with pytest.raises(ContractError, match="row count fell"):
        ingest(s3, "b", TODAY, Source("t2", csv(*MONTHS)))
    assert s3.objects == before


def test_replay_reads_the_stored_snapshot_and_the_next_daily_run_rebuilds():
    old = "raw/snapshot_date=2026-11-02/abc.csv.gz"
    s3 = FakeS3({old: gzip.compress(csv(*MONTHS[:-1]))})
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
    prefix = f"data/versions/{result['build_id']}/"
    assert latest["site_prefix"] == prefix
    assert s3.copies[-2:] == [f"site/{prefix}trends.json", f"site/{prefix}sales/bedok.json"]
    assert json.loads(s3.objects["data/current.json"]) == {"build_id": result["build_id"]}
    assert s3.writes[-2:] == ["data/current.json", "published/latest.json"]


@pytest.mark.parametrize("damage", ["no manifest", "wrong rows", "missing table", "missing site file"])
def test_incomplete_build_leaves_the_current_version_alone(damage):
    s3 = FakeS3()
    published(s3, Source())
    before = s3.objects["published/latest.json"]
    before_site = s3.objects["data/current.json"]
    result = ingest(s3, "b", TODAY, Source("t2", csv(*MONTHS, "2026-12")))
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
    assert s3.objects["data/current.json"] == before_site


def test_replay_preserves_the_original_tables_and_site():
    s3 = FakeS3()
    original = published(s3, Source())
    old = dict(s3.objects)
    result = replay(s3, "b", original["raw_key"])
    assert result["build_id"] != original["build_id"]
    assert result["sha256"] == original["sha256"]
    finish_build(s3, result)
    prefix = f"builds/{result['build_id']}"
    s3.objects[f"{prefix}/tables/dim_town.parquet"] = b"new table"
    s3.objects[f"{prefix}/site/trends.json"] = b'{"new": true}'
    publish(s3, "b", "site", result, NOW)
    for key, data in old.items():
        if key.startswith(("published/", "data/versions/")) and key != "published/latest.json":
            assert s3.objects[key] == data


def test_legacy_publication_upgrades_once_and_checks_previous_months():
    s3 = FakeS3()
    published(s3, Source())
    latest = json.loads(s3.objects["published/latest.json"])
    del latest["monthly_rows"], latest["site_prefix"]
    s3.objects["published/latest.json"] = json.dumps(latest).encode()
    with pytest.raises(ContractError, match="missing month 2026-12"):
        ingest(s3, "b", TODAY, Source("t2", csv(*MONTHS[:-1])))
    assert published(s3, Source())["changed"]
    assert ingest(s3, "b", TODAY, Source()) == {"changed": False}


@pytest.mark.parametrize("failed_key", ["data/current.json", "published/latest.json"])
def test_pointer_failure_leaves_only_complete_versions_and_retries(monkeypatch, failed_key):
    s3 = FakeS3()
    original = published(s3, Source())
    source = Source("t2", csv(*MONTHS, "2026-12"))
    result = ingest(s3, "b", TODAY, source)
    finish_build(s3, result)
    put = s3.put_object

    def fail_pointer(**kwargs):
        if kwargs["Key"] == failed_key:
            raise ClientError({"Error": {"Code": "ServiceUnavailable"}}, "PutObject")
        return put(**kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(s3, "put_object", fail_pointer)
        with pytest.raises(ClientError):
            publish(s3, "b", "site", result, NOW)
    assert json.loads(s3.objects["published/latest.json"])["build_id"] == original["build_id"]
    current = json.loads(s3.objects["data/current.json"])["build_id"]
    expected = original if failed_key == "data/current.json" else result
    assert current == expected["build_id"]
    for name in ("trends.json", "sales/bedok.json"):
        assert f"data/versions/{current}/{name}" in s3.objects
    retry = published(s3, source)
    assert retry["build_id"] != result["build_id"]
    assert json.loads(s3.objects["data/current.json"])["build_id"] == retry["build_id"]
