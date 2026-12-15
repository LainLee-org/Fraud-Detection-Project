"""Fill a fresh database with demo payments, so the dashboard has something to show.

Replays real rows from the synthetic dataset (every fraud row and a sample of normal ones from
the last weeks) through the running API, with the timestamps moved to the last two days. The API
decides each one exactly as it would for a customer. Nothing here is a real payment.

    python scripts/replay_demo.py            # API on http://127.0.0.1:5000
    python scripts/replay_demo.py --count 150
"""
import argparse
import json
import random
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

DATASET = Path(__file__).resolve().parent.parent / "dataset"


def post(base, path, body):
    request = urllib.request.Request(
        base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        return {"error": error.read().decode()[:200]}


def sample(frame, count, rng):
    """Every fraud row first (a demo needs some), then normal rows to fill the count."""
    fraud = frame[frame.is_fraud == 1].tail(count // 3)
    normal = frame[frame.is_fraud == 0].tail(20000).sample(count - len(fraud), random_state=rng.randint(0, 10**6))
    return pd.concat([fraud, normal])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://127.0.0.1:5000/api")
    parser.add_argument("--count", type=int, default=120, help="payments to send, split between QR and transfer")
    args = parser.parse_args()
    rng = random.Random(7)

    qr = sample(pd.read_csv(DATASET / "transactions.csv"), args.count * 2 // 3, rng)
    transfers = sample(pd.read_csv(DATASET / "transfers.csv"), args.count // 3, rng)

    jobs = [("qr", r) for r in qr.to_dict("records")] + [("transfer", r) for r in transfers.to_dict("records")]
    rng.shuffle(jobs)

    # Spread them over the last two days, in order: the API wants times that never go backwards.
    end = datetime.now().replace(microsecond=0) - timedelta(minutes=5)
    start = max(end - timedelta(days=2), datetime(2026, 12, 14))
    step = (end - start) / len(jobs)

    sent = {"APPROVE": 0, "REVIEW": 0, "BLOCK": 0}
    for i, (method, row) in enumerate(jobs):
        body = {
            "method": method, "payer_id": row["payer_id"], "beneficiary_id": row["beneficiary_id"],
            "amount_dzd": int(row["amount_dzd"]), "device_id": row["device_id"], "city": row["city"],
            "timestamp": (start + step * i).isoformat(),
        }
        if method == "qr":
            body["merchant_id"] = row["merchant_id"]
        else:
            body["recipient_name"] = row["recipient_name"]
        result = post(args.api, "/payments", body)
        if "decision" in result:
            sent[result["decision"]] += 1
        else:
            print("skipped:", result)
    print("Sent", sum(sent.values()), "payments:", sent)


if __name__ == "__main__":
    main()
