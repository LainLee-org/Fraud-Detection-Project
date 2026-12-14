"""SIMULATED payment processor. No bank is contacted and no money moves."""

UNDERPAID = "underpaid"


def settle(recipient_id, amount_dzd, fault=None):
    """Return what left the payer and what reached the recipient.

    `fault` lets the demo imitate a broken or dishonest processor.
    """
    received = amount_dzd - max(1, amount_dzd // 5) if fault == UNDERPAID else amount_dzd
    return {"debited_dzd": amount_dzd, "received_dzd": received, "received_by": recipient_id}
