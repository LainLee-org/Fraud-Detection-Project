"""Database models (Phase 2).

Importing this package registers every table with SQLAlchemy, which is what
`app/__init__.py` relies on before calling `db.create_all()`.
"""
from .merchant import Beneficiary, BlacklistedDestination, Merchant
from .payment import PaymentEvent, PaymentLock
from .report import BlockedAccount, FraudReport
from .payer import Device, Payer
from .transaction import (
    Alert,
    Decision,
    QrVerificationSession,
    Review,
    Transaction,
)

__all__ = [
    "Merchant",
    "Beneficiary",
    "BlacklistedDestination",
    "Payer",
    "Device",
    "Transaction",
    "QrVerificationSession",
    "Decision",
    "Alert",
    "Review",
    "PaymentLock",
    "PaymentEvent",
    "FraudReport",
    "BlockedAccount",
]
