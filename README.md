# HDB Resale Trends

A batch pipeline on Singapore HDB resale transactions. It downloads the full dataset from data.gov.sg, checks it, and builds a tested star schema and a monthly price table with dbt and DuckDB.

**Website:** https://dywajpdycm26l.cloudfront.net

**Status:** the pipeline runs daily on AWS and updates the website.

**Data:** [Resale flat prices based on registration date from Jan 2017 onwards](https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view), 247,694 transactions on 26 Dec 2026.

## How it works

1. **Check** (`src/hdb/contract.py`): stops if the columns changed, history is missing, the latest month is stale, or the row count fell by more than 1%.
2. **Load**: the CSV goes into a new DuckDB file with every column as text.
3. **Build** (`dbt/`): one staging view does all the casting. On top sit a fact table, four dimensions and `mart_monthly_town_prices`, with one row per month, town and flat type.
4. **Test**: data tests cover keys, relationships, accepted values, positive prices, and that no sale is lost between raw and the mart.
5. **Compare**: the snapshot is compared with the previous one to find sales that were added, removed or changed.
6. **Export**: tables are written to Parquet, and the website's data to JSON, only if every test passes.

## On AWS

```mermaid
flowchart LR
    schedule[EventBridge Scheduler<br/>06:00 SGT] --> ingest[Lambda: ingest<br/>new data? passes the checks?]
    ingest -->|no change| done[Stop]
    ingest -->|raw/ snapshot| build[CodeBuild<br/>dbt build + tests on DuckDB]
    build -->|builds/| publish[Lambda: publish]
    publish --> latest[(S3 published/<br/>latest.json)]
    publish --> site[(S3 website data)]
    site --> cdn[CloudFront] --> browser[Browser]
    ingest & build & publish -->|failure| email[Email alert]
```

Step Functions runs the flow, and nothing is left running between runs.

- **All or nothing.** Tables are copied into a new folder, then `latest.json` is switched to it. If any step fails, the previous version stays current.
- **Website data.** The site's JSON files are replaced just before the switch, so an interrupted copy is repeated by the next run. Each page reads one file and never mixes two versions.
- **Failed days retry themselves.** New data is judged against what was last published, so a snapshot whose build failed is picked up again the next day.
- **Replay.** Snapshots are never overwritten. Starting the workflow with `{"raw_key": "raw/snapshot_date=.../....csv.gz"}` rebuilds from any of them.
- **Alerts.** Failures send an email. An alarm covers the case where no run has succeeded for 26 hours.
- **Deploys.** Infrastructure is in `terraform/` and applied by hand after a reviewed plan. Pushes to `main` deploy code through GitHub Actions with short-lived credentials.

## Revision tracking

The source only shows the current state: it has no transaction IDs, no change dates and no record of corrections. `fct_sale_revisions` builds that record by comparing each day's snapshot with the one before.

- **Added** sales include how many months late they were registered. **Removed** sales keep their last known price.
- **Changed** means a new price or remaining lease on a sale that otherwise matches exactly. This is only claimed when the match is one to one; anything ambiguous stays as one removed and one added sale.
- **Typed values are compared, not text**, so reformatted numbers and reordered rows do not count.
- **Every build checks the sum:** yesterday's rows + added - removed must equal today's rows.
- **No gaps or repeats.** The history and the snapshot it was compared against are published together with the tables. After a failed day the next build compares across the gap, and replaying an old snapshot logs nothing.

## Website

`web/` is a Next.js site exported to static files. It compares median prices across up to four towns or flat types, ranks the 26 towns, and has a page per town for searching past sales by block and street.

- **Data is separate from the site.** `src/hdb/site.py` writes one `trends.json` (119 KB gzipped) and one sales file per town (up to 122 KB gzipped). The browser fetches them, so a daily update does not need a new build of the site.
- **Unfinished periods are marked.** The current month or quarter is drawn as a dashed line, and the 12-month figures use complete months only.
- **Views can be shared.** The selection is kept in the address bar.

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

To run the website on that build (needs Node.js 24 or later):

```bash
cd web
npm ci
npm run data
npm run dev
```
