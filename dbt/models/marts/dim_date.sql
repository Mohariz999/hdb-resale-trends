-- Dimension: one row per month, with no gaps between the first and last sale.
with bounds as (
    select min(transaction_month) as first_month, max(transaction_month) as last_month
    from {{ ref('stg_resale_transactions') }}
),

months as (
    select unnest(generate_series(first_month, last_month, interval 1 month))::date as month_start
    from bounds
)

select
    year(month_start) * 100 + month(month_start) as date_key,  -- e.g. 202609
    month_start,
    year(month_start) as year,
    quarter(month_start) as quarter,
    month(month_start) as month_number,
    strftime(month_start, '%B') as month_name,
    strftime(month_start, '%Y-%m') as year_month
from months
