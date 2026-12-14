"""Transaction, QR-session, decision, alert and review models.

Traceability: every transaction row points at its payer, merchant, device and
(optional) QR verification session; the final decision lives in its own table
(one decision per transaction) so ground-truth labels (`is_fraud` /
`fraud_type`) stay separate from what the system *decided*.

Phase 2 only creates the schema and fills `transactions` with synthetic
history. QR sessions and decisions are populated by the live API in later
phases, which is why most of their columns are nullable for now.
"""
import uuid

from .. import db


def _new_uuid():
    return str(uuid.uuid4())


class QrVerificationSession(db.Model):
    """One QR verification attempt (created by POST /api/qr/verify in Phase 3)."""

    __tablename__ = "qr_verification_sessions"

    qr_session_id = db.Column(db.String(36), primary_key=True, default=_new_uuid)
    # Where the payload came from: camera / upload / text (demo simulator)
    decode_source = db.Column(db.String(20), nullable=False, default="text")
    qr_text = db.Column(db.Text, nullable=True)  # decoded payload (treated as text only)
    merchant_id = db.Column(
        db.String(20), db.ForeignKey("merchants.merchant_id"), nullable=True, index=True
    )
    qr_beneficiary = db.Column(db.String(24), nullable=True)
    # JSON text: list of the merchant's registered beneficiary ids at check time
    registered_beneficiaries = db.Column(db.Text, nullable=True)
    format_valid = db.Column(db.Boolean, nullable=True)
    signature_valid = db.Column(db.Boolean, nullable=True)
    # MATCH / UNKNOWN_BENEFICIARY / MISMATCH / INVALID_FORMAT / UNKNOWN_MERCHANT
    verdict = db.Column(db.String(32), nullable=True, index=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    expires_at = db.Column(db.DateTime, nullable=True)

    transactions = db.relationship("Transaction", back_populates="qr_session")
    decisions = db.relationship("Decision", back_populates="qr_session")

    def __repr__(self):
        return f"<QrVerificationSession {self.qr_session_id} verdict={self.verdict}>"


class Transaction(db.Model):
    """A single simulated QR payment (training history and live payments)."""

    __tablename__ = "transactions"
    __table_args__ = (
        db.CheckConstraint("amount_dzd > 0", name="ck_transaction_amount_positive"),
    )

    transaction_id = db.Column(db.String(30), primary_key=True)
    payer_id = db.Column(
        db.String(20), db.ForeignKey("payers.payer_id"), nullable=False, index=True
    )
    # "qr" or "transfer". The merchant columns below are empty for a transfer.
    method = db.Column(db.String(20), nullable=False, default="qr", server_default="qr")
    merchant_id = db.Column(
        db.String(20),
        db.ForeignKey("merchants.merchant_id"),
        nullable=True,
        index=True,
    )
    recipient_name = db.Column(db.String(120), nullable=True)  # as typed, transfers only
    # NOTE: deliberately NOT a foreign key. Fraud rows and unknown-beneficiary
    # rows point at accounts that are not in the registry on purpose; Phase 3
    # decides verdicts by looking them up.
    beneficiary_id = db.Column(db.String(24), nullable=False, index=True)
    # Account encoded in the QR. In this simulation it always equals
    # beneficiary_id (the account that would receive the money).
    qr_destination = db.Column(db.String(24), nullable=True)
    amount_dzd = db.Column(db.Integer, nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, index=True)
    device_id = db.Column(
        db.String(20), db.ForeignKey("devices.device_id"), nullable=True, index=True
    )
    city = db.Column(db.String(60), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    # Snapshot of the merchant at payment time (history must not change
    # when the registry is edited later).
    merchant_verification_status = db.Column(db.String(20), nullable=True)
    merchant_category = db.Column(db.String(40), nullable=False)
    payer_account_age_days = db.Column(db.Integer, nullable=False)
    # Ground truth for the synthetic dataset ONLY. Never a model feature.
    is_fraud = db.Column(db.Boolean, nullable=False, default=False, index=True)
    # Analysis only (which scenario created this row). Never a model feature.
    fraud_type = db.Column(db.String(40), nullable=True)
    qr_session_id = db.Column(
        db.String(36),
        db.ForeignKey("qr_verification_sessions.qr_session_id"),
        nullable=True,
        unique=True,
        index=True,
    )
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )

    payer = db.relationship("Payer", back_populates="transactions")
    merchant = db.relationship("Merchant", back_populates="transactions")
    device = db.relationship("Device", back_populates="transactions")
    qr_session = db.relationship("QrVerificationSession", back_populates="transactions")
    decision = db.relationship(
        "Decision", back_populates="transaction", uselist=False
    )
    alert = db.relationship("Alert", back_populates="transaction", uselist=False)
    reviews = db.relationship("Review", back_populates="transaction")

    def __repr__(self):
        return f"<Transaction {self.transaction_id} {self.amount_dzd} DZD fraud={self.is_fraud}>"


class Decision(db.Model):
    """The system's simulated decision for one transaction (Phase 5 fills this)."""

    __tablename__ = "decisions"

    decision_id = db.Column(db.String(36), primary_key=True, default=_new_uuid)
    transaction_id = db.Column(
        db.String(30),
        db.ForeignKey("transactions.transaction_id"),
        nullable=False,
        unique=True,
        index=True,
    )
    qr_session_id = db.Column(
        db.String(36),
        db.ForeignKey("qr_verification_sessions.qr_session_id"),
        nullable=True,
        index=True,
    )
    qr_verdict = db.Column(db.String(32), nullable=True)
    ml_score = db.Column(db.Float, nullable=True)  # 0..1, Phase 4+
    risk_score = db.Column(db.Integer, nullable=True)  # 0..100, for display
    decision = db.Column(db.String(20), nullable=False, index=True)  # APPROVE/REVIEW/BLOCK
    # APPROVED / HELD_FOR_REVIEW / BLOCKED, then after analyst action:
    # CONFIRMED_FRAUD / CLEARED_LEGITIMATE / ESCALATED
    status = db.Column(db.String(30), nullable=False, default="APPROVED", index=True)
    explanation = db.Column(db.Text, nullable=True)
    recommended_action = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp(),
    )

    transaction = db.relationship("Transaction", back_populates="decision")
    qr_session = db.relationship("QrVerificationSession", back_populates="decisions")
    alert = db.relationship("Alert", back_populates="decision", uselist=False)

    def __repr__(self):
        return f"<Decision {self.decision_id} {self.decision} status={self.status}>"


