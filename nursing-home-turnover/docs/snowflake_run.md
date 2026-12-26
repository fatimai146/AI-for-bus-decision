# Snowflake run

The whole project was loaded, built and tested on a Snowflake trial account on **December 26, 2026,
about 2 a.m. US Central time**. The results match the DuckDB ones.

| | |
|---|---|
| Snowflake version | 10.44.109 |
| Region | AWS US East 2 |
| Warehouse for the results below | X-Small, standard type, sleeps after 60 seconds idle |
| dbt models | 14 built, 0 failed |
| dbt data tests | 15 passed, 0 failed |
| Comparison with DuckDB | 54 of 54 checks match |

## Rows loaded

| Table | Rows |
|---|---|
| `SHIFTS` (18 quarterly files, no load errors) | 909,490,283 |
| `PROVIDER_INFO` | 14,681 |
| `SNF_MEDICARE_PAYMENTS` | 13,837 |
| `SNF_VBP` | 13,163 |

## Run time by model

The full `dbt build`, models and tests together, took 2 minutes 10 seconds. Up to four models ran at
once, so the times below add up to more than that.

| Model | Seconds | Rows |
|---|---|---|
| `stg_shifts` | 0.4 | view |
| `stg_facilities` | 0.4 | view |
| `stg_vbp` | 0.5 | view |
| `stg_medicare_payments` | 0.4 | view |
| `int_worker_quarters` | 42.8 | 30,017,612 |
| `int_spells` | 55.0 | 11,908,717 |
| `int_id_changes` | 3.3 | 6,353 |
| `int_reporting_runs` | 1.5 | 20,351 |
| `int_new_hires` | 6.8 | 8,812,904 |
| `int_quarter_staff` | 11.6 | 15,104,489 |
| `cms_turnover_check` | 62.4 | 40,598 |
| `departures_by_tenure` | 2.4 | 60 |
| `facility_quarters` | 3.6 | 254,554 |
| `new_hire_survival` | 1.6 | 11,675 |

## Comparison with DuckDB

Every check is in `outputs/snowflake_check.csv`.

- **Counts are identical:** 1,025,302 departures in 2024–2025, 225,886 home-quarters and 13,560,886
  staff records across them.
- **The share of homes matching CMS exactly is the same** in all three periods, to six decimals.
- **All 48 survival figures agree** to within 0.00005. The saved DuckDB figures are rounded to four
  decimals, which accounts for a gap of that size.

## Warehouse type and credits

The data was loaded, and the models first built, on a warehouse that was not the X-Small one intended.
`setup.sql` asked for X-Small but did not name a warehouse type, and this account defaults to the
adaptive type, which ignores that size. It could run queries at up to size Small. That first build
also passed all 29 steps and all 54 checks. The warehouse was then changed to a standard X-Small,
`setup.sql` was corrected, and the build and comparison were run again. The data was not reloaded.

- **X-Small use:** 0.11 credits when last checked, including a few short checks afterwards. The very
  last check may not have been posted yet.
- **Adaptive use (the load and first build): not known.** Snowflake leaves it out of the credit report
  that `compare.py` reads, and the login used here cannot open the one that includes it. An account
  administrator can see it with:

```sql
select warehouse_name, sum(credits_used) as credits
from snowflake.account_usage.warehouse_metering_history
group by 1;
```
