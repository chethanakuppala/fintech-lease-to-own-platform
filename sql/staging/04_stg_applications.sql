-- STAGING.STG_APPLICATIONS: joins back to STG_RETAILERS/STG_CUSTOMERS as a
-- second, SQL-level referential-integrity gate (belt-and-suspenders on top
-- of the Python-stage FK checks in validate.py).
CREATE OR REPLACE TABLE STAGING.STG_APPLICATIONS AS
SELECT
    a.application_id,
    a.customer_id,
    a.retailer_id,
    a.product_id,
    a.application_date,
    a.product_category,
    a.purchase_amount,
    a.risk_score,
    a.risk_band,
    a.approval_status,
    a.decision_reason,
    a.application_channel,
    a.days_since_application,
    a.ticket_size_band
FROM RAW.applications a
INNER JOIN STAGING.STG_CUSTOMERS c ON a.customer_id = c.customer_id
INNER JOIN STAGING.STG_RETAILERS r ON a.retailer_id = r.retailer_id;
