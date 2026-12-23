CREATE TABLE alerts AS
SELECT *
FROM features
WHERE risk_score >= 4
ORDER BY risk_score DESC, amount DESC
LIMIT 500;
