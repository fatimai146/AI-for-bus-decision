from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PARQUET = ROOT / "data" / "parquet"
OUT = ROOT / "outputs"
FIG = ROOT / "figures"
DB = ROOT / "data" / "warehouse.duckdb"

UA = {"User-Agent": "nursing-home-turnover-research/1.0"}
FIRST_QUARTER = "2022Q1"

# 1 = administrator; 5-12 = the nursing job codes in CMS's total nurse turnover measure
JOB_CODES = [1, 5, 6, 7, 8, 9, 10, 11, 12]


def ensure_dirs():
    for p in (RAW, PARQUET, OUT, FIG):
        p.mkdir(parents=True, exist_ok=True)
