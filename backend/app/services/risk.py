"""Live payment assessment, analyst decisions and the decision log.

Payer history = the synthetic CSV history plus live payments saved in the database.
Payments must arrive in time order, because features only look backwards.
"""
import hashlib
import json
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime

import joblib

from scripts import seed_db
from scripts.registry_data import CITIES

from .. import db
from ..core.engine import Detector
from ..core.features import FeatureBuilder
from ..core.inputs import MAX_AMOUNT_DZD, PaymentError
from ..core.inputs import text as _text
from ..core.rules import APPROVE, BLOCK, REVIEW
from ..methods.qr.method import QrMethod
from ..methods.transfer.method import TransferMethod
from ..models import (BlockedAccount, Decision, Device, FraudReport, PaymentEvent, PaymentLock,
                      Review, Transaction)
from ..payment_security import lock as payment_lock
from ..payment_security import processor
from ..payment_security.reconcile import reconcile

CITY_COORDS = {name: (lat, lon) for name, lat, lon, _ in CITIES}

STATUS_FOR_DECISION = {APPROVE: "APPROVED", REVIEW: "HELD_FOR_REVIEW", BLOCK: "BLOCKED"}
STATUS_FOR_VERDICT = {
    "CONFIRMED_FRAUD": "CONFIRMED_FRAUD",
    "LEGITIMATE": "CLEARED_LEGITIMATE",
    "ESCALATED": "ESCALATED",
}
# REPORTED: a customer says something is wrong with a payment that had gone through.
OPEN_STATUSES = ("HELD_FOR_REVIEW", "ESCALATED", "REPORTED")
REPORT_REASONS = {
    "wrong_recipient": "The money went to the wrong shop or person",
    "not_me": "I did not make this payment",
    "not_received": "What I paid for never arrived",
}
FINAL_STATUSES = ("CONFIRMED_FRAUD", "CLEARED_LEGITIMATE")


@dataclass
class Channel:
    """One payment method with its own model, thresholds and history."""

    method: object
    detector: Detector
    latest: datetime
    test_results: dict
    curve: dict
    model_name: str


