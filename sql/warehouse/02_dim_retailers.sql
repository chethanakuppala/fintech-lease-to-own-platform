-- ANALYTICS.DIM_RETAILERS
CREATE OR REPLACE TABLE ANALYTICS.DIM_RETAILERS AS
SELECT
    retailer_id, retailer_name, primary_category, region, onboarded_date
FROM STAGING.STG_RETAILERS;
