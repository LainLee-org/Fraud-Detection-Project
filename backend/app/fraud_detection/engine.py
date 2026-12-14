"""Combine rules and model score into APPROVE / REVIEW / BLOCK with reasons."""
import math

from .features import FEATURE_NAMES
from .rules import APPROVE, BLOCK, REVIEW, apply_rules


def combine(hits, score, review_at, block_at):
    """The stricter of the rules' action and the model's action."""
    if any(h.action == BLOCK for h in hits) or score >= block_at:
        return BLOCK
    if hits or score >= review_at:
        return REVIEW
    return APPROVE


def describe_signals(features):
    """Plain-language facts about the payment (context, not model attribution)."""
    signals = []
    ratio = math.exp(features["log_amount_ratio"])
    if ratio >= 3:
        signals.append(f"Amount is {ratio:.1f} times what this payer usually spends here.")
    if features["payer_count_10min"] >= 2:
        signals.append(f"{features['payer_count_10min'] + 1} payments within 10 minutes.")
    if features["new_device"]:
        signals.append("Device is new for this payer.")
    if features["away_from_home"]:
        signals.append("Payment is made outside the payer's home city.")
    if features["is_night"]:
        signals.append("Payment is made at night.")
    if features["beneficiary_payers_1h"] >= 4:
        signals.append(
            f"{features['beneficiary_payers_1h']} different payers paid this account "
            "within an hour.")
    return signals


class Detector:
    """Scores payments one at a time, in time order."""

    def __init__(self, model, builder, registry, review_at, block_at):
        self.model = model
        self.builder = builder
        self.registry = registry
        self.review_at = review_at
        self.block_at = block_at

    def assess(self, tx, remember=True):
        features = self.builder.compute(tx)
        hits = apply_rules(tx, features, self.registry)
        row = [[features[name] for name in FEATURE_NAMES]]
        score = float(self.model.predict_proba(row)[0][1])
        decision = combine(hits, score, self.review_at, self.block_at)

        reasons = [h.reason for h in hits]
        if decision != APPROVE:
            if score >= self.review_at:
                reasons.append(f"The fraud model scored this payment {score:.2f}.")
            reasons += [s for s in describe_signals(features) if s not in reasons]
        if remember:
            self.builder.add(tx)
        return {"decision": decision, "score": score, "reasons": reasons,
                "rules": [h.code for h in hits], "features": features}
