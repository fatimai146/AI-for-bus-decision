"""Forecast the share of a home's current staff who will be gone within a year.

Homes only: the model never scores individual workers.

Backtest: stand at the end of quarter T with only the data visible then. A one-year outcome needs
five later quarters to confirm (four to elapse, one to prove the 90-day absence), so training uses
cohorts from T-5 and earlier. Three rules of thumb set the bar the model has to clear.
"""
import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import DB, OUT, ensure_dirs

FEATURES = ["staff", "aide_share", "rn_share", "share_under_90_days", "share_under_180_days",
            "contract_share", "hours_per_worker", "weekend_share", "people_per_staff",
            "staff_change_1q", "staff_change_4q", "hours_change_4q", "contract_share_change_4q",
            "recent_quarterly_departures", "prior_quarterly_departures", "state_departures"]
TARGET = "left_within_year"
CONFIRM_QUARTERS = 5
FIRST_TRAIN = pd.Period("2022Q3")


def load():
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute("select * from main_marts.facility_quarters order by provnum, quarter_start").df()
    df["q"] = pd.PeriodIndex(df["quarter_start"], freq="Q")
    df["people_per_staff"] = df["people_on_payroll"] / df["staff"]
    # what was already confirmed for the state's homes, at the same date
    df["state_departures"] = df.groupby(["state", "q"])["recent_quarterly_departures"].transform("mean")
    for c in ["staff_change_1q", "staff_change_4q", "hours_change_4q"]:
        df[c] = df[c].clip(-1, 2)
    return df


def boosted_model():
    return HistGradientBoostingRegressor(max_iter=250, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=100, l2_regularization=5, random_state=0)


def fit_predict(train, test):
    boosted = boosted_model()
    linear = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(), RidgeCV(np.logspace(-2, 4, 13)))
    w = np.sqrt(train["staff"])
    boosted.fit(train[FEATURES], train[TARGET], sample_weight=w)
    linear.fit(train[FEATURES], train[TARGET], ridgecv__sample_weight=w)
    # clip: a linear fit can run past 0-100% for unusual homes
    return boosted.predict(test[FEATURES]).clip(0, 1), linear.predict(test[FEATURES]).clip(0, 1)


def score(actual, pred):
    ok = pred.notna()
    a, p = actual[ok], pred[ok]
    varies = p.nunique() > 1
    flagged = p >= p.quantile(0.9)
    worst = a >= a.quantile(0.9)
    return {"homes": int(ok.sum()), "mean_abs_error": (a - p).abs().mean(),
            "rank_correlation": a.corr(p, method="spearman") if varies else np.nan,
            "r2": 1 - ((a - p) ** 2).sum() / ((a - a.mean()) ** 2).sum(),
            "loss_in_flagged_10pct": a[flagged].mean() if varies else np.nan, "loss_overall": a.mean(),
            "share_of_worst_10pct_caught": (flagged & worst).sum() / worst.sum() if varies else np.nan}


def backtest(df):
    rows, preds = [], []
    last = df.loc[df[TARGET].notna(), "q"].max()
    origin = FIRST_TRAIN + CONFIRM_QUARTERS
    while origin <= last:
        train = df[(df["q"] >= FIRST_TRAIN) & (df["q"] <= origin - CONFIRM_QUARTERS) & df[TARGET].notna()]
        # every method is scored on the same homes
        test = df[(df["q"] == origin) & df[TARGET].notna() & df["last_known_annual_departures"].notna()
                  & df["recent_quarterly_departures"].notna()].copy()
        test["Boosted trees"], test["Ridge regression"] = fit_predict(train, test)
        test["Same rate for every home"] = train.loc[train["q"] == origin - CONFIRM_QUARTERS, TARGET].mean()
        test["Last known annual rate"] = test["last_known_annual_departures"]
        base = train[train["recent_quarterly_departures"].notna()]
        slope, icpt = np.polyfit(base["recent_quarterly_departures"], base[TARGET], 1)
        test["Latest quarter's departures, scaled"] = icpt + slope * test["recent_quarterly_departures"]
        for m in METHODS:
            rows.append({"as_of": str(origin), "method": m, "train_rows": len(train),
                         **score(test[TARGET], test[m])})
        preds.append(test[["provnum", "state", "q", "staff", TARGET] + METHODS])
        origin += 1
    return pd.DataFrame(rows), pd.concat(preds)


METHODS = ["Same rate for every home", "Last known annual rate", "Latest quarter's departures, scaled",
           "Ridge regression", "Boosted trees"]


def clean_id_homes():
    """Homes whose turnover, rebuilt from shifts, matches CMS in all three published periods."""
    con = duckdb.connect(str(DB), read_only=True)
    return set(con.execute("""
        select provnum from main_marts.cms_turnover_check where published_turnover is not null
        group by 1 having count(*) = 3 and max(abs(turnover - published_turnover)) < 0.01""").df()["provnum"])


def what_matters(df):
    """How much accuracy is lost when one input is shuffled, at the latest testable date."""
    origin = df.loc[df[TARGET].notna(), "q"].max()
    train = df[(df["q"] >= FIRST_TRAIN) & (df["q"] <= origin - CONFIRM_QUARTERS) & df[TARGET].notna()]
    test = df[(df["q"] == origin) & df[TARGET].notna()]
    model = boosted_model().fit(train[FEATURES], train[TARGET], sample_weight=np.sqrt(train["staff"]))
    r = permutation_importance(model, test[FEATURES], test[TARGET], scoring="neg_mean_absolute_error",
                               n_repeats=5, random_state=0)
    return pd.Series(r.importances_mean, FEATURES, name="added_error").sort_values(ascending=False)


def main():
    ensure_dirs()
    df = load()
    by_origin, preds = backtest(df)
    by_origin.to_csv(OUT / "backtest_by_quarter.csv", index=False)
    preds.assign(q=preds["q"].astype(str)).to_parquet(OUT.parent / "data" / "backtest_predictions.parquet")
    summary = by_origin.drop(columns="as_of").groupby("method").mean().loc[METHODS]
    summary.to_csv(OUT / "backtest_summary.csv")
    print(by_origin.pivot(index="as_of", columns="method", values="mean_abs_error")[METHODS].round(4).to_string())
    print(summary.round(3).T.to_string())

    clean = preds[preds["provnum"].isin(clean_id_homes())]
    check = pd.DataFrame({m: score(clean[TARGET], clean[m]) for m in METHODS}).T
    check.to_csv(OUT / "backtest_clean_id_homes.csv")
    print("homes whose IDs verify against CMS:\n", check.round(3).T.to_string())
    importance = what_matters(df)
    importance.to_csv(OUT / "forecast_inputs.csv")
    print(importance.round(4).to_string())

    latest = df["q"].max()
    train = df[(df["q"] >= FIRST_TRAIN) & df[TARGET].notna()]
    live = df[df["q"] == latest].copy()
    live["forecast_boosted"], live["forecast_ridge"] = fit_predict(train, live)
    live.drop(columns=["q", "quarter_start"]).to_parquet(OUT.parent / "data" / "live_forecast.parquet")
    print("live as of", latest, "| homes", len(live), "| trained on", train["q"].min(), "to", train["q"].max())
    print(live[["forecast_boosted", "forecast_ridge"]].describe().round(3).to_string())


if __name__ == "__main__":
    main()
