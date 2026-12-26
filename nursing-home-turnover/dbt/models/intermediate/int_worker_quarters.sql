-- One row per home, worker and quarter. First and last shift are all that finding a 90-day break
-- needs, because a break that long cannot fit inside a quarter (bar July 1 to September 30 exactly).
select
    provnum, employee_id,
    cast(date_trunc('quarter', work_date) as date) as quarter_start,
    max(state) as state,
    min(work_date) as first_shift,
    max(work_date) as last_shift,
    max_by(role, work_date) as role,
    sum(hours) as hours,
    sum(case when is_contract then hours else 0 end) as contract_hours,
    sum(case when dayofweek(work_date) in (0, 6) then hours else 0 end) as weekend_hours
from {{ ref('stg_shifts') }}
group by 1, 2, 3
