#!/usr/bin/env bash
# Load the CMS files into Snowflake, build and test every dbt model there, and compare with DuckDB.
# Needs SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER and SNOWFLAKE_PASSWORD, plus requirements-snowflake.txt.
set -euo pipefail
cd "$(dirname "$0")/.."
export DBT_TARGET=snowflake DBT_PROFILES_DIR=. DBT_SEND_ANONYMOUS_USAGE_STATS=false
(cd dbt && dbt debug)   # stop before the 60 GB download if the login does not work
python src/download.py
python snowflake/load.py
(cd dbt && dbt build)
python snowflake/compare.py
