"""Check that the marts built on Snowflake match the committed results, which were built on DuckDB.

Saves the comparison to outputs/snowflake_check.csv, because a trial account locks after 30 days.
`python snowflake/compare.py duckdb` runs the same check on the local database.
"""
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLEAU = ROOT / "outputs" / "tableau"
TOLERANCE = 0.001  # shares; counts may differ by 0.1%. Ties between two jobs on one day can break either way


def connect(engine):
    if engine == "duckdb":
        import duckdb
        os.chdir(ROOT / "dbt")  # staging views read the Parquet files by relative path
        con = duckdb.connect(str(ROOT / "data" / "warehouse.duckdb"), read_only=True)
        return (lambda sql: con.execute(sql).df()), "main"
    import snowflake.connector
    con = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"], role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        warehouse="TURNOVER_WH", database="NURSING_HOMES")

    def query(sql):
        cur = con.cursor().execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[c[0].lower() for c in cur.description])
    return query, "ANALYTICS"


def main():
    engine = sys.argv[1] if len(sys.argv) > 1 else "snowflake"
    query, schema = connect(engine)
    rows = []

    def check(name, expected, actual, allowed):
        rows.append({"check": name, "duckdb": expected, engine if engine != "duckdb" else "rerun": actual,
                     "ok": abs(expected - actual) <= allowed})

    old = pd.read_csv(TABLEAU / "new_hire_survival.csv")
    new = query(f"select * from {schema}_marts.new_hire_survival where day in (30, 90, 365)")
    both = old[old["day"].isin([30, 90, 365])].merge(new, on=["start_type", "role", "worker_type", "day"])
    assert len(both) == 48, f"expected 48 survival points, got {len(both)}"
    for r in both.itertuples():
        check(f"still working: {r.start_type}, {r.worker_type}, {r.role}, day {r.day}",
              float(r.share_still_working_x), float(r.share_still_working_y), TOLERANCE)

    old = pd.read_csv(TABLEAU / "departures_by_tenure.csv")["departures"].sum()
    new = query(f"select sum(departures) as n from {schema}_marts.departures_by_tenure where year_left in (2024, 2025)")
    check("departures 2024-2025", int(old), int(new["n"][0]), old * TOLERANCE)

    old = pd.read_csv(TABLEAU / "state_quarters.csv")
    new = query(f"""select count(*) as homes, sum(staff) as staff from {schema}_marts.facility_quarters
                    where quarter_start >= cast('2022-07-01' as date)""")
    for c in ["homes", "staff"]:
        check(f"home-quarters: {c}", int(old[c].sum()), int(new[c][0]), old[c].sum() * TOLERANCE)

    match = query(f"""select period, count(*) as homes,
                             avg(case when abs(turnover - published_turnover) < 0.0006 then 1.0 else 0 end) as exact
                      from {schema}_marts.cms_turnover_check where published_turnover is not null group by period""")
    published = {"vbp_fy2023_baseline": 0.921036, "vbp_fy2025": 0.911847, "care_compare_nov_2026": 0.905045}
    for r in match.itertuples():
        check(f"homes matching CMS exactly: {r.period}", published[r.period], float(r.exact), TOLERANCE)

    d = pd.DataFrame(rows)
    if engine == "snowflake":
        d.to_csv(ROOT / "outputs" / "snowflake_check.csv", index=False)
        used = query("""select sum(credits_used) as credits from table(
                        information_schema.warehouse_metering_history(dateadd('day', -2, current_date())))""")
        print("credits posted so far (usage appears late, and adaptive warehouses are left out):", used["credits"][0])
    print(d[~d["ok"]].to_string() if not d["ok"].all() else f"all {len(d)} checks match")
    sys.exit(0 if d["ok"].all() else 1)


if __name__ == "__main__":
    main()
