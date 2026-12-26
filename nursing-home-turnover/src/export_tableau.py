"""Write the tables the Tableau Public dashboard reads. Tableau Public cannot connect to Snowflake.

Every row is a home, state or role. No table contains an individual worker.
"""
import duckdb
import pandas as pd

from common import DB, OUT, ROOT, ensure_dirs

MIN_HIRES = 20


def main():
    ensure_dirs()
    folder = OUT / "tableau"
    folder.mkdir(exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)

    live = pd.read_parquet(ROOT / "data" / "live_forecast.parquet")
    homes = con.execute("select * from main_staging.stg_facilities").df().drop(columns=["ownership_detail"])
    hires = con.execute(f"""
        select provnum, count(*) as new_employees_2025,
               avg(case when has_left and days_observed <= 90 then 1.0 else 0 end) as new_employees_gone_90_days
        from main_intermediate.int_new_hires
        where is_regular_start and not is_contract and not is_rehire
          and spell_start between date '2025-01-01' and date '2025-12-31'
        group by 1 having count(*) >= {MIN_HIRES}""").df()
    money = pd.read_csv(OUT / "medicare_effect_by_home.csv", dtype={"provnum": str})[
        ["provnum", "medicare_payments", "multiplier", "value_10_points_lower"]]
    live = live[["provnum", "staff", "share_under_180_days", "contract_share", "forecast_boosted"]].rename(
        columns={"staff": "staff_june_2026", "forecast_boosted": "forecast_loss_by_june_2027"})
    h = homes.merge(live, on="provnum").merge(hires, on="provnum", how="left").merge(money, on="provnum", how="left")
    # a risk band, not a rank: the forecast is off by about 8 points for a typical home
    h["risk_band"] = pd.cut(h["forecast_loss_by_june_2027"].rank(pct=True), [0, .5, .75, .9, 1],
                            labels=["Lower half", "Above average", "High", "Highest 10%"])
    h = h.sort_values("provnum")
    h.to_csv(folder / "homes.csv", index=False, float_format="%.4f")

    con.execute("""select state, quarter_start, count(*) as homes, sum(staff) as staff,
                          sum(left_within_year * staff) / sum(case when left_within_year is not null then staff end)
                              as left_within_year,
                          sum(contract_share * nursing_hours) / sum(nursing_hours) as contract_share,
                          sum(share_under_90_days * staff) / sum(staff) as share_under_90_days
                   from main_marts.facility_quarters where quarter_start >= date '2022-07-01'
                   group by 1, 2 order by 1, 2""").df().to_csv(
        folder / "state_quarters.csv", index=False, float_format="%.4f")
    con.execute("""select start_type, role, worker_type, day, at_risk, share_still_working
                   from main_marts.new_hire_survival where day <= 365 order by 1, 2, 3, 4""").df().to_csv(
        folder / "new_hire_survival.csv", index=False, float_format="%.4f")
    con.execute("select * from main_marts.departures_by_tenure where year_left in (2024, 2025) order by 1, 2, 3").df(
        ).to_csv(folder / "departures_by_tenure.csv", index=False)
    print("homes exported:", len(h))
    print(h.groupby("risk_band", observed=True)["forecast_loss_by_june_2027"].agg(["size", "min", "mean", "max"]).round(3))
    print(h.groupby("ownership")["forecast_loss_by_june_2027"].mean().round(3).to_dict())


if __name__ == "__main__":
    main()
