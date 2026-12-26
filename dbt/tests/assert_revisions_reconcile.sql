-- The previous row count, plus sales added, minus sales removed, must give today's row count.
with found as (
    select change_type from {{ ref('fct_sale_revisions') }}
    {% if env_var('HAS_REVISION_HISTORY', '') == '1' %}
    except all
    select change_type from {{ source('raw', 'revision_history') }}
    {% endif %}
),
counts as (
    select
        (select count(*) from {{ ref('stg_previous_transactions') }}) as previous_rows,
        (select count(*) from {{ ref('stg_resale_transactions') }}) as current_rows,
        (select count(*) from found where change_type = 'added') as added,
        (select count(*) from found where change_type = 'removed') as removed
)
select * from counts
where previous_rows + added - removed <> current_rows
