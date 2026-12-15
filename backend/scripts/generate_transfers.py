"""Generate SYNTHETIC account transfers with two injected fraud patterns.

    cd backend && python scripts/generate_transfers.py

Writes dataset/transfer_accounts.csv and dataset/transfers.csv. Uses the same invented
customers and devices as the QR data. Nothing here describes real people or banks.

Fraud patterns (we invented them, so results are far easier than real life):
  account_takeover  another device sends large amounts to someone never paid before
  mule_account      many different people send to one recently opened account
Honest behaviour deliberately overlaps: new recipients, new phones, rent-sized amounts,
typing mistakes in names, and friends collecting money for a gift.
"""
import argparse
import csv
import hashlib
import math
import random
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from scripts.registry_data import CITY_NAMES, START_DATE, generate_registry  # noqa: E402

NUM_DAYS = 60
TARGET = 30_000
FRAUD_RATE = 0.025
TAKEOVER_SHARE = 0.6
MEDIAN_DZD = 6_000
MULE_ACCOUNTS = 40
HOURS = [1, 1, 1, 1, 1, 1, 3, 6, 8, 8, 8, 8, 7, 7, 8, 8, 8, 8, 9, 9, 9, 9, 5, 2]
ACCOUNT_FIELDS = ["account_id", "holder_name", "city", "opened_on", "phone_end"]
FIELDS = ["transaction_id", "payer_id", "beneficiary_id", "recipient_name", "amount_dzd",
          "timestamp", "device_id", "city", "payer_account_age_days", "is_fraud", "fraud_type"]


def phone_end(account_id):
    """Invented last 4 phone digits. Taken from a hash so the transfers themselves do not change."""
    return f"{int(hashlib.sha256(account_id.encode()).hexdigest(), 16) % 10_000:04d}"


def build_accounts(rng, payers):
    """One account per customer, plus recently opened accounts that fraudsters use."""
    accounts = [{"account_id": f"SYN-ALG-C{p['payer_id'][1:]}-01", "holder_name": p["name"],
                 "city": p["home_city"], "opened_on": p["account_created_at"]} for p in payers]
    for i in range(1, MULE_ACCOUNTS + 1):
        owner = rng.choice(payers)
        accounts.append({"account_id": f"SYN-ALG-C9{i:03d}-01", "holder_name": owner["name"],
                         "city": rng.choice(CITY_NAMES),
                         "opened_on": START_DATE - timedelta(days=rng.randint(3, 40))})
    for account in accounts:
        account["phone_end"] = phone_end(account["account_id"])
    return accounts


