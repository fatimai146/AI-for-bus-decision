select provnum, quarter_start, count(*) as n
from {{ ref('facility_quarters') }}
group by 1, 2
having count(*) > 1
