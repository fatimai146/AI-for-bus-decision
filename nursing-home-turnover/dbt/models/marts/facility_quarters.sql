-- One row per home and quarter: what was knowable at the quarter end, plus the outcome a year later.
with staff as (
    select provnum, quarter_start,
        count(*) as staff,
        avg(case when role = 'Aide' then 1.0 else 0 end) as aide_share,
        avg(case when role = 'RN' then 1.0 else 0 end) as rn_share,
        avg(case when tenure_days < 90 then 1.0 else 0 end) as share_under_90_days,
        avg(case when tenure_days < 180 then 1.0 else 0 end) as share_under_180_days,
        sum(contract_hours) / sum(hours) as contract_share,
        avg(hours) as hours_per_worker,
        avg(left_within_year) as left_within_year,
        avg(left_next_quarter) as left_next_quarter
    from {{ ref('int_quarter_staff') }}
    group by 1, 2
),
totals as (
    select provnum, quarter_start, max(state) as state, sum(hours) as nursing_hours,
        count(*) as people_on_payroll, sum(weekend_hours) / sum(hours) as weekend_share
    from {{ ref('int_worker_quarters') }}
    group by 1, 2
),
joined as (
    select s.*, t.state, t.nursing_hours, t.people_on_payroll, t.weekend_share, r.run_id
    from staff s
    join totals t on s.provnum = t.provnum and s.quarter_start = t.quarter_start
    join {{ ref('int_reporting_runs') }} r
        on s.provnum = r.provnum and s.quarter_start between r.run_start and r.run_end
)
select * from (
select *,
    staff / cast(lag(staff, 1) over (partition by provnum, run_id order by quarter_start) as double precision) - 1 as staff_change_1q,
    staff / cast(lag(staff, 4) over (partition by provnum, run_id order by quarter_start) as double precision) - 1 as staff_change_4q,
    nursing_hours / lag(nursing_hours, 4) over (partition by provnum, run_id order by quarter_start) - 1 as hours_change_4q,
    contract_share - lag(contract_share, 4) over (partition by provnum, run_id order by quarter_start) as contract_share_change_4q,
    -- quarterly departures are confirmed two quarters later, annual ones five quarters later
    lag(left_next_quarter, 2) over (partition by provnum, run_id order by quarter_start) as recent_quarterly_departures,
    lag(left_next_quarter, 3) over (partition by provnum, run_id order by quarter_start) as prior_quarterly_departures,
    lag(left_within_year, 5) over (partition by provnum, run_id order by quarter_start) as last_known_annual_departures
from joined
) with_history
where staff >= 10
