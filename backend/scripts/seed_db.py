"""Load the generated CSV files (backend/dataset/) into SQLite.

Usage (from the backend folder):

    python scripts/generate_data.py                  # 1. write the CSVs
    python scripts/seed_db.py                        # 2. load registry only
    python scripts/seed_db.py --with-transactions    #    ... plus 60k transactions

Re-running this script clears the tables it loads first, so it is safe to run
repeatedly while developing. It creates the tables (via the normal app
factory) if they do not exist yet.

Default database: backend/instance/sentinel.db (see config.py / DATABASE_URL).
"""
import argparse
import csv
import sys
from datetime import date, datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app, db  # noqa: E402
from app.models import (  # noqa: E402
    Alert,
    Beneficiary,
    BlacklistedDestination,
    BlockedAccount,
    Decision,
    Device,
    FraudReport,
    Merchant,
    Payer,
    PaymentEvent,
    PaymentLock,
    QrVerificationSession,
    Review,
    Transaction,
)


def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _parse_date(value):
    return date.fromisoformat(value) if value else None


def _parse_datetime(value):
    return datetime.fromisoformat(value) if value else None


def _merchant_rows(dataset_dir):
    return [
        {
            "merchant_id": r["merchant_id"],
            "name": r["name"],
            "city": r["city"],
            "category": r["category"],
            "verification_status": r["verification_status"],
            "hmac_key": r["hmac_key"] or None,
        }
        for r in _read_csv(Path(dataset_dir) / "merchants.csv")
    ]


def _beneficiary_rows(dataset_dir):
    return [
        {
            "beneficiary_id": r["beneficiary_id"],
            "merchant_id": r["merchant_id"],
            "status": r["status"],
            "active_from": _parse_date(r["active_from"]),
        }
        for r in _read_csv(Path(dataset_dir) / "beneficiaries.csv")
    ]


def _blacklist_rows(dataset_dir):
    return [
        {
            "beneficiary_id": r["beneficiary_id"],
            "reason": r["reason"],
            "status": r["status"],
            "flagged_at": _parse_date(r["flagged_at"]),
        }
        for r in _read_csv(Path(dataset_dir) / "blacklisted_destinations.csv")
    ]


def _payer_rows(dataset_dir):
    return [
        {
            "payer_id": r["payer_id"],
            "name": r["name"],
            "home_city": r["home_city"],
            "latitude": float(r["latitude"]),
            "longitude": float(r["longitude"]),
            "account_created_at": _parse_date(r["account_created_at"]),
            "status": r["status"],
        }
        for r in _read_csv(Path(dataset_dir) / "payers.csv")
    ]


def _device_rows(dataset_dir):
    return [
        {
            "device_id": r["device_id"],
            "payer_id": r["payer_id"],
            "device_type": r["device_type"],
            "label": r["label"] or None,
            "first_seen_at": _parse_datetime(r["first_seen_at"]),
        }
        for r in _read_csv(Path(dataset_dir) / "devices.csv")
    ]


def _transaction_rows(dataset_dir):
    return [
        {
            "transaction_id": r["transaction_id"],
            "payer_id": r["payer_id"],
            "merchant_id": r["merchant_id"],
            "beneficiary_id": r["beneficiary_id"],
            "qr_destination": r["qr_destination"],
            "amount_dzd": int(r["amount_dzd"]),
            "timestamp": _parse_datetime(r["timestamp"]),
            "device_id": r["device_id"] or None,
            "city": r["city"],
            "latitude": float(r["lat"]),
            "longitude": float(r["lon"]),
            "merchant_verification_status": r["merchant_verification_status"],
            "merchant_category": r["merchant_category"],
            "payer_account_age_days": int(r["payer_account_age_days"]),
            "is_fraud": r["is_fraud"] in ("1", "true", "True"),
            "fraud_type": r["fraud_type"] or None,
        }
        for r in _read_csv(Path(dataset_dir) / "transactions.csv")
    ]


# Delete order matters because of foreign keys (children before parents).
_CLEAR_ORDER = [
    FraudReport,
    BlockedAccount,
    PaymentEvent,
    PaymentLock,
    Review,
    Alert,
    Decision,
    Transaction,
    QrVerificationSession,
    BlacklistedDestination,
    Beneficiary,
    Device,
    Payer,
    Merchant,
]


def load_dataset(dataset_dir, include_transactions=False):
    """Clear the demo tables and reload them from the CSV files in `dataset_dir`.

    Must be called inside a Flask app context. Returns a dict of row counts.
    """
    dataset_dir = Path(dataset_dir)
    for model in _CLEAR_ORDER:
        db.session.query(model).delete()

    db.session.bulk_insert_mappings(Merchant, _merchant_rows(dataset_dir))
    db.session.bulk_insert_mappings(Beneficiary, _beneficiary_rows(dataset_dir))
    db.session.bulk_insert_mappings(BlacklistedDestination, _blacklist_rows(dataset_dir))
    db.session.bulk_insert_mappings(Payer, _payer_rows(dataset_dir))
    db.session.bulk_insert_mappings(Device, _device_rows(dataset_dir))

    counts = {
        "merchants": Merchant.query.count(),
        "beneficiaries": Beneficiary.query.count(),
        "blacklisted": BlacklistedDestination.query.count(),
        "payers": Payer.query.count(),
        "devices": Device.query.count(),
        "transactions": 0,
    }
    if include_transactions:
        db.session.bulk_insert_mappings(Transaction, _transaction_rows(dataset_dir))
        counts["transactions"] = Transaction.query.count()

    db.session.commit()
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--dataset-dir",
        default=str(BACKEND_DIR / "dataset"),
        help="folder with the generated CSVs (default: backend/dataset)",
    )
    parser.add_argument(
        "--with-transactions",
        action="store_true",
        help="also load transactions.csv (60,000 rows) into the database",
    )
    args = parser.parse_args(argv)

    app = create_app()  # normal config; creates tables if needed
    with app.app_context():
        counts = load_dataset(args.dataset_dir, args.with_transactions)

    print(f"Database seeded from {args.dataset_dir}:")
    for name, count in counts.items():
        print(f"  {name:<14} {count:,}")
    print("All data is synthetic demo data.")


if __name__ == "__main__":
    main()
