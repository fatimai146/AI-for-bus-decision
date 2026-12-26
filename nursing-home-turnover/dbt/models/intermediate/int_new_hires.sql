-- New hires: workers whose first shift follows at least 90 days in which the home was reporting and
-- they were not on its payroll. Someone is counted as leaving only if 90 later days are visible;
-- everyone else is censored 90 days before the home's data stops.
with hires as (
    select s.*, r.run_end,
        {{ add_days(-90, 'r.run_end') }} as follow_up_end
    from {{ ref('int_spells') }} s
    join {{ ref('int_reporting_runs') }} r
        on s.provnum = r.provnum and s.spell_start between {{ add_days(90, 'r.run_start') }} and r.run_end
)
select
    provnum, employee_id, spell_no, spell_start, last_shift, first_role, spell_no > 0 as is_rehire,
    contract_share_first_90_days >= 0.5 as is_contract,
    hours_first_90_days,
    -- set by the first two weeks only, so it cannot be a result of staying longer
    hours_first_14_days >= 40 as is_regular_start,
    last_shift <= follow_up_end as has_left,
    {{ days_between('spell_start', 'least(last_shift, follow_up_end)') }} + 1 as days_observed
from hires
where spell_start <= follow_up_end
