-- STAGING.STG_CUSTOMERS: light typing/trim pass over RAW.customers.
-- Heavy validation (dup IDs, blanks) already happened in the Python
-- validate stage before rows ever reach RAW -- this layer is the SQL-side
-- "no surprises" pass a warehouse team would still want in place.
CREATE OR REPLACE TABLE STAGING.STG_CUSTOMERS AS
SELECT
    TRIM(customer_id)   AS customer_id,
    TRIM(first_name)    AS first_name,
    TRIM(last_name)     AS last_name,
    TRIM(email_domain)  AS email_domain,
    UPPER(TRIM(state))  AS state,
    TRIM(credit_tier)   AS credit_tier,
    signup_date
FROM RAW.customers
WHERE customer_id IS NOT NULL;
