"""Customer fraud reports, and the accounts an analyst blocked because of fraud."""
from .. import db


class FraudReport(db.Model):
    """A customer says something is wrong with a payment. It does not prove fraud."""

    __tablename__ = "fraud_reports"

    transaction_id = db.Column(
        db.String(30), db.ForeignKey("transactions.transaction_id"), primary_key=True
    )
    reason = db.Column(db.String(30), nullable=False)
    note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False)


class BlockedAccount(db.Model):
    """A receiving account an analyst blocked. Later payments to it are refused."""

    __tablename__ = "blocked_accounts"

    account_id = db.Column(db.String(24), primary_key=True)
    transaction_id = db.Column(
        db.String(30), db.ForeignKey("transactions.transaction_id"), nullable=False
    )
    analyst_id = db.Column(db.String(60), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False)
