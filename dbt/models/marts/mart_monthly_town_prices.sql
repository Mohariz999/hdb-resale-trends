-- Mart: one row per month x town x flat type, with readable names so it needs no joins.
select
    d.month_start,
    d.year,
    d.year_month,
    t.town,
    ft.flat_type,

    count(*) as transactions,
    -- Median: a few very expensive flats pull an average up but barely move the median.
    -- The median of 2-decimal prices has at most 3 decimals, so it is rounded from whole thousandths.
    ({{ round_div('round(quantile_cont(f.price_per_sqm::double, 0.5) * 1000)::bigint', '10') }} * 0.01)::decimal(12, 2)
        as median_price_per_sqm,
    round(quantile_cont(f.resale_price::double, 0.5), 0)::decimal(12, 0) as median_resale_price,
    -- sum(sum_price_per_sqm) / sum(transactions) over many months is the true average for the period.
    sum(f.price_per_sqm) as sum_price_per_sqm,
    ({{ round_div('(sum(f.price_per_sqm) * 100)::bigint', 'count(*)') }} * 0.01)::decimal(12, 2) as avg_price_per_sqm

from {{ ref('fct_resale_transactions') }} as f
join {{ ref('dim_date') }} as d on f.date_key = d.date_key
join {{ ref('dim_town') }} as t on f.town_key = t.town_key
join {{ ref('dim_flat_type') }} as ft on f.flat_type_key = ft.flat_type_key
group by all
