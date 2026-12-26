{#
  Turns a text-only raw snapshot into clean, typed rows. All casting and tidying happens here.
  Used for today's snapshot and for the previous one, so the two can be compared.
#}
{% macro clean_transactions(relation) -%}
with source as (

    select * from {{ relation }}

),

cleaned as (

    select
        -- "2026-09" is a month, stored as its first day
        strptime(month, '%Y-%m')::date as transaction_month,

        {{ title_case('town') }} as town,
        upper(trim(flat_type)) as flat_type,
        upper(trim(flat_model)) as flat_model,
        {{ title_case('street_name') }} as street_name,
        upper(trim(block)) as block,

        trim(storey_range) as storey_range,
        -- "01 TO 03" -> 1 and 3
        split_part(trim(storey_range), ' TO ', 1)::int as storey_min,
        split_part(trim(storey_range), ' TO ', 2)::int as storey_max,

        floor_area_sqm::decimal(8, 2) as floor_area_sqm,
        lease_commence_date::int as lease_commence_year,

        -- "61 years 04 months" -> 736. Exact years ("61 years") have no months part.
        coalesce(nullif(regexp_extract(remaining_lease, '(\d+)\s*year', 1), '')::int, 0) * 12
        + coalesce(nullif(regexp_extract(remaining_lease, '(\d+)\s*month', 1), '')::int, 0)
            as remaining_lease_months,

        resale_price::decimal(12, 2) as resale_price,
        snapshot_date::date as snapshot_date

    from source

)

select
    *,
    -- Price per square metre makes flats of different sizes comparable.
    -- Worked out in whole cents so the rounding is exact.
    ({{ round_div('(resale_price * 100)::bigint * 100', '(floor_area_sqm * 100)::bigint') }} * 0.01)::decimal(12, 2)
        as price_per_sqm
from cleaned
{%- endmacro %}
