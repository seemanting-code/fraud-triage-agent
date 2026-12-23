from pathlib import Path
import os

import duckdb
from data_source import find_paysim_csv


PROJECT_DIR = Path(__file__).resolve().parent
DATABASE_PATH = PROJECT_DIR / "fraud.duckdb"


def main():
    os.chdir(PROJECT_DIR)

    csv_path = find_paysim_csv(PROJECT_DIR)

    features_sql = (PROJECT_DIR / "features.sql").read_text(encoding="utf-8")
    alerts_sql = (PROJECT_DIR / "alerts.sql").read_text(encoding="utf-8")

    connection = duckdb.connect(str(DATABASE_PATH))
    try:
        connection.execute("DROP TABLE IF EXISTS alerts")
        connection.execute("DROP TABLE IF EXISTS features")
        connection.execute(features_sql, [str(csv_path)])
        connection.execute(alerts_sql)

        result = connection.execute(
            """
            SELECT *
            FROM alerts
            ORDER BY risk_score DESC, amount DESC
            LIMIT 20
            """
        )
        columns = [description[0] for description in result.description]
        rows = result.fetchall()

        print(f"Top {len(rows)} alert(s):")
        for row in rows:
            print(dict(zip(columns, row)))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
