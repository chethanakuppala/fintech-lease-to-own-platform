-- MARTS.MART_EXECUTIVE_SUMMARY: single-row funnel + top-line KPIs for the
-- Power BI / dashboard Executive Overview page.
CREATE OR REPLACE TABLE MARTS.MART_EXECUTIVE_SUMMARY AS
WITH apps AS (
    SELECT COUNT(*) AS applications, SUM(is_approved) AS approvals, SUM(converted_to_lease) AS conversions
    FROM ANALYTICS.FACT_APPLICATIONS
),
leases AS (
    SELECT COUNT(*) AS leases, SUM(lease_amount) AS lease_volume,
           SUM(CASE WHEN lease_status = 'Charged-Off' THEN 1 ELSE 0 END) AS charged_off_leases
    FROM ANALYTICS.FACT_LEASES
),
payments AS (
    SELECT COUNT(*) AS payments, SUM(payment_amount) AS payments_collected,
           SUM(CASE WHEN is_late_or_missed THEN 1 ELSE 0 END) AS late_or_missed_payments
    FROM ANALYTICS.FACT_PAYMENTS
)
SELECT
    a.applications,
    a.approvals,
    ROUND(100.0 * a.approvals / NULLIF(a.applications, 0), 2)             AS approval_rate_pct,
    a.conversions,
    ROUND(100.0 * a.conversions / NULLIF(a.approvals, 0), 2)              AS approved_to_lease_conversion_pct,
    l.leases,
    l.lease_volume,
    l.charged_off_leases,
    ROUND(100.0 * l.charged_off_leases / NULLIF(l.leases, 0), 2)          AS default_rate_pct,
    p.payments,
    p.payments_collected,
    ROUND(100.0 * p.late_or_missed_payments / NULLIF(p.payments, 0), 2)   AS delinquency_rate_pct
FROM apps a, leases l, payments p;