class RiskService:
    def __init__(self, dataset_dir, model_dir, secret_key, review_at=None, block_at=None):
        self._secret_key = secret_key
        self.payers = {p["payer_id"]: p for p in seed_db._payer_rows(dataset_dir)}
        # Shop details for reports. The signing keys are left out on purpose.
        self.merchants = {m["merchant_id"]: {k: v for k, v in m.items() if k != "hmac_key"}
                          for m in seed_db._merchant_rows(dataset_dir)}
        self._devices = seed_db._device_rows(dataset_dir)
        self._lock = threading.Lock()
        live = Transaction.query.join(Decision).all()
        self.channels = {"qr": self._channel(
            QrMethod(dataset_dir), model_dir / "fraud_model.joblib",
            seed_db._transaction_rows(dataset_dir), live, review_at, block_at)}
        # Transfers are optional: QR keeps working if their data or model is missing.
        try:
            transfer = TransferMethod(dataset_dir)
            self.channels["transfer"] = self._channel(
                transfer, model_dir / "transfer_model.joblib", transfer.history, live)
        except FileNotFoundError:
            pass
        self.qr = self.channels["qr"].method
        for blocked in BlockedAccount.query.all():
            self._block(blocked.account_id)

    def _block(self, account_id):
        for channel in self.channels.values():
            channel.method.block(account_id)

    def _channel(self, method, model_path, history, live, review_at=None, block_at=None):
        bundle = joblib.load(model_path)
        review_at = bundle["review_at"] if review_at is None else review_at
        block_at = bundle["block_at"] if block_at is None else block_at
        if not 0 <= review_at <= block_at:
            raise ValueError("Thresholds must satisfy 0 <= review <= block.")
        builder = FeatureBuilder(
            {k: p["home_city"] for k, p in self.payers.items()},
            device_owners={d["device_id"]: d["payer_id"] for d in self._devices},
            home_coords={k: (p["latitude"], p["longitude"]) for k, p in self.payers.items()})
        history = history + [self._history_row(t) for t in live if t.method == method.name]
        history.sort(key=lambda r: r["timestamp"])
        for row in history:
            builder.add(row)
        return Channel(
            method, Detector(bundle["model"], builder, method.rules, review_at, block_at,
                     bundle.get("features")),
            history[-1]["timestamp"] if history else datetime.min,
            bundle.get("test"), bundle.get("curve"), bundle["model_name"])

    def channel(self, name):
        if name == "transfer" and name not in self.channels:
            raise PaymentError(
                "Transfer data or model missing. Run scripts/generate_transfers.py, then "
                "scripts/train_transfers.py.", 503)
        if not isinstance(name, str) or name not in self.channels:
            raise PaymentError("'method' must be 'qr' or 'transfer'.")
        return self.channels[name]

    def check_transfer(self, data):
        return self.channel("transfer").method.check(data)

    def options(self):
        """Choices for the payment form."""
        devices = {}
        for d in self._devices:
            devices.setdefault(d["payer_id"], []).append(d["device_id"])
        choices = {
            "payers": [{"id": k, "name": p["name"], "city": p["home_city"],
                        "devices": devices.get(k, [])} for k, p in self.payers.items()],
            **self.qr.options(),
            "cities": sorted(CITY_COORDS),
        }
        if "transfer" in self.channels:
            choices["transfer"] = self.channels["transfer"].method.options()
        return choices

    def read_qr(self, filename, image_bytes, customer_city=None, payer_id=None):
        """Check who is asking, then let the QR module read the picture."""
        if customer_city and customer_city not in CITY_COORDS:
            raise PaymentError("Unknown city.")
        if payer_id and payer_id not in self.payers:
            raise PaymentError("Unknown 'payer_id'.")
        return self.qr.read_code(filename, image_bytes, customer_city, payer_id)

    def evaluation(self, name="qr"):
        channel = self.channel(name)
        if channel.test_results is None or channel.curve is None:
            raise PaymentError("No saved test results. Train the model again.", 503)
        return {"method": name, "model": channel.model_name,
                "review_at": channel.detector.review_at, "block_at": channel.detector.block_at,
                "curve": channel.curve, **channel.test_results}

    def case_report(self, transaction_id):
        decision = Decision.query.filter_by(transaction_id=transaction_id).first()
        thresholds = None
        if decision is not None:
            detector = self.channel(decision.transaction.method).detector
            thresholds = {"review_at": detector.review_at, "block_at": detector.block_at}
        return build_case_report(transaction_id, thresholds, self.payers, self.merchants)

    @staticmethod
    def _history_row(t):
        return {name: getattr(t, name) for name in (
            "payer_id", "merchant_id", "beneficiary_id", "amount_dzd", "timestamp",
            "device_id", "city", "merchant_category", "payer_account_age_days", "recipient_name")}

    def _parse(self, data):
        if not isinstance(data, dict):
            raise PaymentError("Send a JSON object.")
        channel = self.channel(data.get("method", "qr"))
        payer = self.payers.get(_text(data, "payer_id", 20))
        if payer is None:
            raise PaymentError("Unknown 'payer_id'.")
        payee = channel.method.find_payee(data)
        amount = data.get("amount_dzd")
        if type(amount) is not int or not 0 < amount <= MAX_AMOUNT_DZD:
            raise PaymentError(f"'amount_dzd' must be a whole number from 1 to {MAX_AMOUNT_DZD}.")
        city = _text(data, "city", 60)
        if city not in CITY_COORDS:
            raise PaymentError(f"'city' must be one of: {', '.join(sorted(CITY_COORDS))}.")

        raw_time = _text(data, "timestamp", 40, required=False)
        if raw_time is None:
            when = max(datetime.now().replace(microsecond=0), channel.latest)
        else:
            try:
                when = datetime.fromisoformat(raw_time)
            except ValueError:
                raise PaymentError("'timestamp' must look like 2026-12-14T15:30:00.") from None
            if when.tzinfo is not None:
                raise PaymentError("Send 'timestamp' as local time, without a timezone.")
            if when < channel.latest:
                raise PaymentError(
                    f"'timestamp' cannot be earlier than the last payment ({channel.latest.isoformat()}).")

        destination = channel.method.destination(data, payee)
        return {
            "transaction_id": f"LIVE-{uuid.uuid4().hex[:16]}",
            "method": channel.method.name,
            "payer_id": payer["payer_id"],
            **destination,
            "amount_dzd": amount,
            "timestamp": when,
            "device_id": _text(data, "device_id", 20),
            "city": city,
            "latitude": CITY_COORDS[city][0],
            "longitude": CITY_COORDS[city][1],
            "payer_account_age_days": max(0, (when.date() - payer["account_created_at"]).days),
        }

    def submit(self, data):
        with self._lock:
            tx = self._parse(data)
            channel = self.channels[tx["method"]]
            result = channel.detector.assess(
                tx, remember=False, extra_hits=channel.method.extra_hits(tx))
            # `is_fraud` keeps its default: a live payment has no ground truth.
            transaction = Transaction(
                **{k: v for k, v in tx.items() if k != "recipient_phone_end"})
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
            if result["decision"] == APPROVE:
                self._lock_payment(transaction)
            db.session.commit()
            # Only remember the payment once it is safely saved.
            channel.detector.builder.add(tx)
            channel.latest = tx["timestamp"]
            return serialise(decision)

    def review(self, transaction_id, data):
        if not isinstance(data, dict):
            raise PaymentError("Send a JSON object.")
        analyst = _text(data, "analyst_id", 60)
        verdict = _text(data, "verdict", 30)
        if verdict not in STATUS_FOR_VERDICT:
            raise PaymentError(f"'verdict' must be one of: {', '.join(STATUS_FOR_VERDICT)}.")
        note = _text(data, "note", 500, required=False)
        block = data.get("block_account", False)
        if not isinstance(block, bool):
            raise PaymentError("'block_account' must be true or false.")
        if block and verdict != "CONFIRMED_FRAUD":
            raise PaymentError("An account can only be blocked when fraud is confirmed.")
        with self._lock:
            decision = Decision.query.filter_by(transaction_id=transaction_id).first()
            if decision is None:
                raise PaymentError("No decision for this transaction.", 404)
            if decision.decision == APPROVE and not db.session.get(FraudReport, transaction_id):
                raise PaymentError("This payment was not flagged.", 409)
            if decision.status in FINAL_STATUSES:
                raise PaymentError("This case is already closed.", 409)
            db.session.add(Review(transaction_id=transaction_id, analyst_id=analyst,
                                  verdict=verdict, note=note, created_at=datetime.now()))
            decision.status = STATUS_FOR_VERDICT[verdict]
            # A held payment the analyst clears may now be paid. A blocked one never is.
            if (verdict == "LEGITIMATE" and decision.decision == REVIEW
                    and not db.session.get(PaymentLock, transaction_id)):
                self._lock_payment(decision.transaction)
            account = decision.transaction.beneficiary_id
            if block and not db.session.get(BlockedAccount, account):
                db.session.add(BlockedAccount(
                    account_id=account, transaction_id=transaction_id, analyst_id=analyst,
                    created_at=datetime.now()))
            db.session.commit()
            if block:
                self._block(account)
            return serialise(decision)

    def report(self, transaction_id, data):
        """A customer reports a payment that was sent. An analyst then decides."""
        if not isinstance(data, dict):
            raise PaymentError("Send a JSON object.")
        payer = _text(data, "payer_id", 20)
        reason = _text(data, "reason", 30)
        if reason not in REPORT_REASONS:
            raise PaymentError(f"'reason' must be one of: {', '.join(REPORT_REASONS)}.")
        note = _text(data, "note", 500, required=False)
        with self._lock:
            decision = Decision.query.filter_by(transaction_id=transaction_id).first()
            if decision is None or decision.transaction.payer_id != payer:
                raise PaymentError("No such payment for this customer.", 404)
            locked = db.session.get(PaymentLock, transaction_id)
            if locked is None or locked.processed_at is None:
                raise PaymentError("Only a payment that was sent can be reported.", 409)
            if db.session.get(FraudReport, transaction_id):
                raise PaymentError("This payment was already reported.", 409)
            db.session.add(FraudReport(transaction_id=transaction_id, reason=reason, note=note,
                                       created_at=datetime.now()))
            decision.status = "REPORTED"
            db.session.commit()
            return serialise(decision)

    def _lock_payment(self, transaction):
        """Fix who pays, who receives and how much, at the moment of approval."""
        details = {"payer_id": transaction.payer_id,
                   "recipient_id": transaction.beneficiary_id,
                   "amount_dzd": transaction.amount_dzd}
        db.session.add(PaymentLock(
            transaction_id=transaction.transaction_id, method=transaction.method, **details,
            signature=payment_lock.sign(
                self._secret_key, transaction.transaction_id, transaction.method, details)))

    def pay(self, transaction_id, data):
        """Send an approved payment once, then check the right money arrived."""
        if not isinstance(data, dict):
            raise PaymentError("Send a JSON object.")
        request = {"payer_id": _text(data, "payer_id", 20),
                   "recipient_id": _text(data, "recipient_id", 24),
                   "amount_dzd": data.get("amount_dzd")}
        if type(request["amount_dzd"]) is not int:
            raise PaymentError("'amount_dzd' must be a whole number.")
        fault = _text(data, "simulate", 20, required=False)
        if fault not in (None, processor.UNDERPAID):
            raise PaymentError(f"'simulate' can only be '{processor.UNDERPAID}'.")
        with self._lock:
            decision = Decision.query.filter_by(transaction_id=transaction_id).first()
            if decision is None:
                raise PaymentError("No decision for this transaction.", 404)
            locked = db.session.get(PaymentLock, transaction_id)
            if locked is None:
                raise PaymentError("This payment is not approved, so it cannot be paid.", 409)
            reason = payment_lock.refusal(self._secret_key, locked, request)
            if not reason and db.session.get(BlockedAccount, locked.recipient_id):
                reason = "The receiving account was blocked after approval. Nothing was paid."
            if reason:
                _record(transaction_id, "PAYMENT_REJECTED", reason)
                db.session.commit()
                raise PaymentError(reason, 409)
            record = processor.settle(locked.recipient_id, locked.amount_dzd, fault)
            for name, value in record.items():
                setattr(locked, name, value)
            locked.processed_at = datetime.now()
            locked.outcome = reconcile(locked, record)
            _record(transaction_id, f"PAYMENT_{locked.outcome}",
                    f"Approved {locked.amount_dzd} DZD, debited {locked.debited_dzd} DZD, "
                    f"received {locked.received_dzd} DZD (simulated).")
            db.session.commit()
            return serialise(decision)


