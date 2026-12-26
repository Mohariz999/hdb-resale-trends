-- Fact: sales that were added, removed or changed between two snapshots, plus all earlier findings.
--
-- Typed values are compared, not text, so "163" becoming "163.00" is not a revision. Identical rows
-- are counted, because two identical rows can be two real sales.
{% set flat = [
    'transaction_month', 'town', 'flat_type', 'flat_model', 'block', 'street_name',
    'storey_range', 'floor_area_sqm', 'lease_commence_year',
] %}
{% set columns = flat + ['remaining_lease_months', 'resale_price', 'price_per_sqm'] %}

with counted as (
    select {{ columns | join(', ') }}, 1 as copies
    from {{ ref('stg_resale_transactions') }}
    union all
    select {{ columns | join(', ') }}, -1 as copies
    from {{ ref('stg_previous_transactions') }}
),

differences as (
    select {{ columns | join(', ') }}, sum(copies)::int as copies
    from counted
    group by all
    having sum(copies) <> 0
),

sales as (
    -- one row per sale, even when several identical ones appeared together
    select * exclude (copies), copies > 0 as is_added, unnest(range(abs(copies)))
    from differences
),

matched as (
    select
        *,
        count(*) filter (is_added) over flat = 1
        and count(*) filter (not is_added) over flat = 1 as is_changed,
        max(resale_price) filter (not is_added) over flat as old_price,
        max(remaining_lease_months) filter (not is_added) over flat as old_lease
    from sales
    window flat as (partition by {{ flat | join(', ') }})
),

snapshots as (
    select
        (select max(snapshot_date) from {{ ref('stg_resale_transactions') }}) as revision_date,
        (select max(snapshot_date) from {{ ref('stg_previous_transactions') }}) as compared_with
),

found as (
    select
        s.revision_date,
        s.compared_with,
        case when m.is_changed then 'changed' when m.is_added then 'added' else 'removed' end as change_type,
        case
            when m.is_added and not m.is_changed
                then date_diff('month', m.transaction_month, s.revision_date)::int
        end as months_late,
        {{ columns | join(', ') }},
        case when m.is_changed then m.old_price end as previous_resale_price,
        case when m.is_changed then m.old_lease end as previous_remaining_lease_months
    from matched as m
    cross join snapshots as s
    where m.is_added or not m.is_changed  -- a changed sale is reported once, with its new values
)

select * from found
{% if env_var('HAS_REVISION_HISTORY', '') == '1' %}
union all by name
select * from {{ source('raw', 'revision_history') }}
{% endif %}
