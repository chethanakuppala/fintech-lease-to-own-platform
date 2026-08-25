-- STAGING.STG_PRODUCTS
CREATE OR REPLACE TABLE STAGING.STG_PRODUCTS AS
SELECT
    TRIM(product_id)        AS product_id,
    TRIM(product_category)  AS product_category,
    TRIM(product_name)      AS product_name,
    ROUND(avg_retail_price, 2) AS avg_retail_price
FROM RAW.products
WHERE product_id IS NOT NULL AND avg_retail_price > 0;
