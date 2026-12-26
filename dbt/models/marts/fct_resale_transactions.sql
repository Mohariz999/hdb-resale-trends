-- Fact: one row per resale transaction. Shared attributes (town, flat type, model, month) are keys
-- to the dimensions. Block, street and storey describe only this sale, so they stay here.
select
    year(s.transaction_month) * 100 + month(s.transaction_month) as date_key,
    {{ surrogate_key('s.town') }} as town_key,
    {{ surrogate_key('s.flat_type') }} as flat_type_key,
    {{ surrogate_key('s.flat_model') }} as flat_model_key,

    s.block,
    s.street_name,
    s.storey_range,
    s.storey_min,
    s.storey_max,
    s.lease_commence_year,

    -- measures
    s.resale_price,
    s.floor_area_sqm,
    s.price_per_sqm,
    s.remaining_lease_months,

    s.snapshot_date
from {{ ref('stg_resale_transactions') }} as s
