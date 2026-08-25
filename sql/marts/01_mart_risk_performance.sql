-- MARTS.MART_RISK_PERFORMANCE
-- Business question: which customer/risk segments generate the most
-- delinquencies, and how does approval behavior vary by risk band?
CREATE OR REPLACE TABLE MARTS.MART_RISK_PERFORMANCE AS
WITH app_agg AS (
    SELECT
        risk_band,
        COUNT(*)                                            AS applications,
        SUM(is_approved)                                    AS approvals,
        ROUND(AVG(risk_score), 1)                            AS avg_risk_score
    FROM ANALYTICS.FACT_APPLICATIONS
    GROUP BY risk_band
),
lease_agg AS (
    SELECT
        risk_band,
        COUNT(*)                                                        AS leases,
        SUM(lease_amount)                                                AS lease_volume,
        SUM(CASE WHEN lease_status = 'Charged-Off' THEN 1 ELSE 0 END)   AS charged_off_leases
    FROM ANALYTICS.FACT_LEASES
    GROUP BY risk_band
),
payment_agg AS (
    SELECT
        risk_band,
        COUNT(*)                                                      AS payments,
        SUM(CASE WHEN payment_status = 'Missed' THEN 1 ELSE 0 END)   AS missed_payments,
        SUM(CASE WHEN is_late_or_missed THEN 1 ELSE 0 END)            AS late_or_missed_payments
    FROM ANALYTICS.FACT_PAYMENTS
    GROUP BY risk_band
)
SELECT
    a.risk_band,
    a.applications,
    a.approvals,
    ROUND(100.0 * a.approvals / NULLIF(a.applications, 0), 2)                          AS approval_rate_pct,
    a.avg_risk_score,
    COALESCE(l.leases, 0)                                                              AS leases,
    COALESCE(l.lease_volume, 0)                                                        AS lease_volume,
    COALESCE(l.charged_off_leases, 0)                                                  AS charged_off_leases,
    ROUND(100.0 * COALESCE(l.charged_off_leases, 0) / NULLIF(l.leases, 0), 2)          AS default_rate_pct,
    COALESCE(p.payments, 0)                                                            AS payments,
    ROUND(100.0 * COALESCE(p.late_or_missed_payments, 0) / NULLIF(p.payments, 0), 2)   AS delinquency_rate_pct
FROM app_agg a
LEFT JOIN lease_agg l ON a.risk_band = l.risk_band
LEFT JOIN payment_agg p ON a.risk_band = p.risk_band
ORDER BY a.risk_band;
