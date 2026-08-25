-- ANALYTICS.DIM_DATE: a standard date spine, built with a recursive CTE and
-- plain date-plus-integer arithmetic rather than an engine-specific table
-- function (DuckDB's generate_series, Snowflake's GENERATOR()) or
-- engine-specific formatting functions (DuckDB's strftime vs Snowflake's
-- TO_CHAR/MONTHNAME differ in output), so this file runs unmodified on
-- both DuckDB and Snowflake.
CREATE OR REPLACE TABLE ANALYTICS.DIM_DATE AS
WITH RECURSIVE date_spine (date_key) AS (
    SELECT DATE '2023-01-01'
    UNION ALL
    SELECT date_key + 1 FROM date_spine WHERE date_key < DATE '2027-12-31'
)
SELECT
    date_key,
    EXTRACT(YEAR FROM date_key)  AS year,
    EXTRACT(MONTH FROM date_key) AS month,
    EXTRACT(DAY FROM date_key)   AS day,
    EXTRACT(DOW FROM date_key)   AS day_of_week,
    CASE EXTRACT(MONTH FROM date_key)
        WHEN 1 THEN 'January' WHEN 2 THEN 'February' WHEN 3 THEN 'March'
        WHEN 4 THEN 'April' WHEN 5 THEN 'May' WHEN 6 THEN 'June'
        WHEN 7 THEN 'July' WHEN 8 THEN 'August' WHEN 9 THEN 'September'
        WHEN 10 THEN 'October' WHEN 11 THEN 'November' WHEN 12 THEN 'December'
    END AS month_name,
    CAST(EXTRACT(YEAR FROM date_key) AS VARCHAR) || '-' ||
        LPAD(CAST(EXTRACT(MONTH FROM date_key) AS VARCHAR), 2, '0') AS year_month
FROM date_spine;