def _record(transaction_id, action, note):
    db.session.add(PaymentEvent(
        transaction_id=transaction_id, action=action, note=note, created_at=datetime.now()))


def _payment_state(locked):
    """None if the payment may not be sent; otherwise where it stands."""
    if locked is None:
        return None
    return {"status": locked.outcome or "READY", "debited_dzd": locked.debited_dzd,
            "received_dzd": locked.received_dzd}


def _report_of(transaction_id):
    report = db.session.get(FraudReport, transaction_id)
    return report and {"reason": REPORT_REASONS[report.reason], "note": report.note}


def serialise(decision):
    t = decision.transaction
    return {
        "transaction_id": t.transaction_id,
        "decision": decision.decision,
        "status": decision.status,
        "method": t.method,
        "score": round(decision.ml_score, 3),
        "reasons": json.loads(decision.explanation or "[]"),
        "payer_id": t.payer_id,
        "merchant_id": t.merchant_id,
        "beneficiary_id": t.beneficiary_id,
        "recipient_name": t.recipient_name,
        "amount_dzd": t.amount_dzd,
        "device_id": t.device_id,
        "city": t.city,
        "timestamp": t.timestamp.isoformat(),
        "decided_at": decision.created_at.isoformat(timespec="seconds"),
        "report": _report_of(t.transaction_id),
        "account_blocked": db.session.get(BlockedAccount, t.beneficiary_id) is not None,
        "payment": _payment_state(db.session.get(PaymentLock, t.transaction_id)),
    }


