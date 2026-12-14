"""Live payment assessment, analyst decisions and the decision log.

Payer history = the synthetic CSV history plus live payments saved in the database.
Payments must arrive in time order, because features only look backwards.
"""
import json
import threading
import uuid
from datetime import datetime, timedelta

import joblib

from config import Config
from scripts import seed_db
from scripts.registry_data import CITIES

from .. import db
from ..fraud_detection.engine import Detector
from ..fraud_detection.features import FeatureBuilder
from ..fraud_detection.rules import APPROVE, BLOCK, REVIEW, Registry, RuleHit
from ..qr_security import qr
from ..models import Decision, Review, Transaction

CITY_COORDS = {name: (lat, lon) for name, lat, lon, _ in CITIES}
MAX_AMOUNT_DZD = 5_000_000
# How long a failed QR scan stops the same customer paying that account unchecked.
FAILED_SCAN_MEMORY = timedelta(minutes=10)
ALLOWED_IMAGE_EXTENSIONS = Config.ALLOWED_IMAGE_EXTENSIONS

STATUS_FOR_DECISION = {APPROVE: "APPROVED", REVIEW: "HELD_FOR_REVIEW", BLOCK: "BLOCKED"}
STATUS_FOR_VERDICT = {
    "CONFIRMED_FRAUD": "CONFIRMED_FRAUD",
    "LEGITIMATE": "CLEARED_LEGITIMATE",
    "ESCALATED": "ESCALATED",
}
OPEN_STATUSES = ("HELD_FOR_REVIEW", "ESCALATED")
FINAL_STATUSES = ("CONFIRMED_FRAUD", "CLEARED_LEGITIMATE")


