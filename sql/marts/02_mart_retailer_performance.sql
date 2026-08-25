-- MARTS.MART_RETAILER_PERFORMANCE
-- Business question: which retailers have the highest approval rates, and
-- what % of their approved applications convert into funded leases?
CREATE OR REPLACE TABLE MARTS.MART_RETAILER_PERFORMANCE AS
WITH app_agg AS (
    SELECT
        retailer_id,
        COUNT(*)                        AS applications,
        SUM(is_approved)                AS approvals,
        SUM(converted_to_lease)         AS conversions,
        ROUND(AVG(risk_score), 1)       AS avg_risk_score
    FROM ANALYTICS.FACT_APPLICATIONS
    GROUP BY retailer_id
),
lease_agg AS (
    SELECT
        retailer_id,
        COUNT(*)          AS leases,
        SUM(lease_amount) AS lease_volume,
        SUM(CASE WHEN lease_status = 'Charged-Off' THEN 1 ELSE 0 END) AS charged_off_leases
    FROM ANALYTICS.FACT_LEASES
    GROUP BY retailer_id
),
payment_agg AS (
    SELECT
        retailer_id,
        COUNT(*) AS payments,
        SUM(CASE WHEN is_late_or_missed THEN 1 ELSE 0 END) AS late_or_missed_payments
    FROM ANALYTICS.FACT_PAYMENTS
    GROUP BY retailer_id
)
SELECT
    r.retailer_id,
    r.retailer_name,
    r.primary_category,
    r.region,
    a.applications,
    a.approvals,
    ROUND(100.0 * a.approvals / NULLIF(a.applications, 0), 2)                        AS approval_rate_pct,
    a.avg_risk_score,
    a.conversions,
    ROUND(100.0 * a.conversions / NULLIF(a.approvals, 0), 2)                          AS approved_to_lease_conversion_pct,
    COALESCE(l.leases, 0)                                                             AS leases,
    COALESCE(l.lease_volume, 0)                                                       AS lease_volume,
    ROUND(100.0 * COALESCE(l.charged_off_leases, 0) / NULLIF(l.leases, 0), 2)         AS default_rate_pct,
    ROUND(100.0 * COALESCE(p.late_or_missed_payments, 0) / NULLIF(p.payments, 0), 2)  AS delinquency_rate_pct
FROM ANALYTICS.DIM_RETAILERS r
LEFT JOIN app_agg a ON r.retailer_id = a.retailer_id
LEFT JOIN lease_agg l ON r.retailer_id = l.retailer_id
LEFT JOIN payment_agg p ON r.retailer_id = p.retailer_id
ORDER BY approval_rate_pct DESC NULLS LAST;
