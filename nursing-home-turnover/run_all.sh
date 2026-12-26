#!/usr/bin/env bash
# Rebuild everything. First run downloads about 60 GB of CSV (deleted as it is converted to 1.7 GB of
# Parquet) and needs roughly 16 GB of memory. Later runs skip the download.
set -euo pipefail
cd "$(dirname "$0")"
python src/download.py
export DBT_PROFILES_DIR=. DBT_SEND_ANONYMOUS_USAGE_STATS=false
(cd dbt && dbt build)
cd src
python medicare_cost.py
python forecast.py
python figures.py
python export_tableau.py
