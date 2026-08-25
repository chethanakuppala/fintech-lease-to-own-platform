-- STAGING.STG_LEASES
CREATE OR REPLACE TABLE STAGING.STG_LEASES AS
SELECT
    l.lease_id, l.application_id, l.customer_id, l.retailer_id, l.product_category,
    l.lease_amount, l.lease_start_date, l.lease_term_weeks, l.weekly_payment_amount,
    l.lease_status, l.is_delinquent_or_charged_off
FROM RAW.leases l
INNER JOIN STAGING.STG_APPLICATIONS a ON l.application_id = a.application_id;
