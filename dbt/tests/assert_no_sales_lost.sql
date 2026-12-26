-- Every raw row must reach the fact table and be counted once in the mart.
with counts as (
    select
        (select count(*) from {{ source('raw', 'resale_transactions') }}) as raw_rows,
        (select count(*) from {{ ref('fct_resale_transactions') }}) as fact_rows,
        (select sum(transactions) from {{ ref('mart_monthly_town_prices') }}) as mart_rows
)
select * from counts
where raw_rows <> fact_rows or raw_rows <> mart_rows
