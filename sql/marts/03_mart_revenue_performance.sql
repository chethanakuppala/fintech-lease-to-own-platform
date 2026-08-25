-- MARTS.MART_REVENUE_PERFORMANCE
-- Business question: how does lease performance (volume, ticket size,
-- delinquency, default) vary by product category?
CREATE OR REPLACE TABLE MARTS.MART_REVENUE_PERFORMANCE AS
WITH lease_agg AS (
    SELECT
        product_category,
        COUNT(*)                                                        AS leases,
        SUM(lease_amount)                                                AS lease_volume,
        ROUND(AVG(lease_amount), 2)                                      AS avg_lease_amount,
        SUM(CASE WHEN lease_status = 'Charged-Off' THEN 1 ELSE 0 END)   AS charged_off_leases,
        SUM(CASE WHEN lease_status = 'Completed' THEN 1 ELSE 0 END)     AS completed_leases,
        SUM(CASE WHEN lease_status = 'Active' THEN 1 ELSE 0 END)        AS active_leases
    FROM ANALYTICS.FACT_LEASES
    GROUP BY product_category
),
payment_agg AS (
    SELECT
        product_category,
        COUNT(*)                                                      AS payments,
        SUM(payment_amount)                                            AS payments_collected,
        SUM(CASE WHEN is_late_or_missed THEN 1 ELSE 0 END)            AS late_or_missed_payments
    FROM ANALYTICS.FACT_PAYMENTS
    GROUP BY product_category
)
SELECT
    l.product_category,
    l.leases,
    l.lease_volume,
    l.avg_lease_amount,
    l.active_leases,
    l.completed_leases,
    l.charged_off_leases,
    ROUND(100.0 * l.charged_off_leases / NULLIF(l.leases, 0), 2)                     AS default_rate_pct,
    COALESCE(p.payments, 0)                                                          AS payments,
    COALESCE(p.payments_collected, 0)                                                AS payments_collected,
    ROUND(100.0 * COALESCE(p.late_or_missed_payments, 0) / NULLIF(p.payments, 0), 2) AS delinquency_rate_pct
FROM lease_agg l
LEFT JOIN payment_agg p ON l.product_category = p.product_category
ORDER BY l.lease_volume DESC;
