"""Sign the approved details so any later change is detected."""
import hashlib
import hmac
import json

FIELDS = ("payer_id", "recipient_id", "amount_dzd")


def sign(key, transaction_id, method, details):
    message = json.dumps([transaction_id, method, *(details[f] for f in FIELDS)])
    return hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()


def refusal(key, lock, request):
    """Why this pay request must be rejected, or None if it may go ahead."""
    stored = {f: getattr(lock, f) for f in FIELDS}
    expected = sign(key, lock.transaction_id, lock.method, stored)
    if not hmac.compare_digest(expected, lock.signature):
        return "The saved approval was altered."
    if lock.processed_at is not None:
        return "This payment was already sent. An approval can be used only once."
    changed = [f for f in FIELDS if request[f] != stored[f]]
    if changed:
        names = {"payer_id": "payer", "recipient_id": "recipient", "amount_dzd": "amount"}
        return (f"The {', '.join(names[f] for f in changed)} changed after approval. "
                "Nothing was paid.")
    return None
