CREATE TABLE features AS
WITH transactions_with_features AS (
  SELECT
    *,
    step % 24 AS hour_of_day,
    amount / NULLIF(oldbalanceOrg, 0) AS drain_ratio,
    (newbalanceOrig = 0 AND oldbalanceOrg > 0)::INT AS emptied_sender,
    (oldbalanceDest = 0 AND newbalanceDest = 0)::INT AS dest_looks_new,
    COUNT(*) OVER (PARTITION BY nameDest) AS dest_txn_count,
    COUNT(DISTINCT nameOrig) OVER (PARTITION BY nameDest) AS dest_unique_senders
  FROM read_csv_auto(?)
  WHERE type IN ('TRANSFER', 'CASH_OUT')
)
SELECT *,
  (emptied_sender * 2) + (dest_looks_new * 2)
  + COALESCE((drain_ratio >= 0.95)::INT, 0)
  + (dest_unique_senders >= 2)::INT AS risk_score
FROM transactions_with_features;