def payments():
    rows = Decision.query.order_by(Decision.created_at.desc()).all()
    return [serialise(d) for d in rows]


def review_queue():
    """Open cases, plus blocked payments so a wrongly blocked customer can be cleared."""
    rows = (Decision.query.filter(Decision.status.in_(OPEN_STATUSES + ("BLOCKED",)))
            .order_by(Decision.created_at).all())
    return [serialise(d) for d in rows]


def case_for_assistant(transaction_id):
    """The case an analyst asks about. Only flagged or reported payments qualify."""
    decision = Decision.query.filter_by(transaction_id=transaction_id).first()
    if decision is None:
        raise PaymentError("No decision for this transaction.", 404)
    case = serialise(decision)
    if case["decision"] == APPROVE and not case["report"]:
        raise PaymentError("This payment was not flagged.", 409)
    return case


def record_assistant_use(transaction_id, note):
    _record(transaction_id, "AI_ASSIST", note)
    db.session.commit()


def decision_log(transaction_id=None):
    """Every system decision and analyst action, oldest first. One payment's, if given."""
    only = (lambda q: q.filter_by(transaction_id=transaction_id)) if transaction_id else (lambda q: q)
    events = [{
        "time": d.created_at, "actor": "system", "action": d.decision,
        "transaction_id": d.transaction_id, "note": None,
    } for d in only(Decision.query).all()]
    events += [{
        "time": r.created_at, "actor": r.analyst_id, "action": r.verdict,
        "transaction_id": r.transaction_id, "note": r.note,
    } for r in only(Review.query).all()]
    events += [{
        "time": p.created_at,
        "actor": "case assistant" if p.action == "AI_ASSIST" else "payment security",
        "action": p.action,
        "transaction_id": p.transaction_id, "note": p.note,
    } for p in only(PaymentEvent.query).order_by(PaymentEvent.event_id).all()]
    events += [{
        "time": r.created_at, "actor": "customer", "action": "REPORTED",
        "transaction_id": r.transaction_id,
        "note": ". ".join(filter(None, (REPORT_REASONS[r.reason], r.note))),
    } for r in only(FraudReport.query).all()]
    events += [{
        "time": b.created_at, "actor": b.analyst_id, "action": "ACCOUNT_BLOCKED",
        "transaction_id": b.transaction_id, "note": b.account_id,
    } for b in only(BlockedAccount.query).all()]
    events.sort(key=lambda e: e["time"])
    return [{**e, "time": e["time"].isoformat(timespec="seconds")} for e in events]


