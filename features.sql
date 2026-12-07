CREATE TABLE features AS
SELECT
  *,
  step % 24 AS hour_of_day,
  amount / NULLIF(oldbalanceOrg, 0) AS drain_ratio,
  (newbalanceOrig = 0 AND oldbalanceOrg > 0)::INT AS emptied_sender,
  (oldbalanceDest = 0 AND newbalanceDest = 0)::INT AS dest_looks_new,
  COUNT(*) OVER (PARTITION BY nameDest) AS dest_txn_count,
  COUNT(DISTINCT nameOrig) OVER (PARTITION BY nameDest) AS dest_unique_senders
FROM read_csv_auto('data/paysim.csv')
WHERE type IN ('TRANSFER', 'CASH_OUT');
