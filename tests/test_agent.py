import csv
import tempfile
import unittest
from pathlib import Path

import duckdb

import agent


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.connection = duckdb.connect(":memory:")
        self.temp_dir = tempfile.TemporaryDirectory()
        csv_path = Path(self.temp_dir.name) / "transactions.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(
                [
                    "step",
                    "type",
                    "amount",
                    "nameOrig",
                    "oldbalanceOrg",
                    "newbalanceOrig",
                    "nameDest",
                    "oldbalanceDest",
                    "newbalanceDest",
                    "isFraud",
                    "isFlaggedFraud",
                ]
            )
            writer.writerows(
                [
                    [10, "TRANSFER", 70, "S1", 100, 30, "D1", 0, 0, 1, 0],
                    [11, "TRANSFER", 20, "S2", 40, 20, "D1", 0, 0, 0, 1],
                    [12, "CASH_OUT", 70, "D1", 30, 0, "M1", 0, 0, 1, 0],
                    [13, "TRANSFER", 1, "S4", 100, 99, "M1", 0, 1, 0, 0],
                    [14, "CASH_OUT", 500, "D2", 500, 0, "M2", 0, 0, 1, 0],
                    [15, "TRANSFER", 500, "S3", 500, 0, "D2", 0, 0, 1, 0],
                ]
            )

        features_sql = (agent.PROJECT_DIR / "features.sql").read_text(
            encoding="utf-8"
        )
        alerts_sql = (agent.PROJECT_DIR / "alerts.sql").read_text(
            encoding="utf-8"
        )
        self.connection.execute(features_sql, [str(csv_path)])
        self.connection.execute(alerts_sql)

    def tearDown(self):
        self.connection.close()
        self.temp_dir.cleanup()

    def test_feature_scores_match_expected_values(self):
        rows = self.connection.execute(
            "SELECT step, risk_score FROM features ORDER BY step"
        ).fetchall()
        self.assertEqual(
            rows,
            [(10, 3), (11, 3), (12, 6), (13, 1), (14, 5), (15, 5)],
        )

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
