"""Everything about a payment that is specific to QR."""
from datetime import datetime, timedelta
from functools import partial

from config import Config
from scripts import seed_db

from ...core.inputs import MAX_AMOUNT_DZD, PaymentError, text
from ...core.rules import REVIEW, RuleHit
from . import code
from .rules import Registry, apply_rules

# How long a failed QR scan stops the same customer paying that account unchecked.
FAILED_SCAN_MEMORY = timedelta(minutes=10)


class QrMethod:
    name = "qr"

    def __init__(self, dataset_dir):
        self.merchants = {m["merchant_id"]: m for m in seed_db._merchant_rows(dataset_dir)}
        self._beneficiaries = seed_db._beneficiary_rows(dataset_dir)
        self.registry = Registry(self._beneficiaries, seed_db._blacklist_rows(dataset_dir))
        self.rules = partial(apply_rules, registry=self.registry)
        # (payer, merchant, account) -> time of a scan that showed Danger. In memory only.
        self._failed_scans = {}

    def block(self, account_id):
        self.registry.block(account_id)

    def options(self):
        """Who can be paid, for the payment form."""
        accounts = {}
        for b in self._beneficiaries:
            if b["status"] == "active":
                accounts.setdefault(b["merchant_id"], []).append(b["beneficiary_id"])
        return {"merchants": [{"id": k, "name": m["name"], "city": m["city"],
                               "accounts": accounts.get(k, [])} for k, m in self.merchants.items()]}

    def find_payee(self, data):
        merchant = self.merchants.get(text(data, "merchant_id", 20))
        if merchant is None:
            raise PaymentError("Unknown 'merchant_id'.")
        return merchant

    def destination(self, data, merchant):
        """Who receives the money, as stored on the payment."""
        beneficiary = text(data, "beneficiary_id", 24)
        return {"merchant_id": merchant["merchant_id"],
                "beneficiary_id": beneficiary,
                "qr_destination": beneficiary,
                "merchant_verification_status": merchant["verification_status"],
                "merchant_category": merchant["category"]}

    def extra_hits(self, tx):
        """Warnings from outside the payment itself: a recent failed scan."""
        key = (tx["payer_id"], tx["merchant_id"], tx["beneficiary_id"])
        scanned = self._failed_scans.get(key)
        if scanned is None or datetime.now() - scanned > FAILED_SCAN_MEMORY:
            return []
        return [RuleHit("failed_qr_scan", REVIEW,
                        "The QR code this customer scanned failed the safety check.")]

    def read_code(self, filename, image_bytes, customer_city=None, payer_id=None):
        """Turn a QR picture into payment form fields, with a genuineness check."""
        allowed = Config.ALLOWED_IMAGE_EXTENSIONS
        if filename.rsplit(".", 1)[-1].lower() not in allowed:
            raise PaymentError(f"Use an image file: {', '.join(sorted(allowed))}.")
        try:
            payment = code.parse_payload(code.read_text(image_bytes), MAX_AMOUNT_DZD)
        except code.QrError as error:
            raise PaymentError(str(error)) from None
        merchant = self.merchants.get(payment["merchant_id"])
        if merchant is None:
            raise PaymentError("The QR code names a merchant that is not in the registry.")
        result = code.check(payment, payment.pop("sig", None), merchant, self.registry,
                            customer_city, datetime.now().date())
        if payer_id:
            key = (payer_id, payment["merchant_id"], payment["beneficiary_id"])
            if result["level"] == "danger":
                self._failed_scans[key] = datetime.now()
            else:
                self._failed_scans.pop(key, None)  # a later good scan clears it
        return {**payment, "check": result}
