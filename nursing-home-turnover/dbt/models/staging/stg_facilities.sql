select
    "CMS Certification Number (CCN)" as provnum,
    "Provider Name" as facility_name,
    "City/Town" as city,
    "State" as state,
    "County/Parish" as county,
    "Urban" as urban,
    "Ownership Type" as ownership_detail,
    split_part("Ownership Type", ' - ', 1) as ownership,
    "Chain Name" as chain_name,
    "Provider Resides in Hospital" as in_hospital,
    {{ to_number('"Number of Certified Beds"') }} as beds,
    {{ to_number('"Average Number of Residents per Day"') }} as residents,
    {{ to_number('"Total nursing staff turnover"') }} / 100 as cms_total_turnover,
    {{ to_number('"Registered Nurse turnover"') }} / 100 as cms_rn_turnover
from {{ source('raw', 'provider_info') }}
