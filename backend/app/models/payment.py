"""Secure payment step: the locked details of an approved payment, and what happened to it."""
from .. import db


class PaymentLock(db.Model):
    """What was approved, and what the simulated processor then did. One per approved payment."""

    __tablename__ = "payment_locks"

    transaction_id = db.Column(
        db.String(30), db.ForeignKey("transactions.transaction_id"), primary_key=True
    )
    # Locked at approval time. `method` keeps this usable for other payment methods.
    method = db.Column(db.String(20), nullable=False)
    payer_id = db.Column(db.String(20), nullable=False)
    recipient_id = db.Column(db.String(24), nullable=False)
    amount_dzd = db.Column(db.Integer, nullable=False)
    signature = db.Column(db.String(64), nullable=False)
    # Filled once by the simulated processor; empty until the payment is sent.
    processed_at = db.Column(db.DateTime, nullable=True)
    debited_dzd = db.Column(db.Integer, nullable=True)
    received_dzd = db.Column(db.Integer, nullable=True)
    received_by = db.Column(db.String(24), nullable=True)
    outcome = db.Column(db.String(10), nullable=True)  # MATCHED / MISMATCH


class PaymentEvent(db.Model):
    """Audit trail of pay attempts, including rejected ones."""

    __tablename__ = "payment_events"

    event_id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(
        db.String(30), db.ForeignKey("transactions.transaction_id"), nullable=False, index=True
    )
    action = db.Column(db.String(30), nullable=False)
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False)