class PaymentError(ValueError):
    """A request the client can fix."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _text(data, name, max_length, required=True):
    value = data.get(name)
    if value in (None, "") and not required:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise PaymentError(f"'{name}' must be text of 1 to {max_length} characters.")
    return value.strip()


class RiskService:
    def __init__(self, dataset_dir, model_dir, review_at=None, block_at=None):
        bundle = joblib.load(model_dir / "fraud_model.joblib")
        self.payers = {p["payer_id"]: p for p in seed_db._payer_rows(dataset_dir)}
        self.merchants = {m["merchant_id"]: m for m in seed_db._merchant_rows(dataset_dir)}
        registry = Registry(seed_db._beneficiary_rows(dataset_dir),
                            seed_db._blacklist_rows(dataset_dir))
        builder = FeatureBuilder({k: p["home_city"] for k, p in self.payers.items()})
        self.model_name = bundle["model_name"]
        self.test_results = bundle.get("test")
        self.curve = bundle.get("curve")
        self._beneficiaries = seed_db._beneficiary_rows(dataset_dir)
        self._devices = seed_db._device_rows(dataset_dir)
        review_at = bundle["review_at"] if review_at is None else review_at
        block_at = bundle["block_at"] if block_at is None else block_at
        if not 0 <= review_at <= block_at:
            raise ValueError("Thresholds must satisfy 0 <= review <= block.")
        self.detector = Detector(bundle["model"], builder, registry, review_at, block_at)
        self._lock = threading.Lock()
        # (payer, merchant, account) -> time of a scan that showed Danger. In memory only.
        self._failed_scans = {}

        history = seed_db._transaction_rows(dataset_dir)
        live = Transaction.query.join(Decision).all()
        history += [self._history_row(t) for t in live]
        history.sort(key=lambda r: r["timestamp"])
        for row in history:
            builder.add(row)
        self.latest = history[-1]["timestamp"] if history else datetime.min

    def options(self):
        """Choices for the payment form."""
        devices, accounts = {}, {}
        for d in self._devices:
            devices.setdefault(d["payer_id"], []).append(d["device_id"])
        for b in self._beneficiaries:
            if b["status"] == "active":
                accounts.setdefault(b["merchant_id"], []).append(b["beneficiary_id"])
        return {
            "payers": [{"id": k, "name": p["name"], "city": p["home_city"],
                        "devices": devices.get(k, [])} for k, p in self.payers.items()],
            "merchants": [{"id": k, "name": m["name"], "city": m["city"],
                           "accounts": accounts.get(k, [])} for k, m in self.merchants.items()],
            "cities": sorted(CITY_COORDS),
        }

    def read_qr(self, filename, image_bytes, customer_city=None, payer_id=None):
        """Turn a QR picture into payment form fields, with a genuineness check."""
        if customer_city and customer_city not in CITY_COORDS:
            raise PaymentError("Unknown city.")
        if payer_id and payer_id not in self.payers:
            raise PaymentError("Unknown 'payer_id'.")
        if filename.rsplit(".", 1)[-1].lower() not in ALLOWED_IMAGE_EXTENSIONS:
            raise PaymentError(
                f"Use an image file: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}.")
        try:
            payment = qr.parse_payload(qr.read_text(image_bytes), MAX_AMOUNT_DZD)
        except qr.QrError as error:
            raise PaymentError(str(error)) from None
        merchant = self.merchants.get(payment["merchant_id"])
        if merchant is None:
            raise PaymentError("The QR code names a merchant that is not in the registry.")
        result = qr.check(payment, payment.pop("sig", None), merchant, self.detector.registry,
                          customer_city, datetime.now().date())
        if payer_id:
            key = (payer_id, payment["merchant_id"], payment["beneficiary_id"])
            if result["level"] == "danger":
                self._failed_scans[key] = datetime.now()
            else:
                self._failed_scans.pop(key, None)  # a later good scan clears it
        return {**payment, "check": result}

    def evaluation(self):
        if self.test_results is None or self.curve is None:
            raise PaymentError("No saved test results. Run scripts/train_model.py again.", 503)
        return {"model": self.model_name, "review_at": self.detector.review_at,
                "block_at": self.detector.block_at, "curve": self.curve, **self.test_results}

    @staticmethod
    def _history_row(t):
        return {name: getattr(t, name) for name in (
            "payer_id", "merchant_id", "beneficiary_id", "amount_dzd", "timestamp",
            "device_id", "city", "merchant_category", "payer_account_age_days")}

    def _parse(self, data):
        if not isinstance(data, dict):
            raise PaymentError("Send a JSON object.")
        payer = self.payers.get(_text(data, "payer_id", 20))
        if payer is None:
            raise PaymentError("Unknown 'payer_id'.")
        merchant = self.merchants.get(_text(data, "merchant_id", 20))
        if merchant is None:
            raise PaymentError("Unknown 'merchant_id'.")
        amount = data.get("amount_dzd")
        if type(amount) is not int or not 0 < amount <= MAX_AMOUNT_DZD:
            raise PaymentError(f"'amount_dzd' must be a whole number from 1 to {MAX_AMOUNT_DZD}.")
        city = _text(data, "city", 60)
        if city not in CITY_COORDS:
            raise PaymentError(f"'city' must be one of: {', '.join(sorted(CITY_COORDS))}.")

        raw_time = _text(data, "timestamp", 40, required=False)
        if raw_time is None:
            when = max(datetime.now().replace(microsecond=0), self.latest)
        else:
            try:
                when = datetime.fromisoformat(raw_time)
            except ValueError:
                raise PaymentError("'timestamp' must look like 2026-12-14T15:30:00.") from None
            if when.tzinfo is not None:
                raise PaymentError("Send 'timestamp' as local time, without a timezone.")
            if when < self.latest:
                raise PaymentError(
                    f"'timestamp' cannot be earlier than the last payment ({self.latest.isoformat()}).")

        beneficiary = _text(data, "beneficiary_id", 24)
        return {
            "transaction_id": f"LIVE-{uuid.uuid4().hex[:16]}",
            "payer_id": payer["payer_id"],
            "merchant_id": merchant["merchant_id"],
            "beneficiary_id": beneficiary,
            "qr_destination": beneficiary,
            "amount_dzd": amount,
            "timestamp": when,
            "device_id": _text(data, "device_id", 20),
            "city": city,
            "latitude": CITY_COORDS[city][0],
            "longitude": CITY_COORDS[city][1],
            "merchant_verification_status": merchant["verification_status"],
            "merchant_category": merchant["category"],
            "payer_account_age_days": max(0, (when.date() - payer["account_created_at"]).days),
        }

    def _scan_hits(self, tx):
        key = (tx["payer_id"], tx["merchant_id"], tx["beneficiary_id"])
        scanned = self._failed_scans.get(key)
        if scanned is None or datetime.now() - scanned > FAILED_SCAN_MEMORY:
            return []
        return [RuleHit("failed_qr_scan", REVIEW,
                        "The QR code this customer scanned failed the safety check.")]

    def submit(self, data):
        with self._lock:
            tx = self._parse(data)
            result = self.detector.assess(tx, remember=False, extra_hits=self._scan_hits(tx))
            # `is_fraud` keeps its default: a live payment has no ground truth.
            transaction = Transaction(**tx)
            decision = Decision(
                transaction=transaction,
                decision=result["decision"],
                status=STATUS_FOR_DECISION[result["decision"]],
                ml_score=result["score"],
                risk_score=round(result["score"] * 100),
                explanation=json.dumps(result["reasons"]),
                created_at=datetime.now(),
            )
            db.session.add_all([transaction, decision])
            db.session.commit()
            # Only remember the payment once it is safely saved.
            self.detector.builder.add(tx)
            self.latest = tx["timestamp"]
            return serialise(decision)

    def review(self, transaction_id, data):
        if not isinstance(data, dict):
            raise PaymentError("Send a JSON object.")
        analyst = _text(data, "analyst_id", 60)
        verdict = _text(data, "verdict", 30)
        if verdict not in STATUS_FOR_VERDICT:
            raise PaymentError(f"'verdict' must be one of: {', '.join(STATUS_FOR_VERDICT)}.")
        note = _text(data, "note", 500, required=False)
        with self._lock:
            decision = Decision.query.filter_by(transaction_id=transaction_id).first()
            if decision is None:
                raise PaymentError("No decision for this transaction.", 404)
            if decision.decision == APPROVE:
                raise PaymentError("This payment was not flagged.", 409)
            if decision.status in FINAL_STATUSES:
                raise PaymentError("This case is already closed.", 409)
            db.session.add(Review(transaction_id=transaction_id, analyst_id=analyst,
                                  verdict=verdict, note=note, created_at=datetime.now()))
            decision.status = STATUS_FOR_VERDICT[verdict]
            db.session.commit()
            return serialise(decision)


def serialise(decision):
    t = decision.transaction
    return {
        "transaction_id": t.transaction_id,
        "decision": decision.decision,
        "status": decision.status,
        "score": round(decision.ml_score, 3),
        "reasons": json.loads(decision.explanation or "[]"),
        "payer_id": t.payer_id,
        "merchant_id": t.merchant_id,
        "beneficiary_id": t.beneficiary_id,
        "amount_dzd": t.amount_dzd,
        "device_id": t.device_id,
        "city": t.city,
        "timestamp": t.timestamp.isoformat(),
        "decided_at": decision.created_at.isoformat(timespec="seconds"),
    }


def payments():
    rows = Decision.query.order_by(Decision.created_at.desc()).all()
    return [serialise(d) for d in rows]


def review_queue():
    """Open cases, plus blocked payments so a wrongly blocked customer can be cleared."""
    rows = (Decision.query.filter(Decision.status.in_(OPEN_STATUSES + ("BLOCKED",)))
            .order_by(Decision.created_at).all())
    return [serialise(d) for d in rows]


def decision_log():
    """Every system decision and analyst action, oldest first."""
    events = [{
        "time": d.created_at, "actor": "system", "action": d.decision,
        "transaction_id": d.transaction_id, "note": None,
    } for d in Decision.query.all()]
    events += [{
        "time": r.created_at, "actor": r.analyst_id, "action": r.verdict,
        "transaction_id": r.transaction_id, "note": r.note,
    } for r in Review.query.all()]
    events.sort(key=lambda e: e["time"])
    return [{**e, "time": e["time"].isoformat(timespec="seconds")} for e in events]


def summary():
    decisions = Decision.query.all()
    by_decision = {k: sum(d.decision == k for d in decisions) for k in STATUS_FOR_DECISION}
    by_status = lambda status: sum(d.status == status for d in decisions)
    return {
        "data_label": "Synthetic demo data. Analyst actions are demo entries, not real investigations.",
        "payments": len(decisions),
        "decisions": by_decision,
        "flagged_by_system": by_decision[REVIEW] + by_decision[BLOCK],
        "awaiting_review": by_status("HELD_FOR_REVIEW"),
        "analyst_confirmed_fraud": by_status("CONFIRMED_FRAUD"),
        "analyst_cleared_legitimate": by_status("CLEARED_LEGITIMATE"),
        "analyst_escalated": by_status("ESCALATED"),
    }
