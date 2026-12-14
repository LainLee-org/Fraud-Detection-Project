"""Compare the processor's records with what was approved."""

MATCHED = "MATCHED"
MISMATCH = "MISMATCH"


def reconcile(lock, record):
    same = (record["debited_dzd"] == lock.amount_dzd
            and record["received_dzd"] == lock.amount_dzd
            and record["received_by"] == lock.recipient_id)
    return MATCHED if same else MISMATCH
