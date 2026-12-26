# HDB Resale Trends

A batch pipeline on Singapore HDB resale transactions. It downloads the full dataset from data.gov.sg, checks it, and builds a tested star schema and a monthly price table with dbt and DuckDB.

**Status:** the local pipeline works. The AWS deployment, daily schedule and website are in progress.

**Data:** [Resale flat prices based on registration date from Jan 2017 onwards](https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view), 247,694 transactions on 26 Dec 2026.

## How it works

1. **Check** (`src/hdb/contract.py`): stops if the columns changed, history is missing, the latest month is stale, or the row count fell by more than 1%.
2. **Load**: the CSV goes into a new DuckDB file with every column as text.
3. **Build** (`dbt/`): one staging view does all the casting. On top sit a fact table, four dimensions and `mart_monthly_town_prices`, with one row per month, town and flat type.
4. **Test**: 32 data tests cover keys, relationships, accepted values, positive prices, and that no sale is lost between raw and the mart.
5. **Export**: tables are written to Parquet only if every test passes.

## Design decisions

- **Full snapshots, not increments.** The whole dataset is one 24.5 MB CSV and builds in seconds. A full rebuild also picks up corrections to older months.
- **Raw is all text.** A malformed value cannot break the load, and all casting is in one model.
- **Exact rounding.** DuckDB divides decimals as floating point, which rounds some half cents the wrong way. Prices per sqm are calculated in whole cents instead.
- **Identical rows are kept.** The source has no transaction ID, so two identical rows may be two real sales.

## Run it locally

Needs Python 3.12.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest
```

To build from a downloaded CSV:

```bash
PYTHONPATH=src .venv/bin/python -m hdb.build --csv data/raw/resale.csv
```
