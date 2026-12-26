-- Kaplan-Meier survival: the share of new hires still working N days after their first shift.
-- 'Regular' starts worked 40+ hours in their first 14 days; read that group from day 14 onward.
with hires as (
    select first_role as role, case when is_contract then 'Agency' else 'Employee' end as worker_type,
           is_regular_start, days_observed, has_left
    from {{ ref('int_new_hires') }}
    where not is_rehire
),
with_all_roles as (
    select * from hires
    union all
    select 'All', worker_type, is_regular_start, days_observed, has_left from hires
),
groups as (
    select 'All starts' as start_type, role, worker_type, days_observed, has_left from with_all_roles
    union all
    select 'Regular' as start_type, role, worker_type, days_observed, has_left from with_all_roles
    where is_regular_start
),
by_day as (
    select start_type, role, worker_type, days_observed as day,
           count(*) as leaving_risk_set, sum(case when has_left then 1 else 0 end) as departures
    from groups group by 1, 2, 3, 4
),
at_risk as (
    select start_type, role, worker_type, day, departures,
        sum(leaving_risk_set) over (partition by start_type, role, worker_type order by day desc
                                    rows unbounded preceding) as at_risk
    from by_day
)
select start_type, role, worker_type, day, at_risk, departures,
    case when min(case when departures < at_risk then 1 else 0 end)
              over (partition by start_type, role, worker_type order by day rows unbounded preceding) = 0 then 0
         else exp(sum(case when departures < at_risk then ln(1 - departures / cast(at_risk as double precision)) else 0 end)
              over (partition by start_type, role, worker_type order by day rows unbounded preceding)) end as share_still_working
from at_risk
where day <= 730
