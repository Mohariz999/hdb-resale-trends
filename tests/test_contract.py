from datetime import date

import pytest

from hdb.contract import COLUMNS, ContractError, check

TODAY = date(2026, 12, 26)
HEADER = ",".join(COLUMNS)
ROW = "ANG MO KIO,3 ROOM,108,ANG MO KIO AVE 4,01 TO 03,67,New Generation,1978,60 years 07 months,250000"


def snapshot(months=("2017-01", "2026-12"), header=HEADER, row=ROW) -> bytes:
    return "\n".join([header, *(f"{m},{row}" for m in months)]).encode()


def test_good_snapshot_is_summarised():
    summary = check(snapshot(), TODAY)
    assert (summary.rows, summary.first_month, summary.last_month) == (2, "2017-01", "2026-12")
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
    body = snapshot(months=["2017-01"] * 98 + ["2026-12"])  # 99 rows
    assert check(body, TODAY, previous_rows=100).rows == 99
    with pytest.raises(ContractError, match="row count fell"):
        check(body, TODAY, previous_rows=101)
