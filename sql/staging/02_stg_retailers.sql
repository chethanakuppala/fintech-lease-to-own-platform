-- STAGING.STG_RETAILERS
CREATE OR REPLACE TABLE STAGING.STG_RETAILERS AS
SELECT
    TRIM(retailer_id)       AS retailer_id,
    TRIM(retailer_name)     AS retailer_name,
    TRIM(primary_category)  AS primary_category,
    TRIM(region)             AS region,
    onboarded_date
FROM RAW.retailers
WHERE retailer_id IS NOT NULL;
