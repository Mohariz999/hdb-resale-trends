# HDB Resale Trends

[![CI](https://github.com/Mohariz999/hdb-resale-trends/actions/workflows/ci.yml/badge.svg)](https://github.com/Mohariz999/hdb-resale-trends/actions/workflows/ci.yml)

A website for looking up HDB resale prices in Singapore since 2017, and the daily pipeline behind it. The pipeline downloads the full dataset from data.gov.sg, checks it, and builds a tested star schema and a monthly price table with dbt and DuckDB on AWS.

**Website:** https://dywajpdycm26l.cloudfront.net

**Stack:** Python, dbt, DuckDB, AWS (Step Functions, Lambda, CodeBuild, S3, CloudFront), Terraform, GitHub Actions, Next.js

**Data:** [Resale flat prices based on registration date from Jan 2017 onwards](https://data.gov.sg/datasets/d_8b84c4ee58e3cfc0ece0d773c8ca6abc/view), 247,694 transactions on 26 Dec 2026.

## Findings

Median resale prices from the 26 Dec 2026 snapshot. "Past 12 months" is Dec 2025 to Nov 2026.

| Flat type | 2017 | Past 12 months | Since 2017 | Past year |
|---|---:|---:|---:|---:|
| 3-room | $301,888 | $440,000 | +46% | -1.1% |
| 4-room | $408,000 | $630,000 | +54% | +0.2% |
| 5-room | $478,000 | $745,000 | +56% | +1.4% |
| Executive | $600,000 | $915,000 | +53% | +2.2% |

- **Prices have levelled off.** The quarterly 4-room median stayed near $400,000 from 2017 to early 2020 and reached $632,800 in Q2 2025. It has been between $625,000 and $633,000 since.
- **Million-dollar sales are still rising.** They were 0.2% of sales in 2017 (46), 6.4% in 2025 (1,593) and 8.2% in 2026 to 26 Dec (2,107).
- **Towns moved very differently.** Since 2017 the 4-room median rose 72% in Sembawang and 71% in Toa Payoh, but 21% in Marine Parade, where only 37 were sold in the past 12 months.
- **The most expensive town costs about twice the cheapest.** The 4-room median is $1,160,000 in the Central Area and $530,000 in Jurong West.

These are medians of whatever was sold. They are not adjusted for flat age, remaining lease or inflation, so part of any change comes from the mix of flats.

## How it works

1. **Check** (`src/hdb/contract.py`): stops on changed columns, missing months, stale data, a total row drop over 1% or a drop over 20% in any previously published month. A new month can start with no sales.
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

- **Versioned builds.** Each build gets a new ID, including replays of the same CSV. Tables and website files are copied into fresh folders before either pointer changes.
- **Website data.** The browser reads `data/current.json` to select a complete set of files under `data/versions/<build_id>/`. An interrupted copy leaves the previous version visible. The first daily run after upgrading creates the pointer even if the source is unchanged. Local exports use the original paths.
- **Failed days retry themselves.** New data is judged against what was last published, so a snapshot whose build failed is picked up again the next day.
- **Replay.** Snapshots are never overwritten. Starting the workflow with `{"raw_key": "raw/snapshot_date=.../....csv.gz"}` rebuilds from any of them.
- **Alerts.** Failures send an email. An alarm covers the case where no run has succeeded for 26 hours.
- **Deploys.** Infrastructure is in `terraform/` and applied by hand after a reviewed plan. Pushes to `main` deploy code through GitHub Actions with short-lived credentials.

## Results

Measured on 26 Dec 2026 with the full dataset.

| Check | Result |
|---|---|
| Run on AWS, from a stored snapshot to updated website data | 47 seconds |
| Run when the source has not changed | stops after 2 seconds |
| Sales and monthly medians recalculated in plain Python from the CSV | 247,694 sales and 13,595 monthly rows, no differences |
| Changes planted in a test snapshot to test revision tracking | 260 of 260 found |
| Renamed column, and an unknown flat type | both runs failed, published data unchanged, alert sent |
| Website data on AWS compared with a local build | all 247,694 sales match |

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

## Limits

- Revision tracking starts from the 26 Dec 2026 snapshot. Earlier corrections cannot be recovered.
- The website pointer is updated before `published/latest.json`. A failure between those writes can leave the website ahead of the tables until the next successful run. Browsers and CloudFront cache the public pointer for five minutes.
- Sales are dated by registration month, not by the day the price was agreed.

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
