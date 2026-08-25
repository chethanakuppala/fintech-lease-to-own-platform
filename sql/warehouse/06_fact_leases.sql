-- ANALYTICS.FACT_LEASES: one row per funded lease. Grain = lease_id.
CREATE OR REPLACE TABLE ANALYTICS.FACT_LEASES AS
SELECT
    l.lease_id,
    l.application_id,
    l.customer_id,
    l.retailer_id,
    l.product_category,
    l.lease_amount,
    l.lease_start_date,
    l.lease_term_weeks,
    l.weekly_payment_amount,
    l.lease_status,
    l.is_delinquent_or_charged_off,
    a.risk_score,
    a.risk_band,
    c.credit_tier,
    r.retailer_name,
    r.region
FROM STAGING.STG_LEASES l
INNER JOIN STAGING.STG_APPLICATIONS a ON l.application_id = a.application_id
INNER JOIN STAGING.STG_CUSTOMERS c ON l.customer_id = c.customer_id
INNER JOIN STAGING.STG_RETAILERS r ON l.retailer_id = r.retailer_id;
