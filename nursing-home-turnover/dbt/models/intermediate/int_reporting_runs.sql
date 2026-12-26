-- Unbroken stretches of usable quarters for each home. CMS drops a home's whole quarter when its
-- report is missing or implausible; without this, a missing quarter looks like everyone leaving.
with usable as (
    select distinct w.provnum, w.quarter_start
    from (select distinct provnum, quarter_start from {{ ref('int_worker_quarters') }}) w
    left join {{ ref('int_id_changes') }} i
        on w.provnum = i.provnum and w.quarter_start = i.quarter_start
    where i.provnum is null
),
numbered as (
    select *, {{ quarter_index('quarter_start') }}
        - row_number() over (partition by provnum order by quarter_start) as run_id
    from usable
)
select provnum, run_id,
    min(quarter_start) as run_start,
    {{ quarter_end('max(quarter_start)') }} as run_end,
    count(*) as quarters
from numbered
group by 1, 2
