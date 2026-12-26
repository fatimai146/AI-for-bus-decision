select
    provnum, state, work_date, employee_id, job_code,
    {{ nursing_role('job_code') }} as role,
    emp_type = 2 as is_contract,
    hours
from {{ source('raw', 'shifts') }}
where hours > 0 and job_code between 5 and 12
