select "PRVDR_ID" as provnum, {{ to_number('"TOT_MDCR_PYMT_AMT"') }} as medicare_payments_fy2024
from {{ source('raw', 'snf_medicare_payments') }}
where "SMRY_CTGRY" = 'PROVIDER'
