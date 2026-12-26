-- Dimension: one row per flat type ("1 ROOM" ... "EXECUTIVE", "MULTI-GENERATION").
select distinct
    {{ surrogate_key('flat_type') }} as flat_type_key,
    flat_type,
    -- "4 ROOM" -> 4. EXECUTIVE and MULTI-GENERATION are not counted in rooms, so they stay null.
    case
        when flat_type like '% ROOM' then split_part(flat_type, ' ', 1)::int
    end as room_count
from {{ ref('stg_resale_transactions') }}
