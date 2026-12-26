-- Who leaves, by how long they had been there: employees who started with 40+ hours in 14 days.
-- Only departures at least 455 days into a home's data count, so staff already there when it began
-- (first shift within 90 days of the start) are known to have over a year's tenure.
with left_staff as (
    select s.provnum, year(s.last_shift) as year_left, s.first_role as role,
        {{ days_between('s.spell_start', 's.last_shift') }} + 1 as tenure_days
    from {{ ref('int_spells') }} s
    join {{ ref('int_reporting_runs') }} r
        on s.provnum = r.provnum
       and s.spell_start >= r.run_start
       and s.last_shift >= {{ add_days(455, 'r.run_start') }}
       and s.last_shift <= {{ add_days(-90, 'r.run_end') }}
    where s.contract_share_first_90_days < 0.5 and s.hours_first_14_days >= 40
)
select year_left, role,
    case when tenure_days <= 30 then '1. Up to 30 days'
         when tenure_days <= 90 then '2. 31-90 days'
         when tenure_days <= 180 then '3. 91-180 days'
         when tenure_days <= 365 then '4. 181-365 days'
         else '5. Over a year' end as tenure,
    count(*) as departures
from left_staff
group by 1, 2, 3
