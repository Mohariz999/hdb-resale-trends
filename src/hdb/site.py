"""Writes the website's data files from the tested tables.

    trends.json         median prices and sales by town, flat type and month or quarter
    sales/<town>.json   every sale in one town, newest first, loaded only when that town is opened

Files are stored by column with repeated text replaced by an index, which keeps them small.
Medians are always calculated from the sales themselves: monthly medians cannot be averaged into
a correct quarterly or yearly one.
"""

import json
import re
from pathlib import Path

import duckdb

ALL_TOWNS = "Singapore"

# Each sale appears under its own town and once more under ALL_TOWNS.
SALES = f"""
create temp table s as
with sale as (
    select d.month_start, t.town, ft.flat_type, fm.flat_model, f.*
    from marts.fct_resale_transactions as f
    join marts.dim_date as d using (date_key)
    join marts.dim_town as t using (town_key)
    join marts.dim_flat_type as ft using (flat_type_key)
    join marts.dim_flat_model as fm using (flat_model_key)
)
select town as area, * from sale
union all
select '{ALL_TOWNS}' as area, * from sale
"""

MEDIANS = """
    count(*)::int as sales,
    round(median(resale_price))::int as price,
    round(median(price_per_sqm))::int as per_sqm
"""


def slug(town: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", town.lower()).strip("-")


def _write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, separators=(",", ":"), ensure_ascii=False))


def _periods(con, unit: str) -> dict:
    """Medians for every area, flat type and period, keyed "area|flat type"."""
    label = "strftime(p, '%Y-%m')" if unit == "month" else "year(p) || '-Q' || quarter(p)"
    labels = con.execute(
        f"select {label} from (select distinct date_trunc('{unit}', month_start) as p from marts.dim_date) order by p"
    ).fetchall()
    index = {row[0]: i for i, row in enumerate(labels)}
    series: dict[str, dict[str, list[int]]] = {}
    rows = con.execute(
        f"select area, flat_type, {label} as period, {MEDIANS} "
        f"from (select *, date_trunc('{unit}', month_start) as p from s) group by area, flat_type, p order by p"
    ).fetchall()
    for area, flat_type, period, sales, price, per_sqm in rows:
        entry = series.setdefault(f"{area}|{flat_type}", {"at": [], "sales": [], "price": [], "perSqm": []})
        for key, value in zip(entry, (index[period], sales, price, per_sqm), strict=True):
            entry[key].append(value)
    return {"labels": list(index), "series": series}


def _summary(con) -> dict:
    """The last 12 complete months, the 12 before them, and 2017, for each area and flat type."""
    rows = con.execute(
        f"""
        with bounds as (select date_trunc('month', max(snapshot_date)) as this_month from s),
        labelled as (
            select s.*, case
                when month_start >= this_month then null
                when month_start >= this_month - interval 12 month then 'now'
                when month_start >= this_month - interval 24 month then 'yearAgo'
                when year(month_start) = 2017 then 'y2017'
            end as window_name
            from s, bounds
        )
        select area, flat_type, window_name, {MEDIANS}
        from labelled where window_name is not null group by all order by all
        """
    ).fetchall()
    summary: dict[str, dict] = {}
    for area, flat_type, window, sales, price, per_sqm in rows:
        summary.setdefault(f"{area}|{flat_type}", {})[window] = {"sales": sales, "price": price, "perSqm": per_sqm}
    return summary


def _town_sales(con, town: str) -> dict:
    columns = ["month", "flatType", "block", "street", "storey", "sqm", "model", "leaseMonths", "price"]
    rows = con.execute(
        """
        select strftime(month_start, '%Y-%m'), flat_type, block, street_name, storey_min || '-' || storey_max,
               floor_area_sqm::double, flat_model, remaining_lease_months, resale_price::double
        from s where area = ?
        order by month_start desc, street_name, block, storey_min, resale_price,
                 floor_area_sqm, remaining_lease_months, flat_type, flat_model  -- same file from the same data
        """,
        [town],
    ).fetchall()
    out: dict = {"town": town, "count": len(rows), "text": {}, "columns": {}}
    for name, values in zip(columns, zip(*rows, strict=True), strict=True):
        if isinstance(values[0], str):
            words = sorted(set(values))
            index = {word: i for i, word in enumerate(words)}
            out["text"][name] = words
            values = [index[v] for v in values]
        elif isinstance(values[0], float):
            values = [int(v) if v.is_integer() else v for v in values]
        out["columns"][name] = list(values)
    return out


def write_site_data(db_path: Path, out: Path) -> None:
    with duckdb.connect(str(db_path), read_only=True) as con:
        con.execute(SALES)
        snapshot_date, total = con.execute(
            "select max(snapshot_date)::varchar, count(*) from s where area = ?", [ALL_TOWNS]
        ).fetchone()
        towns = [r[0] for r in con.execute("select town from marts.dim_town order by town").fetchall()]
        _write(
            out / "trends.json",
            {
                "snapshotDate": snapshot_date,
                "sales": total,
                "towns": [{"name": t, "slug": slug(t)} for t in towns],
                "months": _periods(con, "month"),
                "quarters": _periods(con, "quarter"),
                "summary": _summary(con),
            },
        )
        for town in towns:
            _write(out / "sales" / f"{slug(town)}.json", _town_sales(con, town))
