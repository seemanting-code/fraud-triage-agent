import argparse
import csv
import hashlib
import re
from pathlib import Path

import duckdb


DEFAULT_LIMIT = 10
PROJECT_DIR = Path(__file__).resolve().parent
DATABASE_PATH = PROJECT_DIR / "fraud.duckdb"
CASES_DIR = PROJECT_DIR / "cases"
PACKETS_DIR = CASES_DIR / "packets"
ANSWER_KEY_PATH = CASES_DIR / "answer_key.csv"
SYSTEM_PROMPT_PATH = CASES_DIR / "system_prompt.txt"

EVIDENCE_COLUMNS = (
    "step",
    "type",
    "amount",
    "nameOrig",
    "nameDest",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
    "hour_of_day",
    "drain_ratio",
    "emptied_sender",
    "dest_looks_new",
    "dest_txn_count",
    "dest_unique_senders",
)
PACKET_COLUMNS = EVIDENCE_COLUMNS + ("risk_score",)
RISK_SCORE_EXPRESSION = (
    "(emptied_sender * 2) + (dest_looks_new * 2) "
    "+ COALESCE((drain_ratio >= 0.95)::INT, 0) "
    "+ (dest_unique_senders >= 2)::INT"
)


def parse_positive_limit(value):
    try:
        limit = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Limit must be a whole number.") from error
    if limit < 1:
        raise argparse.ArgumentTypeError("Limit must be at least 1.")
    return limit


def find_top_alerts(connection, limit):
    columns = ", ".join(PACKET_COLUMNS + ("isFraud",))
    rows = connection.execute(
        f"""
        SELECT {columns}
        FROM alerts
        ORDER BY risk_score DESC, amount DESC
        LIMIT ?
        """,
        [limit],
    ).fetchall()
    return [dict(zip(PACKET_COLUMNS + ("isFraud",), row)) for row in rows]


def build_single_alert_packet(connection, alert):
    sender = alert["nameOrig"]
    rows = connection.execute(
        f"""
        SELECT {", ".join(EVIDENCE_COLUMNS)},
               {RISK_SCORE_EXPRESSION} AS risk_score
        FROM features
        WHERE nameOrig = ?
          AND NOT (
                step = ?
            AND type = ?
            AND amount = ?
            AND nameDest = ?
          )
        ORDER BY step, risk_score DESC, amount DESC
        """,
        [
            sender,
            alert["step"],
            alert["type"],
            alert["amount"],
            alert["nameDest"],
        ],
    ).fetchall()
    other_transactions = [
        dict(zip(PACKET_COLUMNS, row)) for row in rows
    ]
    return {
        "alert": alert,
        "sender": sender,
        "other_transactions": other_transactions,
    }


def format_amount(value):
    if value is None:
        return "NULL"
    return f"{float(value):,.2f}"


