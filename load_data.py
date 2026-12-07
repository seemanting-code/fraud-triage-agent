from pathlib import Path
import os

import duckdb


PROJECT_DIR = Path(__file__).resolve().parent
DATABASE_PATH = PROJECT_DIR / "fraud.duckdb"


def main():
    os.chdir(PROJECT_DIR)

    csv_path = PROJECT_DIR / "data" / "paysim.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(f"Required CSV file was not found: {csv_path}")

    connection = duckdb.connect(str(DATABASE_PATH))
    try:
        connection.execute(
            """
            CREATE OR REPLACE TABLE transactions AS
            SELECT * FROM read_csv_auto('data/paysim.csv')
            """
        )

        row_count = connection.execute(
            "SELECT COUNT(*) FROM transactions"
        ).fetchone()[0]
        print(f"Rows loaded: {row_count:,}")
        print("Fraud rate by transaction type:")

        summaries = connection.execute(
            """
            SELECT
                type,
                COUNT(*) AS transaction_count,
                SUM(isFraud) AS fraud_count,
                AVG(isFraud) AS fraud_rate
            FROM transactions
            GROUP BY type
            ORDER BY type
            """
        ).fetchall()

        for transaction_type, transaction_count, fraud_count, fraud_rate in summaries:
            print(
                f"  {transaction_type}: {fraud_rate:.2%} "
                f"({fraud_count:,} of {transaction_count:,} transactions)"
            )
    finally:
        connection.close()


if __name__ == "__main__":
    main()
