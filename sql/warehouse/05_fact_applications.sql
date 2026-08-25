-- ANALYTICS.FACT_APPLICATIONS: one row per credit decision. Grain =
-- application_id. Feeds approval-rate and conversion-rate analysis.
CREATE OR REPLACE TABLE ANALYTICS.FACT_APPLICATIONS AS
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
    a.ticket_size_band,
    CASE WHEN a.approval_status = 'Approved' THEN 1 ELSE 0 END AS is_approved,
    CASE WHEN l.lease_id IS NOT NULL THEN 1 ELSE 0 END AS converted_to_lease
FROM STAGING.STG_APPLICATIONS a
LEFT JOIN STAGING.STG_LEASES l ON a.application_id = l.application_id;
