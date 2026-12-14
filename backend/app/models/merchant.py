"""Merchant registry models.

The registry is the "trusted list" used later (Phase 3) to check a QR code:
does this beneficiary really belong to the merchant the QR claims?

All merchants and beneficiaries here are fictional demo data.
"""
from .. import db


class Merchant(db.Model):
    """A fictional merchant that can issue QR payments."""

    __tablename__ = "merchants"

    merchant_id = db.Column(db.String(20), primary_key=True)  # e.g. "M0042"
    name = db.Column(db.String(120), nullable=False)
    city = db.Column(db.String(60), nullable=False, index=True)
    category = db.Column(db.String(40), nullable=False, index=True)
    # verified / pending / suspended
    verification_status = db.Column(
        db.String(20), nullable=False, default="verified", index=True
    )
    # Demo-only HMAC key for signing QR payloads (added properly in Phase 3).
    # This is NOT a real secret; it is generated deterministically for the demo.
    hmac_key = db.Column(db.String(128), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )

    beneficiaries = db.relationship(
        "Beneficiary", back_populates="merchant", cascade="all, delete-orphan"
    )
    transactions = db.relationship("Transaction", back_populates="merchant")

    def __repr__(self):
        return f"<Merchant {self.merchant_id} {self.name!r}>"


class Beneficiary(db.Model):
    """An account that legitimately belongs to a merchant.

    A QR payment is only "matching" when the beneficiary encoded in the QR
    is one of the merchant's *active* beneficiaries (Phase 3 checks this).
    """

    __tablename__ = "beneficiaries"

    # Synthetic demo identifier, e.g. "SYN-ALG-0042-01". Never a real RIB/CCP.
    beneficiary_id = db.Column(db.String(24), primary_key=True)
    merchant_id = db.Column(
        db.String(20), db.ForeignKey("merchants.merchant_id"), nullable=False, index=True
    )
    # active / inactive (an old account a merchant no longer uses)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    active_from = db.Column(db.Date, nullable=False)

    merchant = db.relationship("Merchant", back_populates="beneficiaries")

    def __repr__(self):
        return f"<Beneficiary {self.beneficiary_id} status={self.status}>"


class BlacklistedDestination(db.Model):
    """Known malicious/suspicious synthetic destinations (fraud demo data).

    These are *not* registered beneficiaries. They exist so the dataset can
    contain "attacker account" destinations, and so Phase 3 can recognise
    a QR that pays a flagged account. An unregistered beneficiary that is
    NOT on this list is merely unknown/suspicious — not confirmed fraud.
    """

    __tablename__ = "blacklisted_destinations"

    beneficiary_id = db.Column(db.String(24), primary_key=True)
    reason = db.Column(db.Text, nullable=False)
    # blacklisted / under_review
    status = db.Column(db.String(20), nullable=False, default="blacklisted", index=True)
    flagged_at = db.Column(db.Date, nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )

    def __repr__(self):
        return f"<BlacklistedDestination {self.beneficiary_id}>"
