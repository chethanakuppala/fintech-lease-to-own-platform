-- STAGING.STG_PAYMENTS: the orphan-payment check (payments without a
-- matching lease) is enforced in validate.py before load, but this join
-- re-affirms it at the SQL layer -- any RAW row surviving here provably
-- has a real lease behind it.
CREATE OR REPLACE TABLE STAGING.STG_PAYMENTS AS
SELECT
    p.payment_id, p.lease_id, p.payment_number, p.due_date, p.paid_date,
    p.payment_amount, p.payment_status, p.days_past_due, p.is_late_or_missed
FROM RAW.payments p
INNER JOIN STAGING.STG_LEASES l ON p.lease_id = l.lease_id;
