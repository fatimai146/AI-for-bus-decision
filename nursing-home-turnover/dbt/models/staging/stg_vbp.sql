select
    "CMS Certification Number (CCN)" as provnum,
    {{ to_number('"Performance Period: FY 2025 Nursing Staff Turnover Measure Result"') }} as vbp_turnover,
    {{ to_number('"Baseline Period: FY 2023 Nursing Staff Turnover Measure Result"') }} as vbp_baseline_turnover,
    {{ to_number('"Nursing Staff Turnover Measure Score"') }} as turnover_score,
    {{ to_number('"Nursing Staff Turnover Improvement Score"') }} as turnover_improvement_score,
    {{ to_number('"SNFRM Measure Score"') }} as snfrm_score,
    {{ to_number('"SNF HAI Measure Score"') }} as hai_score,
    {{ to_number('"DTC PAC SNF Measure Score"') }} as dtc_score,
    {{ to_number('"Long Stay Hospitalization Measure Score"') }} as lsh_score,
    {{ to_number('"Total Nurse Staffing Measure Score"') }} as staffing_score,
    {{ to_number('"Discharge Function Score Measure Score"') }} as dc_function_score,
    {{ to_number('"Falls with Major Injury (Long-Stay) Measure Score"') }} as falls_score,
    {{ to_number('"Performance Score"') }} as performance_score,
    {{ to_number('"Incentive Payment Multiplier"') }} as payment_multiplier
from {{ source('raw', 'snf_vbp') }}
