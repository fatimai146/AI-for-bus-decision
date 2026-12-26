"""What nursing staff turnover costs a home in Medicare payments, FY 2027.

Turnover is one of eight measures in Medicare's value-based purchasing program for nursing homes.
Each earns 0-10 points; the points set a multiplier on the home's Medicare payments. This changes
one home's turnover, holds everything else fixed, and reads the new multiplier off CMS's own curve.

It prices the payment formula only. Recruiting, agency cover and care quality are not included.
"""
import duckdb
import numpy as np
import pandas as pd

from common import DB, OUT, RAW, ensure_dirs

THRESHOLD, BENCHMARK = 0.40230, 0.75655  # CMS, FY 2027, expressed as staff retained
MEASURES = ["SNFRM", "SNF HAI", "DTC PAC SNF", "Long Stay Hospitalization", "Nursing Staff Turnover",
            "Total Nurse Staffing", "Discharge Function Score", "Falls with Major Injury (Long-Stay)"]


def achievement(turnover):
    kept = 1 - turnover
    points = (9 * (kept - THRESHOLD) / (BENCHMARK - THRESHOLD) + 0.5).clip(0, 10)
    return points.mask(kept >= BENCHMARK, 10.0).mask(kept < THRESHOLD, 0.0)


def improvement(turnover, baseline):
    kept, before = 1 - turnover, 1 - baseline
    points = (10 * (kept - before) / (BENCHMARK - before) - 0.5).clip(0, 9)
    return points.mask(kept >= BENCHMARK, 9.0).mask(kept <= before, 0.0)


def load():
    v = pd.read_csv(RAW / "snf_vbp.csv", dtype=str)
    num = lambda c: pd.to_numeric(v[c], errors="coerce")
    d = pd.DataFrame({"provnum": v["CMS Certification Number (CCN)"], "home": v["Provider Name"], "state": v["State"],
                      "turnover": num("Performance Period: FY 2025 Nursing Staff Turnover Measure Result"),
                      "baseline_turnover": num("Baseline Period: FY 2023 Nursing Staff Turnover Measure Result"),
                      "turnover_points": num("Nursing Staff Turnover Measure Score"),
                      "achievement_points": num("Nursing Staff Turnover Achievement Score"),
                      "improvement_points": num("Nursing Staff Turnover Improvement Score"),
                      "score": num("Performance Score"), "multiplier": num("Incentive Payment Multiplier")})
    points = pd.DataFrame({m: num(f"{m} Measure Score") for m in MEASURES})
    d["measures"], d["points"] = points.notna().sum(axis=1), points.sum(axis=1)
    p = pd.read_csv(RAW / "snf_medicare_payments.csv", dtype=str)
    p = p[p["SMRY_CTGRY"] == "PROVIDER"]
    pay = pd.to_numeric(p["TOT_MDCR_PYMT_AMT"], errors="coerce")
    d["medicare_payments"] = d["provnum"].map(dict(zip(p["PRVDR_ID"], pay)))
    return d


def main():
    ensure_dirs()
    d = load()
    print("all homes", len(d), "| scored", d["score"].notna().sum(), "| with payments", d["medicare_payments"].notna().sum())
    rebuilt = 10 * d["points"] / d["measures"]
    print("performance score rebuilt, largest gap:", (rebuilt - d["score"]).abs().max())
    print("achievement points rebuilt, largest gap:", (achievement(d["turnover"]) - d["achievement_points"]).abs().max())
    print("improvement points rebuilt, largest gap:",
          (improvement(d["turnover"], d["baseline_turnover"]) - d["improvement_points"]).abs().max())
    d = d.dropna(subset=["score", "multiplier", "turnover", "turnover_points", "medicare_payments"]).copy()

    curve = d.groupby("score")["multiplier"].mean()
    to_multiplier = lambda s: np.interp(s, curve.index, curve.values)
    print("multiplier curve, largest gap:", np.abs(to_multiplier(d["score"]) - d["multiplier"]).max())

    def value(new_points):
        gain = to_multiplier(d["score"] + 10 * (new_points - d["turnover_points"]) / d["measures"]) - d["multiplier"]
        return gain * d["medicare_payments"]

    # CMS credits the better of the two; a home with no baseline can only earn achievement points
    better = lambda t: np.maximum(achievement(t), improvement(t, d["baseline_turnover"]).fillna(0))
    d["value_10_points_lower"] = value(better((d["turnover"] - 0.10).clip(0)))
    quartile = d["turnover"].quantile(0.25)
    d["value_at_best_quartile"] = value(better(np.minimum(d["turnover"], quartile)))
    d["value_full_points"] = value(10.0)
    staff = duckdb.connect(str(DB), read_only=True).execute(
        "select provnum, eligible_staff from main_marts.cms_turnover_check where period = 'vbp_fy2025'").df()
    d["eligible_staff"] = d["provnum"].map(dict(zip(staff["provnum"], staff["eligible_staff"])))
    d["value_per_departure_avoided"] = d["value_10_points_lower"] / (0.10 * d["eligible_staff"])
    d["scores_zero_on_turnover"] = d["turnover_points"] == 0
    d.to_csv(OUT / "medicare_effect_by_home.csv", index=False, float_format="%.5f")

    bands = pd.cut(d["turnover"], [0, .3, .4, .5, .6, .7, 1.0], include_lowest=True,
                   labels=["30% or less", "30-40%", "40-50%", "50-60%", "60-70%", "Over 70%"])
    t = d.groupby(bands, observed=True).agg(
        homes=("provnum", "size"), median_multiplier=("multiplier", "median"),
        zero_points=("scores_zero_on_turnover", "mean"),
        median_payments=("medicare_payments", "median"),
        value_10_points_lower=("value_10_points_lower", "median"),
        value_at_best_quartile=("value_at_best_quartile", "median"))
    t.to_csv(OUT / "medicare_effect_by_turnover.csv")
    print("homes used", len(d), "| best-quartile turnover", round(quartile, 3))
    print(t.round(4).to_string())
    print(d[["value_10_points_lower", "value_at_best_quartile", "value_full_points", "medicare_payments"]]
          .describe(percentiles=[.1, .5, .9]).round(0).to_string())
    print("per departure avoided:", d["value_per_departure_avoided"].describe(percentiles=[.1, .5, .9]).round(0).to_dict())
    print("scoring zero on turnover:", d["scores_zero_on_turnover"].mean().round(3),
          "| already penalised:", (d["multiplier"] < 1).mean().round(3))


if __name__ == "__main__":
    main()
