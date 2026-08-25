-- ANALYTICS.FACT_PAYMENTS: one row per scheduled weekly payment. Grain =
-- payment_id. Feeds delinquency and collections analysis.
CREATE OR REPLACE TABLE ANALYTICS.FACT_PAYMENTS AS
SELECT
    p.payment_id,
    p.lease_id,
    p.payment_number,
    p.due_date,
    p.paid_date,
    p.payment_amount,
    p.payment_status,
    p.days_past_due,
    p.is_late_or_missed,
    l.risk_band,
    l.credit_tier,
    l.product_category,
    l.retailer_id
FROM STAGING.STG_PAYMENTS p
INNER JOIN ANALYTICS.FACT_LEASES l ON p.lease_id = l.lease_id;
