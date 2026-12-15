"""Transparent business rules, including the merchant registry check.

The model deliberately does not see registry information, so the report can
show what the rules and the model each contribute.
"""
from ...core.rules import BLOCK, REVIEW, RuleHit


class Registry:
    def __init__(self, beneficiaries, blacklisted):
        self._active = {
            (b["merchant_id"], b["beneficiary_id"]): b["active_from"]
            for b in beneficiaries
            if b["status"] == "active"
        }
        self._blacklist = {
            b["beneficiary_id"]: b["flagged_at"]
            for b in blacklisted
            if b["status"] == "blacklisted"
        }

    def block(self, account_id):
        """An analyst blocked this account: refuse it from now on."""
        self._blacklist[account_id] = None

    def is_blacklisted(self, beneficiary_id, on_date):
        flagged = self._blacklist.get(beneficiary_id, False)
        return flagged is not False and (flagged is None or flagged <= on_date)

    def is_registered(self, merchant_id, beneficiary_id, on_date):
        active_from = self._active.get((merchant_id, beneficiary_id))
        return active_from is not None and active_from <= on_date


def apply_rules(tx, features, registry):
    hits = []
    day = tx["timestamp"].date()
    if registry.is_blacklisted(tx["beneficiary_id"], day):
        hits.append(RuleHit("blacklisted_account", BLOCK,
                            "The receiving account is on the blacklist."))
    elif not registry.is_registered(tx["merchant_id"], tx["beneficiary_id"], day):
        hits.append(RuleHit("unregistered_account", REVIEW,
                            "The receiving account is not registered to this merchant."))
    if features["new_device"] and features["payer_count_10min"] >= 2:
        hits.append(RuleHit(
            "new_device_burst", REVIEW,
            f"{features['payer_count_10min'] + 1} payments within 10 minutes "
            "from a device new to this payer."))
    return hits
