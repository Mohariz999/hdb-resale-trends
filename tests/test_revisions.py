"""Revision tracking over several days, through the real build and publish code."""

import gzip
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest
from fakes import FakeS3

from hdb.publish import publish
from hdb.runner import run

HEADER, *ROWS = (Path(__file__).parent / "fixtures" / "sample.csv").read_text().splitlines()
PRICE_CHANGED = ROWS[1].replace(",459000", ",460000")
NEW_SALE = "2025-11,BEDOK,3 ROOM,999,NEW UPP CHANGI RD,07 TO 09,68,Improved,1993,66 years 04 months,400000"
LATE_SALE = NEW_SALE.replace("2025-11", "2025-08").replace(",999,", ",998,")


class Days:
    """Publishes one snapshot per call, like the daily workflow."""

    def __init__(self):
        self.s3 = FakeS3()

    def store(self, day: str, rows: list[str]) -> str:
        key = f"raw/snapshot_date={day}/snap.csv.gz"
        self.s3.add(key, gzip.compress("\n".join([HEADER, *rows]).encode()))
        return key

    def publish(self, key: str) -> list[tuple]:
        build_id = f"build-{len(self.s3.writes)}"
        manifest = run(self.s3, "b", key, build_id)
        ingest = {
            "build_id": build_id,
            "raw_key": key,
            "rows": manifest["raw_rows"],
            "sha256": build_id,
            "source_updated_at": build_id,
        }
        publish(self.s3, "b", "site", ingest, datetime(2026, 1, 1, tzinfo=UTC))
        self.manifest = manifest
        return self.revisions(build_id)

    def revisions(self, build_id: str) -> list[tuple]:
        path = Path(self.tmp) / f"{build_id}.parquet"
        path.write_bytes(self.s3.objects[f"published/{build_id}/tables/fct_sale_revisions.parquet"])
        return duckdb.sql(
            "select revision_date::varchar, change_type, block, resale_price::int, previous_resale_price::int, "
            f"months_late from '{path}' order by all"
        ).fetchall()


@pytest.fixture
def days(tmp_path):
    d = Days()
    d.tmp = tmp_path
    return d


def test_added_removed_and_changed_sales_build_up_over_days(days):
    assert days.publish(days.store("2025-11-01", ROWS)) == []

    # Day 2: one price corrected, one sale gone, one new and one registered late.
    day2 = [ROWS[0], PRICE_CHANGED, *ROWS[3:], NEW_SALE, LATE_SALE]
    expected = [
        ("2025-11-02", "added", "998", 400000, None, 3),
        ("2025-11-02", "added", "999", 400000, None, 0),
        ("2025-11-02", "changed", "658B", 460000, 459000, None),
        ("2025-11-02", "removed", "259", 470000, None, None),
    ]
    assert days.publish(days.store("2025-11-02", day2)) == expected

    # Day 3: the new sale is withdrawn. Earlier findings stay.
    day3 = [r for r in day2 if r != NEW_SALE]
    assert days.publish(days.store("2025-11-03", day3)) == [
        *expected,
        ("2025-11-03", "removed", "999", 400000, None, None),
    ]


def test_replaying_an_old_snapshot_logs_nothing_and_does_not_repeat_findings(days):
    first = days.store("2025-11-01", ROWS)
    days.publish(first)
    found = days.publish(days.store("2025-11-02", [*ROWS, NEW_SALE]))
    assert len(found) == 1
    assert days.publish(first) == found
    assert days.manifest["revisions_baseline"] == "raw/snapshot_date=2025-11-02/snap.csv.gz"
    assert days.publish(days.store("2025-11-03", [*ROWS, NEW_SALE])) == found


def test_identical_rows_are_counted_not_merged(days):
    days.publish(days.store("2025-11-01", [*ROWS, NEW_SALE]))
    found = days.publish(days.store("2025-11-02", [*ROWS, NEW_SALE, NEW_SALE, NEW_SALE]))
    assert [f[1] for f in found] == ["added", "added"]


def test_reformatted_numbers_and_row_order_are_not_revisions(days):
    days.publish(days.store("2025-11-01", ROWS))
    reformatted = [r.replace(",67,", ",67.00,").replace(",459000", ",459000.0") for r in reversed(ROWS)]
    assert reformatted != list(reversed(ROWS))
    assert days.publish(days.store("2025-11-02", reformatted)) == []


def test_ambiguous_price_changes_stay_as_removed_and_added(days):
    twin = NEW_SALE.replace(",400000", ",410000")
    days.publish(days.store("2025-11-01", [*ROWS, NEW_SALE, twin]))
    changed = [NEW_SALE.replace(",400000", ",420000"), NEW_SALE.replace(",400000", ",430000")]
    found = days.publish(days.store("2025-11-02", [*ROWS, *changed]))
    assert sorted(f[1] for f in found) == ["added", "added", "removed", "removed"]


def test_first_build_after_this_feature_ships_compares_with_the_published_snapshot(days):
    """The version published before revision tracking has no revisions table or baseline."""
    import json

    old = days.store("2025-11-01", ROWS)
    latest = {"raw_key": old, "path": "published/old/", "tables": {"dim_town": 1}}
    days.s3.add("published/latest.json", json.dumps(latest).encode())
    assert [f[1] for f in days.publish(days.store("2025-11-02", [*ROWS, NEW_SALE]))] == ["added"]