def format_evidence_packet(packet):
    if "alert" in packet:
        alert = packet["alert"]
        lines = [
            "FRAUD TRIAGE EVIDENCE PACKET",
            "Case type: single alert",
            f"Alert transaction step={alert['step']} type={alert['type']} "
            f"amount={format_amount(alert['amount'])}",
            f"sender={alert['nameOrig']} recipient={alert['nameDest']}",
            (
                "sender balances: "
                f"before={format_amount(alert['oldbalanceOrg'])} "
                f"after={format_amount(alert['newbalanceOrig'])}"
            ),
            (
                "recipient balances: "
                f"before={format_amount(alert['oldbalanceDest'])} "
                f"after={format_amount(alert['newbalanceDest'])}"
            ),
            (
                "alert features: "
                f"hour_of_day={alert['hour_of_day']}; "
                f"drain_ratio={alert['drain_ratio']}; "
                f"emptied_sender={alert['emptied_sender']}; "
                f"dest_looks_new={alert['dest_looks_new']}; "
                f"dest_txn_count={alert['dest_txn_count']}; "
                f"dest_unique_senders={alert['dest_unique_senders']}; "
                f"risk_score={alert['risk_score']}"
            ),
            "",
            "Sender's other transactions in step order:",
        ]
        if not packet["other_transactions"]:
            lines.append("None")
        for number, transaction in enumerate(packet["other_transactions"], start=1):
            lines.extend(
                [
                    (
                        f"{number}. step={transaction['step']} "
                        f"type={transaction['type']} "
                        f"amount={format_amount(transaction['amount'])}"
                    ),
                    (
                        f"   sender={transaction['nameOrig']} "
                        f"recipient={transaction['nameDest']}"
                    ),
                    (
                        "   sender balances: "
                        f"before={format_amount(transaction['oldbalanceOrg'])} "
                        f"after={format_amount(transaction['newbalanceOrig'])}"
                    ),
                    (
                        "   recipient balances: "
                        f"before={format_amount(transaction['oldbalanceDest'])} "
                        f"after={format_amount(transaction['newbalanceDest'])}"
                    ),
                    (
                        "   features: "
                        f"hour_of_day={transaction['hour_of_day']}; "
                        f"drain_ratio={transaction['drain_ratio']}; "
                        f"emptied_sender={transaction['emptied_sender']}; "
                        f"dest_looks_new={transaction['dest_looks_new']}; "
                        f"dest_txn_count={transaction['dest_txn_count']}; "
                        f"dest_unique_senders={transaction['dest_unique_senders']}; "
                        f"risk_score={transaction['risk_score']}"
                    ),
                ]
            )
        return "\n".join(lines) + "\n"

    lines = [
        "FRAUD TRIAGE EVIDENCE PACKET",
        f"Cluster account: {packet['cluster_account']}",
        f"Link rule: {packet['link_rule']}",
        f"Linked transactions: {packet['linked_transaction_count']}",
        f"Transfers: {packet['transfer_count']}",
        f"Cash-outs: {packet['cashout_count']}",
        f"Distinct sender accounts: {packet['sender_count']}",
        f"Distinct transfer-origin accounts: {packet['transfer_sender_count']}",
        "",
        "TOTALS",
        "Sum of linked transaction amounts: "
        + format_amount(packet["totals"]["sum_of_linked_transaction_amounts"]),
        "Average linked transaction amount: "
        + format_amount(packet["totals"]["average_linked_transaction_amount"]),
        "Largest linked transaction amount: "
        + format_amount(packet["totals"]["largest_linked_transaction_amount"]),
        "",
        "TIMING (PaySim step values; not calendar dates)",
        f"Step range: {packet['timing']['first_step']}-{packet['timing']['last_step']}",
        "Steps: " + ", ".join(map(str, packet["timing"]["step_values"])),
        "Hour-of-day values: "
        + ", ".join(map(str, packet["timing"]["hour_of_day_values"])),
        "",
        "TRANSACTIONS IN STEP ORDER",
    ]

    for number, transaction in enumerate(packet["transactions"], start=1):
        lines.extend(
            [
                (
                    f"{number}. step={transaction['step']} "
                    f"type={transaction['type']} "
                    f"amount={format_amount(transaction['amount'])}"
                ),
                (
                    f"   sender={transaction['nameOrig']} "
                    f"recipient={transaction['nameDest']}"
                ),
                (
                    "   sender balances: "
                    f"before={format_amount(transaction['oldbalanceOrg'])} "
                    f"after={format_amount(transaction['newbalanceOrig'])}"
                ),
                (
                    "   recipient balances: "
                    f"before={format_amount(transaction['oldbalanceDest'])} "
                    f"after={format_amount(transaction['newbalanceDest'])}"
                ),
                (
                    "   features: "
                    f"hour_of_day={transaction['hour_of_day']}; "
                    f"drain_ratio={transaction['drain_ratio']}; "
                    f"emptied_sender={transaction['emptied_sender']}; "
                    f"dest_looks_new={transaction['dest_looks_new']}; "
                    f"dest_txn_count={transaction['dest_txn_count']}; "
                    f"dest_unique_senders={transaction['dest_unique_senders']}; "
                    f"risk_score={transaction['risk_score']}"
                ),
            ]
        )

    return "\n".join(lines) + "\n"


def packet_filename(cluster_account):
    account = str(cluster_account)
    safe_account = re.sub(r"[^A-Za-z0-9_-]+", "_", account).strip("_")
    if not safe_account:
        raise ValueError("Cluster account cannot be used in a packet filename.")
    if safe_account != account:
        suffix = hashlib.sha256(account.encode("utf-8")).hexdigest()[:8]
        safe_account = f"{safe_account}_{suffix}"
    if safe_account.startswith("alert_"):
        return f"{safe_account}.txt"
    return f"cluster_{safe_account}.txt"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Export evidence packets for top-risk single alerts."
    )
    parser.add_argument(
        "--limit",
        type=parse_positive_limit,
        default=DEFAULT_LIMIT,
        help=f"maximum clusters to save (default: {DEFAULT_LIMIT})",
    )
    args = parser.parse_args(argv)

    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"{DATABASE_PATH} was not found. Run build_tables.py first."
        )
    if not SYSTEM_PROMPT_PATH.is_file():
        raise FileNotFoundError(
            f"System prompt file was not found: {SYSTEM_PROMPT_PATH}"
        )

    with duckdb.connect(str(DATABASE_PATH), read_only=True) as connection:
        alerts = find_top_alerts(connection, args.limit)
        packets = [
            build_single_alert_packet(connection, alert)
            for alert in alerts
        ]

    PACKETS_DIR.mkdir(parents=True, exist_ok=True)
    for old_packet in PACKETS_DIR.glob("*.txt"):
        if old_packet.is_file():
            old_packet.unlink()
    for packet in packets:
        alert = packet["alert"]
        filename = packet_filename(
            f"alert_{alert['step']}_{alert['nameOrig']}"
        )
        packet_path = PACKETS_DIR / filename
        packet_path.write_text(format_evidence_packet(packet), encoding="utf-8")
        print(f"Saved {packet_path.relative_to(PROJECT_DIR)}")

    CASES_DIR.mkdir(parents=True, exist_ok=True)
    with ANSWER_KEY_PATH.open("w", newline="", encoding="utf-8") as answer_file:
        writer = csv.DictWriter(answer_file, fieldnames=["packet", "isFraud"])
        writer.writeheader()
        for packet in packets:
            alert = packet["alert"]
            filename = packet_filename(
                f"alert_{alert['step']}_{alert['nameOrig']}"
            )
            writer.writerow({
                "packet": filename,
                "isFraud": alert["isFraud"],
            })


if __name__ == "__main__":
    main()
