-- Months where most of a home's staff vanish and a mostly new set of IDs appears. That is a payroll
-- system changing employee IDs, not a mass departure, so the quarter is treated as unusable.
with months as (
    select distinct cast(date_trunc('month', last_shift) as date) as month_start from {{ ref('int_spells') }}
),
rates as (
    select s.provnum, m.month_start, count(*) as workers,
        avg(case when s.spell_start >= m.month_start then 1.0 else 0 end) as start_share,
        avg(case when s.last_shift < {{ add_months(1, 'm.month_start') }} then 1.0 else 0 end) as end_share
    from {{ ref('int_spells') }} s
    join months m on s.spell_start < {{ add_months(1, 'm.month_start') }} and s.last_shift >= m.month_start
    where s.hours_first_90_days >= 120
    group by 1, 2
),
with_previous as (
    select *, lag(end_share) over (partition by provnum order by month_start) as previous_end_share
    from rates
)
select *, cast(date_trunc('quarter', month_start) as date) as quarter_start
from with_previous
where workers >= 5
  and month_start > cast('{{ var("data_start") }}' as date)
  and start_share >= 0.5
  and greatest(end_share, coalesce(previous_end_share, 0)) >= 0.5
