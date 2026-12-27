from datetime import date

import pytest

from hdb.contract import COLUMNS, ContractError, check

TODAY = date(2026, 12, 26)
HEADER = ",".join(COLUMNS)
ROW = "ANG MO KIO,3 ROOM,108,ANG MO KIO AVE 4,01 TO 03,67,New Generation,1978,60 years 07 months,250000"


MONTHS = [f"{year}-{month:02d}" for year in range(2017, 2027) for month in range(1, 13)]


def snapshot(months=MONTHS, header=HEADER, row=ROW) -> bytes:
    return "\n".join([header, *(f"{m},{row}" for m in months)]).encode()


def test_good_snapshot_is_summarised():
    summary = check(snapshot(), TODAY)
    assert (summary.rows, summary.first_month, summary.last_month) == (120, "2017-01", "2026-12")
    assert summary.monthly_rows == dict.fromkeys(MONTHS, 1)
    assert len(summary.sha256) == 64


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (snapshot(header=HEADER.replace("town", "area")), "columns changed"),
        (snapshot(header=",".join(reversed(COLUMNS))), "columns changed"),
        (b"", "columns changed"),
        (snapshot(months=()), "no rows"),
        (snapshot(row=ROW + ",extra"), "12 fields"),
        (snapshot(months=("2017-01", "2026-13")), "unexpected month"),
        (snapshot(months=("2018-01", "2026-12")), "history starts at"),
        (snapshot(months=("2017-01", "2026-09")), "latest month"),
        (snapshot(months=("2017-01", "2027-01")), "latest month"),
    ],
)
def test_bad_snapshot_is_rejected(body, message):
    with pytest.raises(ContractError, match=message):
        check(body, TODAY)


def test_early_in_the_month_the_latest_sales_can_be_last_month():
    assert check(snapshot(), date(2027, 1, 1)).last_month == "2026-12"


def test_large_row_drop_is_rejected_but_small_corrections_pass():
    body = snapshot()
    assert check(body, TODAY, previous_rows=121).rows == 120
    with pytest.raises(ContractError, match="row count fell"):
        check(body, TODAY, previous_rows=122)


@pytest.mark.parametrize("missing", ["2017-02", "2020-01", "2026-12"])
def test_missing_month_rejected_even_with_unchanged_total(missing):
    before = check(snapshot(), TODAY)
    body = snapshot(["2017-01" if m == missing else m for m in MONTHS])
    with pytest.raises(ContractError, match=f"missing month {missing}"):
        check(body, TODAY, before.rows, before.monthly_rows)


def test_monthly_drop_can_be_hidden_by_growth_elsewhere():
    before = check(snapshot(MONTHS * 5), TODAY)
    check(snapshot(MONTHS * 4 + MONTHS[1:] + ["2026-12"]), TODAY, before.rows, before.monthly_rows)
    with pytest.raises(ContractError, match="2017-01 row count fell from 5 to 3"):
        check(snapshot(MONTHS * 3 + MONTHS[1:] * 2 + ["2026-12"] * 2), TODAY, before.rows, before.monthly_rows)
