"""Download the CMS source files.

- Payroll-Based Journal (PBJ) Employee Detail: one row per nursing home, worker, day and job.
  About 3.6 GB of CSV per quarter. Each file is streamed to disk, reduced to nursing and
  administrator job codes, saved as Parquet, and the CSV is deleted.
- Care Compare Provider Information: CMS's own published turnover, used to validate ours.
- FY 2027 Skilled Nursing Facility Value-Based Purchasing results: payment multipliers.
- Medicare Post-Acute Care Utilization, FY 2024: Medicare payments to each home.

Finished files are skipped, so the script can be stopped and restarted.
"""
import re
from concurrent.futures import ThreadPoolExecutor

import duckdb
import requests

from common import FIRST_QUARTER, JOB_CODES, PARQUET, RAW, UA, ensure_dirs

CATALOG = "https://data.cms.gov/data.json"
PROVIDER_CATALOG = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items"
PROVIDER_FILES = {"4pq5-n9py": "provider_info", "284v-j9fz": "snf_vbp"}
MEDICARE_PAYMENTS = ("https://data.cms.gov/sites/default/files/2026-07/"
                     "aef4ec54-f674-41a1-9abb-b10e084910ab/RY26_PACPUF_SNF_2024_main_S.csv")


def stream(url, path):
    part = path.with_suffix(path.suffix + ".part")
    with requests.get(url, headers=UA, stream=True, timeout=120) as r:
        r.raise_for_status()
        expected = int(r.headers.get("Content-Length", 0)) if "Content-Encoding" not in r.headers else 0
        with open(part, "wb") as f:
            for chunk in r.iter_content(1 << 22):
                f.write(chunk)
    if expected and part.stat().st_size != expected:
        raise IOError(f"{path.name}: got {part.stat().st_size} bytes, expected {expected}")
    part.rename(path)


def employee_detail_urls():
    catalog = requests.get(CATALOG, headers=UA, timeout=120).json()
    urls = {}
    for ds in catalog["dataset"]:
        if "Payroll Based Journal Employee Detail" not in ds["title"]:
            continue
        for dist in ds["distribution"]:
            m = re.search(r"CY(\d{4})Q(\d)", dist.get("downloadURL") or "")
            if m:
                urls[f"{m[1]}Q{m[2]}"] = dist["downloadURL"]
    return {q: u for q, u in sorted(urls.items()) if q >= FIRST_QUARTER}


def fetch_quarter(item):
    quarter, url = item
    out = PARQUET / f"shifts_{quarter}.parquet"
    if out.exists():
        return f"{quarter} cached"
    csv = RAW / f"employeedetail_{quarter}.csv"
    if not csv.exists():
        stream(url, csv)
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='3GB'; SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{RAW / ('tmp_' + quarter)}'")
    codes = ",".join(map(str, JOB_CODES))
    tmp = out.with_suffix(".tmp")
    # read by position: header spelling varies, and quarters before 2023 have no footnote column
    names = ["provnum", "state", "quarter", "work_date", "employee_id", "job_code", "emp_type", "hours", "footnote"]
    with open(csv, encoding="utf-8") as f:
        width = f.readline().count(",") + 1
    columns = "{" + ", ".join(f"'{c}': 'VARCHAR'" for c in names[:width]) + "}"
    con.execute(f"""
        COPY (
            SELECT provnum, state, strptime(work_date, '%Y%m%d')::DATE AS work_date,
                   employee_id::BIGINT AS employee_id, job_code::UTINYINT AS job_code,
                   emp_type::UTINYINT AS emp_type, hours::DECIMAL(6,2) AS hours
            FROM read_csv('{csv}', header=false, skip=1, delim=',', quote='"', encoding='utf-8',
                 columns={columns})
            WHERE job_code::INT IN ({codes})
            ORDER BY provnum, employee_id, work_date
        ) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)""")
    n = con.execute(f"SELECT count(*) FROM read_parquet('{tmp}')").fetchone()[0]
    tmp.rename(out)
    csv.unlink()
    return f"{quarter}: {n:,} nursing and administrator rows"


def fetch_provider_files():
    items = requests.get(PROVIDER_CATALOG, headers=UA, timeout=120).json()
    for ds in items:
        name = PROVIDER_FILES.get(ds["identifier"])
        if name and not (RAW / f"{name}.csv").exists():
            stream(ds["distribution"][0]["downloadURL"], RAW / f"{name}.csv")
            print(name, "released", ds.get("released"), flush=True)


def fetch_medicare_payments():
    out = RAW / "snf_medicare_payments.csv"
    if not out.exists():
        stream(MEDICARE_PAYMENTS, out)
        print("Medicare payments per home, FY 2024", flush=True)


def main():
    ensure_dirs()
    fetch_provider_files()
    fetch_medicare_payments()
    urls = employee_detail_urls()
    print(f"{len(urls)} quarters: {min(urls)} to {max(urls)}", flush=True)
    with ThreadPoolExecutor(3) as pool:
        for msg in pool.map(fetch_quarter, urls.items()):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
