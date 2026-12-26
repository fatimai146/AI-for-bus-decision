-- The rebuilt measure must stay within 1 point of CMS's published figure for the typical home.
select period, median(abs(turnover - published_turnover)) as typical_gap
from {{ ref('cms_turnover_check') }}
where published_turnover is not null
group by 1
having median(abs(turnover - published_turnover)) > 0.01
