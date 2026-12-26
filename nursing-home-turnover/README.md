# Nursing home turnover: when staff leave, and which homes are next

Nursing homes lose close to half of their nursing staff every year. The published figures say how
many leave, but not when they leave, or which homes will lose the most staff next. This project
answers both from 892 million shift records: every shift reported by nurses and aides at about
15,000 US nursing homes, January 2022 to June 2026.

**Tools used:** dbt with Snowflake and DuckDB (SQL) for the data model, Python (pandas, scikit-learn,
matplotlib) for the forecast and payment model. The same dbt project runs on both databases. On
Snowflake it loaded 909 million raw rows, passed all 15 data tests and
[matched the DuckDB results](docs/snowflake_run.md) on all 54 checks. The Python steps read from DuckDB.

## Key findings

**1. The turnover problem is mostly a new-hire problem.**
Of 2.0 million employees who started regular work (40 or more hours in their first two weeks), **38%
were gone within 90 days and 72% within a year**. Aides leave fastest: 40% are gone within 90 days,
against 34% of registered nurses. In 2025, **39% of the employees who left had been there 90 days or
less**.

![Share of new hires still working by day](figures/1_new_hire_survival.png)

The gap between homes is wide. In the best quarter of homes, 28% or fewer of new employees left
within 90 days in 2025. In the worst quarter, it was 44% or more.

**2. The best warning sign is how new a home's staff is.**
A model forecasts what share of a home's current staff will be gone in a year. Tested on six past
quarters, using only what was known at each date:

| Method | Average miss (points) | Share of the worst 10% of homes it caught |
|---|---|---|
| Same rate for every home | 12.2 | – |
| Home's last known yearly rate | 10.9 | 35% |
| Latest quarter's departures, scaled up | 10.3 | 35% |
| Ridge regression | 8.6 | 45% |
| **Boosted trees** | **8.3** | **45%** |

The 10% of homes it flagged went on to lose 61% of their staff, against 42% for all homes. The share
of staff hired in the last six months matters about four times as much as any other input. The simple
regression does almost as well as the boosted trees, so most of the value is in the inputs, not the
algorithm.

![Forecast against actual losses](figures/3_forecast_check.png)

It still misses more than half of the worst homes, and its typical miss is about 8 points. It is
useful for deciding where to look first, not for ranking one home against another.

**3. Medicare gives homes almost no financial reason to fix it.**
Medicare adjusts payments to nursing homes using eight quality measures, and turnover is one of them.
Cutting turnover by 10 points would earn the typical home about **$1,600 a year**, or roughly **$200
for each departure avoided**. For homes with turnover above 70%, the typical gain is $0, because even
after a 10-point improvement they score no points. The case for keeping staff has to rest on hiring
costs, agency cover and care quality, which this project does not price.

![Medicare value of lower turnover](figures/4_medicare_value.png)

**What this suggests for a home:** put retention effort into the first 90 days, and track the share of
staff with under six months' service as an early warning.

## Can the numbers be trusted?

The shift records hold no leaving dates. Following the method of the Centers for Medicare & Medicaid
Services (CMS), a worker has left when they go 90 days in a row without a shift. To check the data
model, CMS's own turnover measure was rebuilt from the raw shifts and compared with what CMS publishes:

| Published figure | Homes compared | Exact match | Within 1 point |
|---|---|---|---|
| Payment program, fiscal 2023 | 11,043 | 92% | 94% |
| Payment program, fiscal 2025 | 12,206 | 91% | 94% |
| Care Compare website, November 2026 | 13,480 | 91% | 93% |

Where they differ, the rebuilt figure is nearly always higher. A likely reason is homes that changed
their employee ID numbers, which makes one person look like a departure and a new hire. The findings
barely move when limited to homes that match CMS: 38% of new employees are still gone within 90 days,
and the forecast's average miss is 7.9 points.

## Limits

- **Leaving is inferred.** Quitting, dismissal, long leave and a transfer to a sister home all look
  the same.
- **Agency workers are excluded from finding 1.** Their assignments are meant to be short.
- **One-off and occasional workers are excluded from finding 1.** Counting everyone who ever worked a
  shift as an employee, 52% are gone within 90 days, but many of those never started a regular job.
- **The forecast covers homes that keep reporting.** Homes that closed or stopped reporting are not
  in its test.
- **These are patterns, not causes.** A new workforce signals higher losses. That does not prove that
  a given retention program would work.
- **Homes only.** The model never scores individual workers, and no individual records are published.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_all.sh
```

The first run downloads about 60 GB, three files at a time, and keeps 1.7 GB. After that a full rebuild
takes about three minutes on 4 cores and 16 GB of memory.

To run the same models on Snowflake, set `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER` and
`SNOWFLAKE_PASSWORD`. This loads the data, builds and tests every model there, and compares the
results with the DuckDB ones:

```bash
pip install -r requirements-snowflake.txt
./snowflake/run.sh
```

## What is here

| Path | Contents |
|---|---|
| `dbt/` | Data model: 14 models and 15 data tests, including the match with CMS |
| `src/` | Download, forecast, Medicare payment model, figures, dashboard tables |
| `snowflake/` | Snowflake setup, load script and comparison with the DuckDB results |
| `outputs/tableau/` | Dashboard tables, including the forecast for each home to June 2027 |
| `docs/snowflake_run.md` | Record of the Snowflake run: rows, run times, tests and comparison |
| `docs/methodology.md` | Definitions, forecast design and data problems found |

**Data:** CMS Payroll-Based Journal Employee Detail, Care Compare Provider Information (December 2026
release), Skilled Nursing Facility Value-Based Purchasing results for fiscal 2027, and Medicare
Post-Acute Care Utilization for 2024. All are public.
