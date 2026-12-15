"""Transfer checks: is the recipient account the right one, and does the behaviour fit a
known fraud pattern?

The account directory is synthetic. A real bank would offer its own name-check service.
"""
import unicodedata
from datetime import date
from math import log as _log

from ...core.rules import BLOCK, REVIEW, RuleHit

# A takeover needs all three: unknown device, unusual amount, someone never paid before.
TAKEOVER_AMOUNT_RATIO = 3
# Different people sending to one account within an hour.
MULE_SENDERS = 4


def _words(name):
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return sorted(plain.lower().replace("-", " ").split())


def name_matches(typed, holder):
    """Ignores capitals, accents and word order."""
    return _words(typed) == _words(holder)


class Directory:
    def __init__(self, accounts, blacklisted):
        self._accounts = {a["account_id"]: a for a in accounts}
        self._blacklist = {
            b["beneficiary_id"]: b["flagged_at"]
            for b in blacklisted
            if b["status"] == "blacklisted"
        }

    def block(self, account_id):
        """An analyst blocked this account: refuse it from now on."""
        self._blacklist[account_id] = None

    def is_blacklisted(self, account_id, on_date):
        flagged = self._blacklist.get(account_id, False)
        return flagged is not False and (flagged is None or flagged <= on_date)

    def phone_matches(self, account_id, phone_end):
        """True if there are no digits to compare with."""
        known = self._accounts.get(account_id, {}).get("phone_end")
        return not known or phone_end == known

    def holder(self, account_id, on_date):
        """The account holder's name, or None if there is no such account."""
        account = self._accounts.get(account_id)
        if account is None or date.fromisoformat(str(account["opened_on"])) > on_date:
            return None
        return account["holder_name"]


def destination_hits(account_id, typed_name, directory, on_date, phone_end=None):
    if directory.is_blacklisted(account_id, on_date):
        return [RuleHit("blacklisted_account", BLOCK,
                        "The receiving account is on the blacklist.")]
    holder = directory.holder(account_id, on_date)
    if holder is None:
        return [RuleHit("unknown_account", REVIEW,
                        "No account with this number is registered.")]
    if not name_matches(typed_name, holder):
        return [RuleHit("name_mismatch", REVIEW,
                        "The recipient name does not match the account holder.")]
    # Tells two people with the same name apart.
    if phone_end and not directory.phone_matches(account_id, phone_end):
        return [RuleHit("phone_mismatch", REVIEW,
                        "The phone number ending does not match the account holder.")]
    return []


def apply_rules(tx, features, directory):
    hits = destination_hits(tx["beneficiary_id"], tx["recipient_name"], directory,
                            tx["timestamp"].date(), tx.get("recipient_phone_end"))
    if (features["new_device"] and features["first_time_beneficiary"]
            and features["log_amount_ratio"] >= _log(TAKEOVER_AMOUNT_RATIO)):
        hits.append(RuleHit(
            "account_takeover", REVIEW,
            "Possible account takeover: a new device sends an unusually large amount "
            "to a new recipient."))
    if features["beneficiary_payers_1h"] >= MULE_SENDERS:
        hits.append(RuleHit(
            "mule_account", REVIEW,
            f"Possible mule account: {features['beneficiary_payers_1h']} different people "
            "sent money to it within an hour."))
    return hits


def check(account_id, typed_name, directory, on_date, phone_end=None):
    """Advice before sending. It never reveals the holder's name."""
    hits = destination_hits(account_id, typed_name, directory, on_date, phone_end)
    level = "verified"
    if hits:
        level = "warning" if hits[0].code in ("name_mismatch", "phone_mismatch") else "danger"
    return {"level": level, "reasons": [h.reason for h in hits]}
