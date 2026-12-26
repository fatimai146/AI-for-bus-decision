-- Staff on the books at each quarter end: at least 120 hours in the quarter and a shift in its last
-- 14 days. `left_within_year` uses later data and is null until a full year plus 90 days is visible.
select q.provnum, q.employee_id, q.quarter_start, q.role, q.hours, q.contract_hours,
    {{ days_between('s.spell_start', quarter_end('q.quarter_start')) }} as tenure_days,
    case when r.run_end >= {{ quarter_end(add_quarters(5, 'q.quarter_start')) }}
         then case when s.last_shift <= {{ quarter_end(add_quarters(4, 'q.quarter_start')) }} then 1 else 0 end
    end as left_within_year,
    case when r.run_end >= {{ quarter_end(add_quarters(2, 'q.quarter_start')) }}
         then case when s.last_shift <= {{ quarter_end(add_quarters(1, 'q.quarter_start')) }} then 1 else 0 end
    end as left_next_quarter
from {{ ref('int_worker_quarters') }} q
join {{ ref('int_spells') }} s
    on q.provnum = s.provnum and q.employee_id = s.employee_id
   and q.last_shift between s.spell_start and s.last_shift
join {{ ref('int_reporting_runs') }} r
    on q.provnum = r.provnum and q.quarter_start between r.run_start and r.run_end
where q.hours >= 120
  and {{ days_between('q.last_shift', quarter_end('q.quarter_start')) }} < 14
