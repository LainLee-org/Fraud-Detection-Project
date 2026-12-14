"""What a rule reports, whatever the payment method."""
from dataclasses import dataclass

BLOCK = "BLOCK"
REVIEW = "REVIEW"
APPROVE = "APPROVE"


@dataclass(frozen=True)
class RuleHit:
    code: str
    action: str
    reason: str
