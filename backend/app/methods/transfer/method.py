"""Everything about a payment that is specific to account transfers."""
import csv
from collections import Counter, defaultdict
from datetime import datetime
from functools import partial
from pathlib import Path
from statistics import median

from scripts import seed_db

from ...core.inputs import PaymentError, text
from .rules import Directory, apply_rules, check

CATEGORY = "transfer"  # what FeatureBuilder groups usual amounts by


def read_accounts(dataset_dir):
    with open(Path(dataset_dir) / "transfer_accounts.csv", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def read_history(dataset_dir):
    with open(Path(dataset_dir) / "transfers.csv", newline="", encoding="utf-8") as fh:
        return [{**r,
                 "amount_dzd": int(r["amount_dzd"]),
                 "timestamp": datetime.fromisoformat(r["timestamp"]),
                 "payer_account_age_days": int(r["payer_account_age_days"]),
                 "merchant_category": CATEGORY,
                 "is_fraud": r["is_fraud"] == "1"}
                for r in csv.DictReader(fh)]


def read_phone_end(data):
    """Optional: the last 4 digits of the recipient's phone number, as the sender knows them."""
    value = text(data, "recipient_phone_end", 4, required=False)
    if value is not None and not (len(value) == 4 and value.isascii() and value.isdigit()):
        raise PaymentError("'recipient_phone_end' must be 4 digits.")
    return value


class TransferMethod:
    name = "transfer"

    def __init__(self, dataset_dir):
        self._accounts = read_accounts(dataset_dir)
        self.history = read_history(dataset_dir)
        self.directory = Directory(self._accounts, seed_db._blacklist_rows(dataset_dir))
        self.rules = partial(apply_rules, directory=self.directory)

    def block(self, account_id):
        self.directory.block(account_id)

    def options(self):
        """Demo choices for the form: the accounts and each customer's usual recipients."""
        paid, amounts = defaultdict(Counter), defaultdict(list)
        for row in self.history:
            if not row["is_fraud"]:  # fraud never becomes a suggested recipient
                paid[row["payer_id"]][row["beneficiary_id"]] += 1
                amounts[row["payer_id"]].append(row["amount_dzd"])
        return {
            "accounts": [{"id": a["account_id"], "name": a["holder_name"]} for a in self._accounts],
            "known": {k: list(v) for k, v in paid.items()},  # no need to confirm these
            "contacts": {k: [account for account, _ in v.most_common(3)] for k, v in paid.items()},
            "usual": {k: round(median(v), -2) for k, v in amounts.items()},
        }

    def find_payee(self, data):
        return None  # the recipient is checked by the rules, not refused at input

    def destination(self, data, payee):
        """Who receives the money, as stored on the payment."""
        return {"merchant_id": None,
                "beneficiary_id": text(data, "beneficiary_id", 24),
                "recipient_name": text(data, "recipient_name", 120),
                "recipient_phone_end": read_phone_end(data),  # checked, not saved
                "qr_destination": None,
                "merchant_verification_status": None,
                "merchant_category": CATEGORY}

    def extra_hits(self, tx):
        return []

    def check(self, data):
        if not isinstance(data, dict):
            raise PaymentError("Send a JSON object.")
        return check(text(data, "beneficiary_id", 24), text(data, "recipient_name", 120),
                     self.directory, datetime.now().date(), read_phone_end(data))
