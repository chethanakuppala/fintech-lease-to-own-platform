-- ANALYTICS.DIM_CUSTOMERS
CREATE OR REPLACE TABLE ANALYTICS.DIM_CUSTOMERS AS
SELECT
    customer_id, first_name, last_name, email_domain, state, credit_tier, signup_date
FROM STAGING.STG_CUSTOMERS;
