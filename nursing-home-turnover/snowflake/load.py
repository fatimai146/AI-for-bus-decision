"""Load the CMS files into Snowflake: about 910 million shift rows (1.7 GB of Parquet).

Run setup.sql's statements, upload the files, then copy them into raw tables. Needs
SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER and SNOWFLAKE_PASSWORD in the environment.

    pip install "snowflake-connector-python[pandas]"
    python snowflake/load.py
"""
import os
from pathlib import Path

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

ROOT = Path(__file__).resolve().parents[1]


def main():
    con = snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"], role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"))
    for _ in con.execute_string((ROOT / "snowflake" / "setup.sql").read_text(), remove_comments=True):
        pass
    cur = con.cursor()
    cur.execute("use warehouse TURNOVER_WH")
    cur.execute("use schema NURSING_HOMES.RAW")

    cur.execute(f"put 'file://{ROOT}/data/parquet/shifts_*.parquet' @landing auto_compress=false")
    cur.execute("""copy into shifts from @landing pattern = '.*shifts_.*[.]parquet'
                   file_format = (format_name = parquet_files) match_by_column_name = case_insensitive""")
    print("shifts:", f"{cur.execute('select count(*) from shifts').fetchone()[0]:,}", "rows")

    # column names keep their original spelling, which the staging models quote
    for name in ["provider_info", "snf_vbp", "snf_medicare_payments"]:
        df = pd.read_csv(ROOT / "data" / "raw" / f"{name}.csv", dtype=str, keep_default_na=False)
        write_pandas(con, df, name.upper(), auto_create_table=True, overwrite=True)
        print(f"{name}: {len(df):,} rows")
    con.close()


if __name__ == "__main__":
    main()
