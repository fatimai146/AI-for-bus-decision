# Methodology

## Data model

| Layer | Model | One row per |
|---|---|---|
| Staging | `stg_shifts`, `stg_facilities`, `stg_vbp`, `stg_medicare_payments` | source row |
| Intermediate | `int_worker_quarters` | home, worker, quarter |
| | `int_spells` | period of employment |
| | `int_id_changes` | home and month where employee IDs were replaced |
| | `int_reporting_runs` | unbroken stretch of usable quarters for a home |
| | `int_new_hires` | new employment, with whether and when it ended |
| | `int_quarter_staff` | staff member on the books at a quarter end |
| Marts | `cms_turnover_check` | home and CMS period |
| | `new_hire_survival`, `departures_by_tenure` | role and time since hire |
| | `facility_quarters` | home and quarter |

The first version kept one row per worker per day and ran out of memory. A 90-day absence almost
always crosses a quarter boundary, so the first and last shift in each quarter are enough to find
departures. That cut the working table from 892 million rows to 30 million. The one exception is a
worker whose only shifts in a 92-day quarter fall on its first and last days.

## Rebuilding the CMS turnover measure

Each figure uses six quarters: a baseline, the four measured, and one to confirm the last departures.

- **Counted:** nurses and aides, both employees and agency, with at least 120 hours in the 90 days
  after their first shift, where that shift falls in the first three quarters.
- **Left:** 90 or more consecutive days without a shift, starting in the four measured quarters.
- **Homes left out:** any quarter missing, fewer than five eligible staff, or every eligible worker
  leaving on the same day.

CMS's guide does not say what happens to people who left during the baseline quarter. Counting them
gave the right number of departures but too many eligible staff, and only 1–3% of homes matched.
Leaving them out raised that to 91–92%, so that is evidently what CMS does.

Between 2% and 4% of homes are still more than 5 points off. Nearly all are too high. CMS can link old
and new employee IDs, while the public file cannot.

## Bad data that looks like departures

- **Missing quarters.** CMS withholds a home's whole quarter when its report is missing or
  implausible. Each home is analysed only within unbroken runs of quarters.
- **Changed employee IDs.** If at least half of a home's staff disappear and at least half of the next
  month's staff are new, the quarter is treated as missing. Smaller changes get through.

## New-hire survival

A new hire's first shift must follow at least 90 days in which the home was reporting and the person
was not on its payroll. People who returned after an absence are excluded. A departure counts only if
90 later days are visible, and everyone else is treated as still employed at that cut-off
(Kaplan–Meier).

A regular start means 40 or more hours in the first 14 days. The group is fixed by day 14, so it does
not select people for having stayed. Its curve should be read from day 14 onward.

## Forecast

- **Who:** staff with at least 120 hours in the quarter and a shift in its last 14 days.
- **Target:** the share of them who have left by the end of the fourth following quarter. A year was
  chosen because CMS publishes about five months late, so a one-quarter forecast would be out of date
  before anyone could use it.
- **Inputs:** 16 measures from the shift records, such as staff tenure, recent confirmed departures,
  agency share, staffing change and size. Ownership and star ratings are left out because the
  available file shows today's values, not the values at the time.
- **Test:** six dates, 2023 Q4 to 2025 Q1. A one-year outcome takes five quarters to confirm, so each
  test trains only on groups at least five quarters older. All methods are scored on the same homes,
  about 11,800 per date.
- **Live forecast:** staff at June 30, 2026, to June 30, 2027. The average forecast loss is 39%.

Homes that stop reporting have no confirmed outcome and drop out of the test, as do quarters flagged
for ID changes. Both are partly known only afterwards, so real-world accuracy may be somewhat lower.

## Medicare payment effect

CMS scores each home on up to eight measures worth 0–10 points, averages them to a 0–100 score, and
converts that to a payment multiplier. Turnover earns points on two scales, level and improvement, and
the better one counts. Both formulas were rebuilt and match CMS's published points to three decimals.

The estimate changes one home's turnover, leaves the other measures and CMS's curve fixed, and applies
the new multiplier to the home's fiscal 2024 Medicare payments, the latest available by home. It covers
11,982 homes with a turnover score and payment data. If every home improved at once, CMS would reset
the curve and the gains would shrink.
