-- MARTS.MART_DATA_QUALITY: pipeline run history, sourced from
-- ANALYTICS.PIPELINE_RUN_LOG (written by src/pipeline.py after every run).
-- Each run writes one summary row per table (reject_reason IS NULL, with
-- extracted/loaded/rejected totals) plus one row per distinct defect type
-- found (reject_reason/reject_count only, totals NULL) -- filter on
-- reject_reason accordingly rather than summing every row blindly.
-- Powers the dashboard's Data Quality page.
CREATE OR REPLACE TABLE MARTS.MART_DATA_QUALITY AS
SELECT
    run_id, run_timestamp, table_name,
    records_extracted, records_loaded, records_rejected,
    reject_reason, reject_count
FROM ANALYTICS.PIPELINE_RUN_LOG
ORDER BY run_timestamp DESC;