# The signals analysts see in a case, matched on the text of the reasons.
SIGNALS = [
    ("Model score", "fraud model scored"),
    ("New device", "new for this payer"),
    ("Quick payments", "within 10 minutes"),
    ("Many payers, one account", "different payers"),
    ("Account not registered", "not registered"),
    ("Failed QR check", "safety check"),
    ("Name or phone mismatch", "does not match the account holder"),
    ("Blacklisted account", "blacklist"),
]


def _rate(part, whole):
    return round(part / whole, 4) if whole else None


REPORT_NOTES = [
    "Synthetic demo data. No real customer, account or payment is described here.",
    "A flag is a system decision, not confirmed fraud. Only an analyst verdict in the timeline "
    "records a human decision.",
    "Assistant (AI) drafts are not part of this report. Their use appears in the timeline only.",
    "This report contains personal and account details. Share it only with people who need it.",
    "The fingerprint shows whether this file changed after it was made. It does not prove who "
    "made it. The log is kept by the same server, so it is not tamper-proof evidence.",
]


def build_case_report(transaction_id, thresholds=None, payers=None, merchants=None):
    """Everything the system knows about one payment, with a fingerprint over the contents."""
    decision = Decision.query.filter_by(transaction_id=transaction_id).first()
    if decision is None:
        raise PaymentError("No decision for this transaction.", 404)
    t = decision.transaction
    payer = (payers or {}).get(t.payer_id)
    merchant = (merchants or {}).get(t.merchant_id)
    device = db.session.get(Device, t.device_id) if t.device_id else None
    session = decision.qr_session
    block = db.session.get(BlockedAccount, t.beneficiary_id)
    case = serialise(decision)
    body = {
        "report_version": 1,
        "report_id": f"CR-{transaction_id}",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "data_label": "Synthetic demo data. Not evidence from a real investigation.",
        "payment": {
            "transaction_id": transaction_id, "method": t.method, "amount_dzd": t.amount_dzd,
            "timestamp": t.timestamp.isoformat(), "city": t.city,
            "beneficiary_account": t.beneficiary_id, "recipient_name_typed": t.recipient_name,
            "payer": payer and {"id": payer["payer_id"], "name": payer["name"],
                                "home_city": payer["home_city"], "status": payer["status"],
                                "account_created": payer["account_created_at"].isoformat()},
            "merchant": merchant and {"id": merchant["merchant_id"], "name": merchant["name"],
                                      "city": merchant["city"], "category": merchant["category"],
                                      "verification_status": merchant["verification_status"]},
            "device": device and {"id": device.device_id, "type": device.device_type},
        },
        "decision": {
            "decision": decision.decision, "status": decision.status, "score": case["score"],
            "thresholds": thresholds, "reasons": case["reasons"], "decided_at": case["decided_at"],
        },
        "qr_check": session and {
            "verdict": session.verdict, "format_valid": session.format_valid,
            "signature_valid": session.signature_valid, "read_from": session.decode_source,
            "qr_text": session.qr_text,
        },
        "customer_report": case["report"],
        "analyst_reviews": [{"analyst": r.analyst_id, "verdict": r.verdict, "note": r.note,
                             "time": r.created_at.isoformat(timespec="seconds")}
                            for r in Review.query.filter_by(transaction_id=transaction_id)
                            .order_by(Review.created_at).all()],
        "account_block": block and {"account": block.account_id, "analyst": block.analyst_id,
                                    "time": block.created_at.isoformat(timespec="seconds")},
        "payment_outcome": case["payment"],
        "timeline": decision_log(transaction_id),
        "notes": REPORT_NOTES,
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    body["fingerprint"] = {
        "algorithm": "SHA-256",
        "covers": "every other field of this report, as JSON with sorted keys and no spaces",
        "value": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }
    return body


# When the numbers are firm enough to recommend something (see actions() below).
MIN_DECIDED_ALL = 10
MIN_DECIDED_GROUP = 5
WRONG_FLAG_SHARE = 0.6    # most decided flags were honest customers: retune
RIGHT_FLAG_SHARE = 0.8    # nearly all decided flags were fraud: keep
SLOW_CASE_MINUTES = 30


def _group(flagged, key):
    """Flags, decisions and wrong flags per value of key (a city, a payment method)."""
    groups = {}
    for d in flagged:
        groups.setdefault(key(d), []).append(d)
    rows = []
    for name, items in groups.items():
        decided = sum(d.status in ("CONFIRMED_FRAUD", "CLEARED_LEGITIMATE") for d in items)
        cleared = sum(d.status == "CLEARED_LEGITIMATE" for d in items)
        rows.append({"name": name, "flagged": len(items), "decided": decided,
                     "confirmed": decided - cleared, "cleared": cleared,
                     "cleared_share": _rate(cleared, decided)})
    rows.sort(key=lambda row: (-row["flagged"], row["name"]))
    return rows


def actions(decided, oldest, signals, cities):
    """What to do next, from the numbers. Structured, so the page can translate it."""
    out = []
    if decided < MIN_DECIDED_ALL:
        out.append({"kind": "few", "decided": decided, "needed": MIN_DECIDED_ALL})
    for s in signals:
        if s["decided"] < MIN_DECIDED_GROUP:
            continue
        if s["cleared_share"] >= WRONG_FLAG_SHARE:
            out.append({"kind": "retune", "name": s["signal"],
                        "cleared": s["cleared"], "decided": s["decided"]})
        elif 1 - s["cleared_share"] >= RIGHT_FLAG_SHARE:
            out.append({"kind": "keep", "name": s["signal"],
                        "confirmed": s["confirmed"], "decided": s["decided"]})
    for c in cities:
        if c["decided"] >= MIN_DECIDED_GROUP and c["cleared_share"] >= WRONG_FLAG_SHARE:
            out.append({"kind": "place", "name": c["name"],
                        "cleared": c["cleared"], "decided": c["decided"]})
    if oldest is not None and oldest > SLOW_CASE_MINUTES:
        out.append({"kind": "queue", "minutes": round(oldest)})
    return out


def kpis(decisions=None):
    """Numbers for the analyst dashboard. A flag is not fraud: only analyst decisions count."""
    if decisions is None:
        decisions = Decision.query.all()
    flagged = [d for d in decisions if d.decision in (REVIEW, BLOCK)]
    confirmed = [d for d in flagged if d.status == "CONFIRMED_FRAUD"]
    cleared = [d for d in flagged if d.status == "CLEARED_LEGITIMATE"]
    waiting = [d for d in decisions if d.status in ("HELD_FOR_REVIEW", "REPORTED")]
    now = datetime.now()
    oldest = max(((now - d.created_at).total_seconds() / 60 for d in waiting), default=None)

    last_review = {}
    for review in Review.query.order_by(Review.created_at).all():
        last_review[review.transaction_id] = review.created_at
    minutes = sorted(
        max(0.0, (last_review[d.transaction_id] - d.created_at).total_seconds() / 60)
        for d in confirmed + cleared if d.transaction_id in last_review)
    middle = len(minutes) // 2
    median = None if not minutes else (
        minutes[middle] if len(minutes) % 2 else (minutes[middle - 1] + minutes[middle]) / 2)

    signals = []
    for label, needle in SIGNALS:
        hit = [d for d in flagged
               if any(needle in reason for reason in json.loads(d.explanation or "[]"))]
        done = sum(d.status in ("CONFIRMED_FRAUD", "CLEARED_LEGITIMATE") for d in hit)
        wrong = sum(d.status == "CLEARED_LEGITIMATE" for d in hit)
        if hit:
            signals.append({"signal": label, "flagged": len(hit), "decided": done,
                            "confirmed": done - wrong, "cleared": wrong,
                            "cleared_share": _rate(wrong, done)})
    signals.sort(key=lambda s: -s["flagged"])
    decided = len(confirmed) + len(cleared)
    cities = _group(flagged, lambda d: d.transaction.city)[:8]
    oldest = None if oldest is None else round(max(0.0, oldest), 1)
    amount = lambda items: sum(d.transaction.amount_dzd for d in items)
    return {
        "money_dzd": {"flagged": amount(flagged), "confirmed_fraud": amount(confirmed),
                      "cleared": amount(cleared), "waiting": amount(waiting)},
        "by_method": _group(flagged, lambda d: d.transaction.method),
        "by_city": cities,
        "actions": actions(decided, oldest, signals, cities),
        "flag_rate": _rate(len(flagged), len(decisions)),
        "decided": decided,
        "confirmed_share": _rate(len(confirmed), decided),
        "cleared_share": _rate(len(cleared), decided),
        "waiting": len(waiting),
        "oldest_waiting_minutes": oldest,
        "median_minutes_to_decision": None if median is None else round(median, 1),
        "signals": signals,
    }


def summary():
    decisions = Decision.query.all()
    by_decision = {k: sum(d.decision == k for d in decisions) for k in STATUS_FOR_DECISION}
    by_status = lambda status: sum(d.status == status for d in decisions)
    return {
        "data_label": "Synthetic demo data. Analyst actions are demo entries, not real investigations.",
        "payments": len(decisions),
        "by_method": {m: sum(d.transaction.method == m for d in decisions)
                      for m in ("qr", "transfer")},
        "decisions": by_decision,
        "flagged_by_system": by_decision[REVIEW] + by_decision[BLOCK],
        "awaiting_review": by_status("HELD_FOR_REVIEW") + by_status("REPORTED"),
        "analyst_confirmed_fraud": by_status("CONFIRMED_FRAUD"),
        "analyst_cleared_legitimate": by_status("CLEARED_LEGITIMATE"),
        "analyst_escalated": by_status("ESCALATED"),
        "kpis": kpis(decisions),
    }
