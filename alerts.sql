CREATE TABLE alerts AS
SELECT *,
  (emptied_sender * 2) + (dest_looks_new * 2)
  + COALESCE((drain_ratio >= 0.95)::INT, 0)
  + (dest_unique_senders >= 2)::INT AS risk_score
FROM features
WHERE risk_score >= 4
ORDER BY risk_score DESC, amount DESC
LIMIT 500;
