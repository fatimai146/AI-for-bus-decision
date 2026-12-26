select h.provnum, h.employee_id
from {{ ref('int_new_hires') }} h
join {{ ref('stg_shifts') }} d
    on h.provnum = d.provnum and h.employee_id = d.employee_id
   and d.work_date < h.spell_start
   and {{ days_between('d.work_date', 'h.spell_start') }} <= 90
limit 10
