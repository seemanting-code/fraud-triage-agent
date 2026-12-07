import unittest

import duckdb

import agent


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.connection = duckdb.connect(":memory:")
        self.connection.execute(
            """
            CREATE TABLE features (
                step INTEGER,
                type VARCHAR,
                amount DOUBLE,
                nameOrig VARCHAR,
                nameDest VARCHAR,
                oldbalanceOrg DOUBLE,
                newbalanceOrig DOUBLE,
                oldbalanceDest DOUBLE,
                newbalanceDest DOUBLE,
                hour_of_day INTEGER,
                drain_ratio DOUBLE,
                emptied_sender INTEGER,
                dest_looks_new INTEGER,
                dest_txn_count INTEGER,
                dest_unique_senders INTEGER,
                isFraud INTEGER,
                isFlaggedFraud INTEGER
            )
            """
        )
        self.connection.executemany(
            "INSERT INTO features VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    10, "TRANSFER", 70, "S1", "D1", 100, 30, 0, 0, 10,
                    0.7, 0, 1, 2, 2, 1, 0,
                ),
                (
                    11, "TRANSFER", 20, "S2", "D1", 40, 20, 0, 0, 11,
                    0.5, 0, 1, 2, 2, 0, 1,
                ),
                (
                    12, "CASH_OUT", 70, "D1", "M1", 30, 0, 0, 0, 12,
                    1.0, 1, 1, 2, 2, 1, 0,
                ),
                (
                    15, "TRANSFER", 500, "S3", "D2", 500, 0, 0, 0, 15,
                    1.0, 1, 1, 1, 1, 1, 0,
                ),
                (
                    14, "CASH_OUT", 500, "D2", "M2", 500, 0, 0, 0, 14,
                    1.0, 1, 1, 1, 1, 1, 0,
                ),
            ],
        )
        self.connection.execute(
            """
            CREATE TABLE alerts AS
            SELECT *,
              (emptied_sender * 2) + (dest_looks_new * 2)
              + COALESCE((drain_ratio >= 0.95)::INT, 0)
              + (dest_unique_senders >= 2)::INT AS risk_score
            FROM features
            WHERE (emptied_sender * 2) + (dest_looks_new * 2)
              + COALESCE((drain_ratio >= 0.95)::INT, 0)
              + (dest_unique_senders >= 2)::INT >= 4
            """
        )

    def tearDown(self):
        self.connection.close()

    def test_top_alerts_are_ranked_by_risk_then_amount(self):
        alerts = agent.find_top_alerts(self.connection, 10)
        self.assertEqual(len(alerts), 3)
        self.assertEqual(alerts[0]["risk_score"], 6)
        self.assertEqual(alerts[0]["amount"], 70)

    def test_packet_has_sender_history_and_excludes_labels(self):
        alert = agent.find_top_alerts(self.connection, 10)[0]
        packet = agent.build_single_alert_packet(self.connection, alert)
        text = agent.format_evidence_packet(packet)

        self.assertEqual(packet["sender"], "D1")
        self.assertIn("sender balances:", text)
        self.assertIn("Sender's other transactions", text)
        self.assertIn("risk_score=", text)
        self.assertNotIn("isFraud", text)
        self.assertNotIn("isFlaggedFraud", text)

    def test_packet_filename_is_safe(self):
        filename = agent.packet_filename("../../bad/account")
        self.assertTrue(filename.startswith("cluster_bad_account_"))
        self.assertTrue(filename.endswith(".txt"))
        self.assertNotIn("/", filename)
        self.assertNotIn("\\", filename)


if __name__ == "__main__":
    unittest.main()
