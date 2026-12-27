"""Checks a downloaded snapshot before anything is built from it.

The source can change without notice, so a renamed column, a truncated file or a stale copy
stops the run here, before it is stored as the latest snapshot.
"""

import csv
import hashlib
import io
import re
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date

COLUMNS = [
    "month",
    "town",
    "flat_type",
    "block",
    "street_name",
    "storey_range",
    "floor_area_sqm",
    "flat_model",
    "lease_commence_date",
    "remaining_lease",
    "resale_price",
]
FIRST_MONTH = "2017-01"
MAX_ROW_DROP = 0.01  # corrections can remove a few sales; losing over 1% means a broken file
MAX_MONTH_DROP = 0.20
MAX_MONTHS_BEHIND = 2
MONTH = re.compile(r"\d{4}-(0[1-9]|1[0-2])")


class ContractError(ValueError):
    """The snapshot does not look like the dataset this pipeline was built for."""


@dataclass(frozen=True)
class Summary:
    rows: int
    first_month: str
    last_month: str
    sha256: str
    monthly_rows: dict[str, int]

    def as_dict(self) -> dict:
        return asdict(self)


def _month_number(month: str) -> int:
    year, number = month.split("-")
    return int(year) * 12 + int(number)


def check(
    body: bytes, today: date, previous_rows: int | None = None, previous_months: dict[str, int] | None = None
) -> Summary:
    """Return a summary of the snapshot, or raise ContractError."""
    reader = csv.reader(io.StringIO(body.decode("utf-8-sig"), newline=""))
    header = next(reader, None)
    if header != COLUMNS:
        raise ContractError(f"columns changed: expected {COLUMNS}, got {header}")

    rows = 0
    months = Counter()
    for line, row in enumerate(reader, start=2):
        if len(row) != len(COLUMNS):
            raise ContractError(f"line {line} has {len(row)} fields, expected {len(COLUMNS)}")
        months[row[0]] += 1
        rows += 1

    if not rows:
        raise ContractError("the file has no rows")
    bad = sorted(m for m in months if not MONTH.fullmatch(m))
    if bad:
        raise ContractError(f"unexpected month values: {bad[:5]}")

    first, last = min(months), max(months)
    if first != FIRST_MONTH:
        raise ContractError(f"history starts at {first}, expected {FIRST_MONTH}")
    behind = _month_number(f"{today:%Y-%m}") - _month_number(last)
    if behind > MAX_MONTHS_BEHIND or behind < 0:
        raise ContractError(f"latest month is {last}, but today is {today}")
    # A new month may have no registrations yet. Once seen, it must remain present.
    end = max(last, max(previous_months or {}, default=last))
    for number in range(_month_number(first), _month_number(end) + 1):
        year, month = divmod(number - 1, 12)
        label = f"{year:04d}-{month + 1:02d}"
        if label not in months:
            raise ContractError(f"missing month {label}")
    if previous_rows and rows < previous_rows * (1 - MAX_ROW_DROP):
        raise ContractError(f"row count fell from {previous_rows} to {rows}")
    for label, count in (previous_months or {}).items():
        if months[label] < count * (1 - MAX_MONTH_DROP):
            raise ContractError(f"{label} row count fell from {count} to {months[label]}")

    return Summary(rows, first, last, hashlib.sha256(body).hexdigest(), dict(months))