class Alert(db.Model):
    """An analyst-visible alert row, created for REVIEW/BLOCK decisions."""

    __tablename__ = "alerts"

    alert_id = db.Column(db.String(36), primary_key=True, default=_new_uuid)
    transaction_id = db.Column(
        db.String(30),
        db.ForeignKey("transactions.transaction_id"),
        nullable=False,
        unique=True,
        index=True,
    )
    decision_id = db.Column(
        db.String(36),
        db.ForeignKey("decisions.decision_id"),
        nullable=True,
        unique=True,
        index=True,
    )
    severity = db.Column(db.String(20), nullable=False, default="REVIEW", index=True)
    status = db.Column(db.String(20), nullable=False, default="new", index=True)  # new/acknowledged/resolved
    message = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )

    transaction = db.relationship("Transaction", back_populates="alert")
    decision = db.relationship("Decision", back_populates="alert")

    def __repr__(self):
        return f"<Alert {self.alert_id} severity={self.severity} status={self.status}>"


class Review(db.Model):
    """An analyst verdict on a transaction (Phase 5+ endpoint writes these)."""

    __tablename__ = "reviews"

    review_id = db.Column(db.String(36), primary_key=True, default=_new_uuid)
    transaction_id = db.Column(
        db.String(30),
        db.ForeignKey("transactions.transaction_id"),
        nullable=False,
        index=True,
    )
    analyst_id = db.Column(db.String(60), nullable=False)
    # CONFIRMED_FRAUD / LEGITIMATE / ESCALATED
    verdict = db.Column(db.String(30), nullable=False, index=True)
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )

    transaction = db.relationship("Transaction", back_populates="reviews")

    def __repr__(self):
        return f"<Review {self.review_id} verdict={self.verdict}>"
