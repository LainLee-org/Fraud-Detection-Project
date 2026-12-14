"""Detection engine: features, rules, decisions and the new-device burst."""
from functools import partial
from datetime import date, datetime, timedelta

from app.core.engine import Detector, combine
from app.core.features import FeatureBuilder
from app.core.rules import APPROVE, BLOCK, REVIEW, RuleHit
from app.methods.qr.rules import Registry, apply_rules
from scripts.generate_data import generate_dataset
from scripts.registry_data import generate_registry

START = datetime(2026, 11, 1, 12, 0)


def payment(minutes=0, amount=500, device="D1", **extra):
    return {"payer_id": "P1", "merchant_id": "M1", "beneficiary_id": "B1",
            "amount_dzd": amount, "timestamp": START + timedelta(minutes=minutes),
            "device_id": device, "city": "Oran", "merchant_category": "bakery",
            "payer_account_age_days": 100, **extra}


def registry():
    old = date(2026, 1, 1)
    return Registry(
        [{"merchant_id": "M1", "beneficiary_id": "B1", "status": "active", "active_from": old}],
        [{"beneficiary_id": "BAD", "status": "blacklisted", "flagged_at": old}])


class QuietModel:
    def predict_proba(self, rows):
        return [[1.0, 0.0] for _ in rows]


def detector():
    return Detector(QuietModel(), FeatureBuilder({"P1": "Oran"}),
                    partial(apply_rules, registry=registry()), 0.3, 0.7)


def test_features_ignore_labels_and_the_current_payment():
    builder = FeatureBuilder({"P1": "Oran"})
    first = builder.compute(payment())
    assert first == builder.compute(payment(is_fraud=True, fraud_type="burst"))
    assert first["payer_count_10min"] == 0
    assert first["new_device"] == 0  # no history yet
    builder.add(payment())
    assert builder.compute(payment(minutes=1))["payer_count_10min"] == 1
    assert builder.compute(payment(minutes=30))["payer_count_10min"] == 0


def test_burst_from_new_device_goes_to_review_by_rule():
    engine = detector()
    engine.assess(payment(minutes=-3000))
    results = [engine.assess(payment(minutes=i, device="D9")) for i in range(4)]
    assert [r["decision"] for r in results] == [APPROVE, APPROVE, REVIEW, REVIEW]
    assert "new_device_burst" in results[2]["rules"]


def test_registry_rules():
    engine = detector()
    assert engine.assess(payment(beneficiary_id="BAD"))["decision"] == BLOCK
    other = engine.assess(payment(beneficiary_id="B2"))
    assert other["decision"] == REVIEW
    assert other["reasons"]


def test_stricter_action_wins():
    hit = [RuleHit("x", REVIEW, "r")]
    assert combine([], 0.1, 0.3, 0.7) == APPROVE
    assert combine(hit, 0.1, 0.3, 0.7) == REVIEW
    assert combine(hit, 0.9, 0.3, 0.7) == BLOCK


class AlarmedModel:
    def predict_proba(self, rows):
        return [[0.05, 0.95] for _ in rows]


def test_new_device_alone_is_reviewed_not_blocked():
    engine = Detector(AlarmedModel(), FeatureBuilder({"P1": "Oran"}),
                    partial(apply_rules, registry=registry()), 0.3, 0.7)
    engine.assess(payment(minutes=-3000))
    alone = engine.assess(payment(device="D9"), remember=False)
    assert alone["decision"] == REVIEW
    assert any("only strong warning sign" in r for r in alone["reasons"])
    # Any second sign keeps the block: another city, or a blacklisted account.
    assert engine.assess(payment(device="D9", city="Algiers"), remember=False)["decision"] == BLOCK
    assert engine.assess(payment(device="D9", beneficiary_id="BAD"), remember=False)["decision"] == BLOCK
    assert engine.assess(payment(), remember=False)["decision"] == BLOCK  # known device


def test_generator_includes_small_new_device_bursts():
    data = generate_registry(seed=42)
    owner = {d["device_id"]: d["payer_id"] for d in data["devices"]}
    rows = generate_dataset(data, seed=42, target_transactions=5000)
    hard = [r for r in rows
            if r["fraud_type"] == "burst" and owner[r["device_id"]] != r["payer_id"]]
    assert hard
    assert all(r["amount_dzd"] <= 900 for r in hard)
