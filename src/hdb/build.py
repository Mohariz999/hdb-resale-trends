"""Builds the warehouse from one snapshot: load raw, run dbt with its tests, export Parquet.

Nothing is exported unless every test passes.

    python -m hdb.build --csv data/raw/resale.csv --out out
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from hdb.contract import COLUMNS

DBT_DIR = Path(__file__).resolve().parents[2] / "dbt"
TABLES = [
    "dim_date",
    "dim_flat_model",
    "dim_flat_type",
    "dim_town",
    "fct_resale_transactions",
    "mart_monthly_town_prices",
]


def load_raw(db_path: Path, csv_path: Path, snapshot_date: date) -> int:
    """Create raw.resale_transactions from a CSV (plain or gzipped), keeping every column as text."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)  # always a full rebuild
    columns = ", ".join(COLUMNS)
    with duckdb.connect(str(db_path)) as con:
        con.execute("create schema raw")
        con.execute(
            f"create table raw.resale_transactions as select {columns}, ?::date as snapshot_date "
            "from read_csv(?, header = true, all_varchar = true)",
            [snapshot_date, str(csv_path)],
        )
        return con.execute("select count(*) from raw.resale_transactions").fetchone()[0]


def run_dbt(db_path: Path) -> None:
    dbt = Path(sys.executable).with_name("dbt")
    subprocess.run(
        [str(dbt), "build", "--profiles-dir", "."],
        cwd=DBT_DIR,
        env={**os.environ, "DUCKDB_PATH": str(db_path.resolve())},
        check=True,
    )


def export(db_path: Path, out: Path) -> dict[str, int]:
    """Write each table to Parquet and return the row counts."""
    (out / "tables").mkdir(parents=True)
    counts = {}
    with duckdb.connect(str(db_path), read_only=True) as con:
        for table in TABLES:
            target = out / "tables" / f"{table}.parquet"
            con.execute(f"copy marts.{table} to '{target}' (format parquet, compression zstd)")
            counts[table] = con.execute(f"select count(*) from marts.{table}").fetchone()[0]
    return counts


def build(csv_path: Path, out: Path, snapshot_date: date, db_path: Path) -> dict:
    shutil.rmtree(out, ignore_errors=True)  # a failed build must not leave the last run's files behind
    raw_rows = load_raw(db_path, csv_path, snapshot_date)
    run_dbt(db_path)
    manifest = {"snapshot_date": snapshot_date.isoformat(), "raw_rows": raw_rows, "tables": export(db_path, out)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def main() -> None:
    today = datetime.now(ZoneInfo("Asia/Singapore")).date()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--snapshot-date", type=date.fromisoformat, default=today)
    parser.add_argument("--db", type=Path, default=Path("data/hdb.duckdb"))
    args = parser.parse_args()
    print(json.dumps(build(args.csv, args.out, args.snapshot_date, args.db), indent=2))


if __name__ == "__main__":
    main()
