"""Payer (simulated customer) and device models."""
from .. import db


class Payer(db.Model):
    """A fictional customer who pays with QR codes."""

    __tablename__ = "payers"

    payer_id = db.Column(db.String(20), primary_key=True)  # e.g. "P0117"
    name = db.Column(db.String(120), nullable=False)
    home_city = db.Column(db.String(60), nullable=False, index=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    account_created_at = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    created_at = db.Column(
        db.DateTime, nullable=False, server_default=db.func.current_timestamp()
    )

    devices = db.relationship(
        "Device", back_populates="payer", cascade="all, delete-orphan"
    )
    transactions = db.relationship("Transaction", back_populates="payer")

    def __repr__(self):
        return f"<Payer {self.payer_id} {self.name!r}>"


class Device(db.Model):
    """A device (phone/browser) a payer has used.

    `payer_id` is the device's owner. In account-takeover fraud the attacker
    uses *someone else's* device id, which is exactly how it also appears on
    legitimate rows — fraud never gets a unique device-id pattern.
    """

    __tablename__ = "devices"

    device_id = db.Column(db.String(20), primary_key=True)  # e.g. "D-0123"
    payer_id = db.Column(
        db.String(20), db.ForeignKey("payers.payer_id"), nullable=False, index=True
    )
    device_type = db.Column(db.String(30), nullable=False, default="android_phone")
    label = db.Column(db.String(60), nullable=True)  # e.g. "Main phone"
    first_seen_at = db.Column(db.DateTime, nullable=True)

    payer = db.relationship("Payer", back_populates="devices")
    transactions = db.relationship("Transaction", back_populates="device")

    def __repr__(self):
        return f"<Device {self.device_id} owner={self.payer_id}>"
