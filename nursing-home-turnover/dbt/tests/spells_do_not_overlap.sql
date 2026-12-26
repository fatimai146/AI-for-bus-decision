select provnum, employee_id, spell_start, previous_last_shift
from (
    select provnum, employee_id, spell_start,
        lag(last_shift) over (partition by provnum, employee_id order by spell_start) as previous_last_shift
    from {{ ref('int_spells') }}
) s
where {{ days_between('previous_last_shift', 'spell_start') }} <= 90
