import json
import statistics
from datetime import date
from pathlib import Path

import pytest

from hdb.build import Snapshot, build
from hdb.site import slug

SAMPLE = Path(__file__).parent / "fixtures" / "sample.csv"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("site")
    build(Snapshot(SAMPLE, date(2025, 10, 15)), tmp / "out", tmp / "hdb.duckdb")
    return tmp / "out" / "site"


@pytest.fixture(scope="module")
def raw():
    header, *rows = [line.split(",") for line in SAMPLE.read_text().splitlines()]
    return [dict(zip(header, row, strict=True)) for row in rows]


def test_medians_match_the_raw_sales(site, raw):
    quarters = json.loads((site / "trends.json").read_text())["quarters"]
    entry = quarters["series"]["Singapore|4 ROOM"]
    at = quarters["labels"].index("2025-Q3")
    prices = [float(r["resale_price"]) for r in raw if r["flat_type"] == "4 ROOM" and r["month"] < "2025-10"]
    i = entry["at"].index(at)
    assert entry["sales"][i] == len(prices)
    assert entry["price"][i] == pytest.approx(statistics.median(prices), abs=0.51)


@pytest.mark.parametrize("unit", ["months", "quarters"])
def test_every_sale_is_counted_once_per_town_and_once_for_singapore(site, unit):
    series = json.loads((site / "trends.json").read_text())[unit]["series"]
    national = sum(sum(v["sales"]) for k, v in series.items() if k.startswith("Singapore|"))
    towns = sum(sum(v["sales"]) for k, v in series.items() if not k.startswith("Singapore|"))
    assert national == towns == 130


def test_summary_leaves_out_the_current_month(site, raw):
    summary = json.loads((site / "trends.json").read_text())["summary"]
    counted = sum(v["now"]["sales"] for k, v in summary.items() if k.startswith("Singapore|") and "now" in v)
    assert counted == sum(r["month"] < "2025-10" for r in raw)


def test_town_files_hold_every_sale(site, raw):
    found = 0
    for path in (site / "sales").glob("*.json"):
        data = json.loads(path.read_text())
        assert {len(c) for c in data["columns"].values()} == {data["count"]}
        found += data["count"]
    assert found == len(raw)


def test_a_sale_can_be_read_back(site):
    data = json.loads((site / "sales" / "ang-mo-kio.json").read_text())
    i = data["columns"]["price"].index(459000)
    sale = {k: data["text"][k][v[i]] if k in data["text"] else v[i] for k, v in data["columns"].items()}
    assert sale == {
        "month": "2025-08",
        "flatType": "3 ROOM",
        "block": "658B",
        "street": "Ang Mo Kio Ave 3",
        "storey": "1-3",
        "sqm": 67,
        "model": "IMPROVED",
        "leaseMonths": 997,
        "price": 459000,
    }


def test_slug():
    assert slug("Kallang/Whampoa") == "kallang-whampoa"