def generate(registry, seed=42, target=TARGET):
    rng = random.Random(seed + 7)
    payers = registry["payers"]
    accounts = build_accounts(rng, payers)
    customers, mules = accounts[:len(payers)], accounts[len(payers):]
    own = {p["payer_id"]: a for p, a in zip(payers, customers)}
    devices = {}
    for d in registry["devices"]:
        devices.setdefault(d["payer_id"], []).append(d["device_id"])
    contacts = {p["payer_id"]: rng.sample(
        [a for a in customers if a is not own[p["payer_id"]]], rng.randint(3, 6))
        for p in payers}
    spend = {p["payer_id"]: math.exp(rng.gauss(0, 0.5)) for p in payers}

    def moment(night=False):
        day = START_DATE + timedelta(days=rng.randrange(NUM_DAYS))
        hour = (rng.choice([0, 1, 2, 3, 4, 22, 23]) if night
                else rng.choices(range(24), weights=HOURS)[0])
        return datetime.combine(day, time(hour, rng.randrange(60), rng.randrange(60)))

    def amount(payer, low=1.0, high=1.0):
        median = MEDIAN_DZD * spend[payer["payer_id"]] * rng.uniform(low, high)
        return max(200, min(2_000_000, round(rng.lognormvariate(math.log(median), 0.5))))

    def row(payer, account, value, when, device=None, city=None, fraud=None, name=None):
        return {"payer_id": payer["payer_id"], "beneficiary_id": account["account_id"],
                "recipient_name": name or account["holder_name"], "amount_dzd": value,
                "timestamp": when, "device_id": device or devices[payer["payer_id"]][0],
                "city": city or payer["home_city"],
                "payer_account_age_days": max(0, (when.date() - payer["account_created_at"]).days),
                "is_fraud": fraud is not None, "fraud_type": fraud}

    fraud_target = round(target * FRAUD_RATE)
    rows = []

    # Honest group collections: several friends send to one person within an hour.
    for _ in range(max(1, target // 3000)):
        organiser, start = rng.choice(customers), moment()
        for payer in rng.sample(payers, rng.randint(4, 6)):
            rows.append(row(payer, organiser, amount(payer, 0.3, 0.8),
                            start + timedelta(minutes=rng.randint(0, 55))))

    while len(rows) < target - fraud_target:
        payer = rng.choice(payers)
        pid = payer["payer_id"]
        account = rng.choice(contacts[pid]) if rng.random() < 0.85 else rng.choice(customers)
        value, device, city, name = amount(payer), None, None, None
        odd = rng.random()
        if odd < 0.04:
            value = amount(payer, 3, 10)  # rent, a car deposit, a family emergency
        elif odd < 0.08:
            device = devices[pid][-1]
        elif odd < 0.11:
            device = f"NEWPHONE-{pid}"  # an honest new phone
        elif odd < 0.15:
            city = rng.choice([c for c in CITY_NAMES if c != payer["home_city"]])
        elif odd < 0.16:
            name = account["holder_name"].split()[0]  # typed only the first name
        rows.append(row(payer, account, value, moment(), device, city, name=name))

    takeover_end = len(rows) + round(fraud_target * TAKEOVER_SHARE)
    while len(rows) < takeover_end:
        victim = rng.choice(payers)
        attacker = rng.choice([p for p in payers if p is not victim])
        account = rng.choice(mules) if rng.random() < 0.7 else rng.choice(customers)
        city = (rng.choice([c for c in CITY_NAMES if c != victim["home_city"]])
                if rng.random() < 0.5 else None)
        start = moment(night=rng.random() < 0.5)
        careful = rng.random() < 0.25  # stays close to the victim's usual amounts
        for _ in range(min(rng.randint(1, 3), takeover_end - len(rows))):
            value = amount(victim, 1.2, 2.5) if careful else amount(victim, 4, 15)
            rows.append(row(victim, account, value, start + timedelta(minutes=rng.randint(0, 30)),
                            devices[attacker["payer_id"]][0], city, "account_takeover"))

    while len(rows) < target:
        account, start = rng.choice(mules), moment()
        senders = rng.sample(payers, min(rng.randint(6, 12), target - len(rows)))
        for payer in senders:  # victims of a scam, each on their own phone
            rows.append(row(payer, account, amount(payer, 0.5, 4),
                            start + timedelta(minutes=rng.randint(0, 59)), fraud="mule_account"))

    rows.sort(key=lambda r: r["timestamp"])
    for number, item in enumerate(rows, 1):
        item["transaction_id"] = f"TRF-{number:06d}"
    return accounts, rows


def write(accounts, rows, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "transfer_accounts.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, ACCOUNT_FIELDS)
        writer.writeheader()
        writer.writerows(accounts)
    with open(out_dir / "transfers.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, FIELDS)
        writer.writeheader()
        writer.writerows({**r, "timestamp": r["timestamp"].isoformat(),
                          "is_fraud": int(r["is_fraud"]), "fraud_type": r["fraud_type"] or ""}
                         for r in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", default=str(BACKEND_DIR / "dataset"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    accounts, rows = generate(generate_registry(seed=args.seed), args.seed)
    write(accounts, rows, args.out_dir)
    fraud = sum(r["is_fraud"] for r in rows)
    print(f"Wrote {len(rows):,} synthetic transfers ({fraud:,} fraud) to {args.out_dir}")


if __name__ == "__main__":
    main()
