"""Builds the warehouse from one snapshot: load raw, run dbt with its tests, export Parquet.

Given the previous snapshot as well, it also records which sales were added, removed or changed.
Nothing is exported unless every test passes.

    python -m hdb.build --csv data/raw/resale.csv --out out
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from hdb.contract import COLUMNS
from hdb.site import write_site_data

DBT_DIR = Path(__file__).resolve().parents[2] / "dbt"
TABLES = [
    "dim_date",
    "dim_flat_model",
    "dim_flat_type",
    "dim_town",
    "fct_resale_transactions",
    "fct_sale_revisions",
    "mart_monthly_town_prices",
]


@dataclass(frozen=True)
class Snapshot:
    csv: Path  # plain or gzipped
    day: date


def load_raw(db_path: Path, current: Snapshot, previous: Snapshot | None, history: Path | None) -> int:
    """Load the inputs into a new database, keeping every CSV column as text. Returns the current row count."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)  # always a full rebuild
    columns = ", ".join(COLUMNS)
    with duckdb.connect(str(db_path)) as con:
        con.execute("create schema raw")
        # Without a previous snapshot, compare the current one with itself: no revisions.
        for table, snapshot in (("resale_transactions", current), ("previous_transactions", previous or current)):
            con.execute(
                f"create table raw.{table} as select {columns}, ?::date as snapshot_date "
                "from read_csv(?, header = true, all_varchar = true)",
                [snapshot.day, str(snapshot.csv)],
            )
        if history:
            con.execute("create table raw.revision_history as select * from read_parquet(?)", [str(history)])
        return con.execute("select count(*) from raw.resale_transactions").fetchone()[0]


def run_dbt(db_path: Path, has_history: bool) -> None:
    dbt = Path(sys.executable).with_name("dbt")
    subprocess.run(
        [str(dbt), "build", "--profiles-dir", "."],
        cwd=DBT_DIR,
        env={
            **os.environ,
            "DUCKDB_PATH": str(db_path.resolve()),
            "HAS_REVISION_HISTORY": "1" if has_history else "",
        },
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


def build(
    current: Snapshot, out: Path, db_path: Path, previous: Snapshot | None = None, history: Path | None = None
) -> dict:
    shutil.rmtree(out, ignore_errors=True)  # a failed build must not leave the last run's files behind
    raw_rows = load_raw(db_path, current, previous, history)
    run_dbt(db_path, has_history=history is not None)
    manifest = {"snapshot_date": current.day.isoformat(), "raw_rows": raw_rows, "tables": export(db_path, out)}
    write_site_data(db_path, out / "site")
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
    print(json.dumps(build(Snapshot(args.csv, args.snapshot_date), args.out, args.db), indent=2))


if __name__ == "__main__":
    main()
