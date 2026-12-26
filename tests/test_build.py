import subprocess
from datetime import date
from pathlib import Path

import duckdb
import pytest

from hdb.build import Snapshot, build

SAMPLE = Path(__file__).parent / "fixtures" / "sample.csv"
DAY = date(2026, 12, 26)


def run(tmp_path, csv_path):
    return build(Snapshot(csv_path, DAY), tmp_path / "out", tmp_path / "db" / "hdb.duckdb")


def test_sample_builds_and_exports(tmp_path):
    manifest = run(tmp_path, SAMPLE)
    assert manifest["raw_rows"] == manifest["tables"]["fct_resale_transactions"] == 130
    fact = tmp_path / "out" / "tables" / "fct_resale_transactions.parquet"
    sale = duckdb.sql(
        f"select price_per_sqm, remaining_lease_months, storey_min, storey_max, street_name from '{fact}' "
        "where block = '658B' and resale_price = 459000"
    ).fetchall()[0]
    assert [str(v) for v in sale] == ["6850.75", "997", "1", "3", "Ang Mo Kio Ave 3"]


@pytest.mark.parametrize(("old", "new"), [("4 ROOM", "4 RM"), (",459000", ",0")])
def test_failed_data_test_exports_nothing(tmp_path, old, new):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "manifest.json").write_text("previous run")
    bad = tmp_path / "bad.csv"
    bad.write_text(SAMPLE.read_text().replace(old, new, 1))
    with pytest.raises(subprocess.CalledProcessError):
        run(tmp_path, bad)
    assert not (tmp_path / "out").exists()


def test_half_cents_round_up(tmp_path):
    # 503829 / 120 is exactly 4198.575
    csv_path = tmp_path / "half.csv"
    header = SAMPLE.read_text().splitlines()[0]
    csv_path.write_text(
        f"{header}\n2026-12,JURONG EAST,5 ROOM,227,JURONG EAST ST 21,01 TO 03,120,Improved,1984,65 years,503829\n"
    )
    run(tmp_path, csv_path)
    mart = tmp_path / "out" / "tables" / "mart_monthly_town_prices.parquet"
    row = duckdb.sql(f"select median_price_per_sqm, avg_price_per_sqm from '{mart}'").fetchall()[0]
    assert [str(v) for v in row] == ["4198.58", "4198.58"]
