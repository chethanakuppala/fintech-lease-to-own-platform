-- ANALYTICS.DIM_DATE: a standard date spine. DuckDB's generate_series is
-- used here for local dev; on Snowflake the equivalent is a recursive CTE
-- or the built-in GENERATOR() table function.
CREATE OR REPLACE TABLE ANALYTICS.DIM_DATE AS
SELECT
    CAST(d AS DATE)                    AS date_key,
    EXTRACT(YEAR FROM d)                AS year,
    EXTRACT(MONTH FROM d)               AS month,
    EXTRACT(DAY FROM d)                 AS day,
    EXTRACT(DOW FROM d)                 AS day_of_week,
    STRFTIME(CAST(d AS DATE), '%B')      AS month_name,
    STRFTIME(CAST(d AS DATE), '%Y-%m')   AS year_month
FROM generate_series(DATE '2023-01-01', DATE '2027-12-31', INTERVAL 1 DAY) AS t(d);
