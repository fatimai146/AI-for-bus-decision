"""Draw the README figures from the dbt marts and the analysis outputs."""
import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from common import DB, FIG, OUT, ROOT, ensure_dirs

NAVY, RED, GREY, LIGHT = "#1f3a5f", "#c0392b", "#7f8c8d", "#d5dbe1"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titlelocation": "left", "axes.titlesize": 14,
                     "axes.titleweight": "bold", "figure.dpi": 150})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name)
    plt.close(fig)


def survival(con):
    d = con.execute("""select role, day, share_still_working s from main_marts.new_hire_survival
                       where start_type = 'Regular' and worker_type = 'Employee' and role <> 'All'
                         and day between 14 and 365 order by day""").df()
    fig, ax = plt.subplots(figsize=(9, 5))
    ends = {}
    for role, colour, label in [("RN", NAVY, "Registered nurses"), ("LPN", GREY, "Licensed practical nurses"),
                                ("Aide", RED, "Nurse aides")]:
        x = d[d["role"] == role]
        ax.plot(x["day"], x["s"] * 100, color=colour, lw=2.5)
        ends[label] = (x["s"].iloc[-1] * 100, colour)
    # spread the end labels: the RN and LPN lines finish almost together
    ys = sorted(ends.items(), key=lambda kv: -kv[1][0])
    y = 101
    for label, (end, colour) in ys:
        y = min(y - 5, end + 1)
        ax.text(369, y, f"{label}  {end:.0f}%", color=colour, va="center", fontweight="bold")
    ax.axvline(90, color=LIGHT, lw=1.5, zorder=0)
    ax.text(93, 96, "90 days", color=GREY)
    ax.set(xlim=(14, 365), ylim=(0, 100), xlabel="Days since first shift", ylabel="Still working there (%)",
           title="Most new nursing home hires are gone within a year")
    save(fig, "1_new_hire_survival.png")


def tenure(con):
    d = con.execute("""select tenure, sum(departures) n from main_marts.departures_by_tenure
                       where year_left = 2025 group by 1 order by 1""").df()
    share = d["n"] / d["n"].sum() * 100
    fig, ax = plt.subplots(figsize=(9, 4))
    labels = d["tenure"].str[3:]
    ax.barh(labels, share, color=[RED, RED, NAVY, NAVY, NAVY])
    ax.invert_yaxis()
    for i, v in enumerate(share):
        ax.text(v + 0.4, i, f"{v:.0f}%", va="center", fontweight="bold")
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.set_title(f"{share[:2].sum():.0f}% of employees who left in 2025 had been there 90 days or less", fontsize=13)
    save(fig, "2_departures_by_tenure.png")


def forecast():
    p = pd.read_parquet(ROOT / "data" / "backtest_predictions.parquet")
    p["group"] = p.groupby("q")["Boosted trees"].transform(lambda s: pd.qcut(s, 10, labels=False)) + 1
    g = p.groupby("group")[["Boosted trees", "left_within_year"]].mean() * 100
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(g.index, g["left_within_year"], color=[NAVY] * 9 + [RED], width=0.7, label="Actually left")
    ax.plot(g.index, g["Boosted trees"], "o", color="black", ms=6, label="Forecast")
    for i, v in g["left_within_year"].items():
        ax.text(i, 1.5, f"{v:.0f}%", ha="center", color="white", fontweight="bold")
    ax.set(xticks=g.index, xlabel="Homes in ten equal groups, lowest to highest forecast",
           ylabel="Staff gone within a year (%)", title="Homes the forecast flags do lose more of their staff")
    ax.legend(frameon=False, loc="upper left")
    save(fig, "3_forecast_check.png")
    print(g.round(1).to_string())


def medicare():
    t = pd.read_csv(OUT / "medicare_effect_by_turnover.csv")
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(t["turnover"], t["value_10_points_lower"], color=[NAVY] * 5 + [RED], width=0.65)
    for i, v in enumerate(t["value_10_points_lower"]):
        ax.text(i, v + 50, f"${v:,.0f}", ha="center", fontweight="bold")
    ax.yaxis.set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Home's current nursing staff turnover")
    ax.set_title("Medicare pays the typical home very little to cut turnover\n", pad=2)
    ax.text(0, 1.02, "Extra yearly payment for turnover 10 points lower, median home, fiscal 2027",
            transform=ax.transAxes, color=GREY)
    save(fig, "4_medicare_value.png")


if __name__ == "__main__":
    ensure_dirs()
    con = duckdb.connect(str(DB), read_only=True)
    survival(con)
    tenure(con)
    forecast()
    medicare()
