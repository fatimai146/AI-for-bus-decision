-- One-time setup for a Snowflake trial account. An extra-small warehouse that sleeps after a minute
-- idle keeps the whole project inside the free trial credit. The type is named because some accounts
-- default to ADAPTIVE, which ignores the size limit, with query acceleration (billed separately) on.
create warehouse if not exists TURNOVER_WH
    warehouse_type = 'STANDARD' warehouse_size = 'XSMALL' auto_suspend = 60 auto_resume = true
    initially_suspended = true enable_query_acceleration = false;
create database if not exists NURSING_HOMES;
create schema if not exists NURSING_HOMES.RAW;
create schema if not exists NURSING_HOMES.ANALYTICS;
use schema NURSING_HOMES.RAW;

create or replace file format parquet_files type = parquet;
create or replace stage landing file_format = parquet_files;

create or replace table shifts (
    provnum varchar(6), state varchar(2), work_date date, employee_id number(38, 0),
    job_code number(3, 0), emp_type number(3, 0), hours number(6, 2)
);
