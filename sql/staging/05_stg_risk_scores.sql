-- STAGING.STG_RISK_SCORES
CREATE OR REPLACE TABLE STAGING.STG_RISK_SCORES AS
SELECT
    risk_score_id, application_id, customer_id, risk_score, risk_band, score_date, model_version
FROM RAW.risk_scores
WHERE risk_score BETWEEN 0 AND 100;
