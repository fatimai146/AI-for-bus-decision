{# Employment spells from worker-quarters: 90 or more consecutive days without a shift starts a new one.
   Hours in the first 90 days come from the shifts themselves. #}
{% macro employment_spells(first_quarter=none, quarters=none) %}
with worker_quarters as (
    select provnum, employee_id, quarter_start, first_shift, last_shift, role
    from {{ ref('int_worker_quarters') }}
    {% if first_quarter %}
    where quarter_start >= {{ first_quarter }} and quarter_start < {{ add_quarters(quarters, first_quarter) }}
    {% endif %}
),
gaps as (
    select *, lag(last_shift) over (partition by provnum, employee_id order by quarter_start) as previous_shift
    from worker_quarters
),
numbered as (
    select *, sum(case when {{ days_between('previous_shift', 'first_shift') }} > 90 then 1 else 0 end)
        over (partition by provnum, employee_id order by quarter_start rows unbounded preceding) as spell_no
    from gaps
),
spells as (
    select provnum, employee_id, spell_no,
        min(first_shift) as spell_start, max(last_shift) as last_shift,
        min_by(role, quarter_start) as first_role
    from numbered
    group by 1, 2, 3
),
first_90_days as (
    select s.provnum, s.employee_id, s.spell_no,
        sum(d.hours) as hours,
        sum(case when d.work_date <= {{ add_days(13, 's.spell_start') }} then d.hours else 0 end) as hours_first_14_days,
        sum(case when d.is_contract then d.hours else 0 end) as contract_hours
    from {{ ref('stg_shifts') }} d
    join spells s on d.provnum = s.provnum and d.employee_id = s.employee_id
        and d.work_date between s.spell_start and {{ add_days(89, 's.spell_start') }}
    {% if first_quarter %}
    where d.work_date >= {{ first_quarter }} and d.work_date < {{ add_quarters(quarters, first_quarter) }}
    {% endif %}
    group by 1, 2, 3
)
select s.*, f.hours as hours_first_90_days, f.hours_first_14_days, f.contract_hours / f.hours as contract_share_first_90_days
from spells s
join first_90_days f on s.provnum = f.provnum and s.employee_id = f.employee_id and s.spell_no = f.spell_no
{% endmacro %}
