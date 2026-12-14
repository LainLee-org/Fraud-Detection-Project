"""Phase 2 validation: registry, synthetic dataset, and database seeding.

Run from the backend folder:  python -m pytest tests/test_phase2_data.py -q
"""
from datetime import date, timedelta

import pytest

from app import create_app, db
from app.models import (
    Alert,
    Beneficiary,
    BlacklistedDestination,
    Decision,
    Device,
    Merchant,
    Payer,
    QrVerificationSession,
    Review,
    Transaction,
)
from scripts.generate_data import (
    FRAUD_RATE,
    FRAUD_TYPES,
    NON_FEATURE_COLUMNS,
    NUM_DAYS,
    TARGET_TRANSACTIONS,
    TRANSACTION_FIELDS,
    generate_dataset,
)
from scripts.registry_data import CATEGORY_COUNTS, CITY_NAMES, START_DATE, generate_registry, write_registry_csvs
from scripts.seed_db import load_dataset


@pytest.fixture(scope="module")
def registry():
    return generate_registry(seed=42)


@pytest.fixture(scope="module")
def full_dataset(registry):
    # The real-sized dataset, generated once for all dataset tests below.
    return generate_dataset(registry, seed=42, target_transactions=TARGET_TRANSACTIONS)


# --- Registry checks ----------------------------------------------------------


def test_registry_sizes(registry):
    assert len(registry["merchants"]) == 60
    assert len(registry["payers"]) == 300
    assert len(registry["blacklisted"]) == 12
    # At least one device per payer.
    assert len(registry["devices"]) >= 300
    # Beneficiaries: 60 primary + some second accounts + some inactive old ones.
    assert len(registry["beneficiaries"]) >= 60


def test_registry_categories_and_cities(registry):
    assert set(CATEGORY_COUNTS) == {
        m["category"] for m in registry["merchants"]
    }
    assert len(set(CATEGORY_COUNTS.values())) >= 1  # counts exist per category
    merchant_cities = {m["city"] for m in registry["merchants"]}
    payer_cities = {p["home_city"] for p in registry["payers"]}
    assert merchant_cities <= set(CITY_NAMES)
    assert payer_cities <= set(CITY_NAMES)
    assert len(merchant_cities) >= 8  # spread over the ~10 cities
    # The blueprint's city list is fully represented among payers.
    assert set(CITY_NAMES) <= payer_cities


def test_every_merchant_has_an_active_beneficiary(registry):
    active_by_merchant = {}
    for ben in registry["beneficiaries"]:
        if ben["status"] == "active":
            active_by_merchant.setdefault(ben["merchant_id"], []).append(ben)
    all_merchant_ids = {m["merchant_id"] for m in registry["merchants"]}
    assert set(active_by_merchant) == all_merchant_ids


def test_beneficiary_ids_are_synthetic(registry):
    for ben in registry["beneficiaries"] + registry["blacklisted"]:
        assert ben["beneficiary_id"].startswith("SYN-ALG-")
    for blacklisted in registry["blacklisted"]:
        assert blacklisted["beneficiary_id"].startswith("SYN-ALG-9")


def test_payer_names_unique_and_devices_owned(registry):
    names = [p["name"] for p in registry["payers"]]
    assert len(names) == len(set(names))
    payer_ids = {p["payer_id"] for p in registry["payers"]}
    assert all(d["payer_id"] in payer_ids for d in registry["devices"])


# --- Dataset checks -------------------------------------------------------------


def test_dataset_exact_size_and_fraud_rate(full_dataset):
    assert len(full_dataset) == TARGET_TRANSACTIONS
    fraud_count = sum(1 for r in full_dataset if r["is_fraud"])
    rate = fraud_count / len(full_dataset)
    assert 0.025 <= rate <= 0.030  # intended 2.5-3% band (target 2.8%)
    assert rate == pytest.approx(FRAUD_RATE, abs=0.001)


def test_dataset_schema_and_ids(full_dataset):
    for row in full_dataset[:200]:  # spot-check the first rows' shape
        assert list(row.keys()) == TRANSACTION_FIELDS or set(row) == set(TRANSACTION_FIELDS)
    ids = [r["transaction_id"] for r in full_dataset]
    assert len(ids) == len(set(ids))  # unique
    assert ids[0].startswith("TXN-")


def test_dataset_references_are_valid(full_dataset, registry):
    merchant_ids = {m["merchant_id"] for m in registry["merchants"]}
    payer_ids = {p["payer_id"] for p in registry["payers"]}
    device_ids = {d["device_id"] for d in registry["devices"]}
    for row in full_dataset:
        assert row["merchant_id"] in merchant_ids
        assert row["payer_id"] in payer_ids
        assert row["device_id"] in device_ids
        assert row["amount_dzd"] > 0
        assert row["qr_destination"] == row["beneficiary_id"]


def test_dataset_timestamps_inside_window(full_dataset):
    start = START_DATE
    end = START_DATE + timedelta(days=NUM_DAYS)
    for row in full_dataset:
        assert start <= row["timestamp"].date() < end


def test_legit_beneficiaries_are_registered(full_dataset, registry):
    """Legitimate payments pay an active beneficiary of the claimed merchant.

    Tolerance: a handful of legitimate rows are the deliberate label-noise
    flips of fraud rows, so we require >99.9% rather than exactly 100%.
    """
    registered = {
        (b["merchant_id"], b["beneficiary_id"])
        for b in registry["beneficiaries"]
        if b["status"] == "active"
    }
    legit = [r for r in full_dataset if not r["is_fraud"]]
    ok = sum(1 for r in legit if (r["merchant_id"], r["beneficiary_id"]) in registered)
    assert ok / len(legit) > 0.999


def test_fraud_types_are_analysis_only(full_dataset):
    # Every fraud scenario from the blueprint is present.
    present = {r["fraud_type"] for r in full_dataset if r["is_fraud"]}
    assert set(FRAUD_TYPES) <= present
    assert present <= set(FRAUD_TYPES) | {"unclassified"}
    # Legitimate rows: fraud_type is only set for the deliberate label-noise
    # rows flipped *to* fraud (marked "unclassified"), never for legit rows.
    for row in full_dataset:
        if not row["is_fraud"]:
            assert row["fraud_type"] is None
    # The label and scenario columns are documented as never-a-feature.
    assert "is_fraud" in NON_FEATURE_COLUMNS
    assert "fraud_type" in NON_FEATURE_COLUMNS


def test_fraud_devices_also_appear_on_legit_rows(full_dataset, registry):
    """No unique fraud-device pattern: devices used by fraud rows that belong
    to a payer also appear on legitimate rows (of their owner)."""
    owner = {d["device_id"]: d["payer_id"] for d in registry["devices"]}
    legit_device_ids = {r["device_id"] for r in full_dataset if not r["is_fraud"]}
    fraud_device_ids = {r["device_id"] for r in full_dataset if r["is_fraud"]}
    shared = fraud_device_ids & legit_device_ids
    # Most devices seen on fraud rows are ordinary devices that also carry
    # legitimate payments (their owner's), so the label cannot be read off
    # the device id.
    assert len(shared) >= 0.5 * len(fraud_device_ids)


def test_generator_reproducible_same_seed(registry):
    rows_a = generate_dataset(registry, seed=42, target_transactions=800)
    rows_b = generate_dataset(registry, seed=42, target_transactions=800)
    assert rows_a == rows_b


def test_generator_differs_with_other_seed(registry):
    rows_a = generate_dataset(registry, seed=42, target_transactions=800)
    rows_b = generate_dataset(registry, seed=7, target_transactions=800)
    assert rows_a != rows_b


# --- Database seeding + relationships --------------------------------------------


def test_seed_loads_registry_into_db(tmp_path):
    registry = generate_registry(seed=42)
    write_registry_csvs(registry, tmp_path)

    app = create_app("config.TestConfig")
    with app.app_context():
        counts = load_dataset(tmp_path, include_transactions=False)
        assert counts["merchants"] == 60
        assert counts["payers"] == 300
        assert counts["blacklisted"] == 12
        assert counts["transactions"] == 0

        merchant = Merchant.query.filter_by(merchant_id="M0001").one()
        active = [b for b in merchant.beneficiaries if b.status == "active"]
        assert len(active) >= 1
        assert active[0].beneficiary_id.startswith("SYN-ALG-0001-")


def test_models_support_full_traceability(tmp_path):
    """A transaction can trace payer/merchant/beneficiary/device/session/
    decision/alert/review through the schema (live rows arrive in later
    phases; this smoke test proves the relationships work)."""
    registry = generate_registry(seed=42)
    write_registry_csvs(registry, tmp_path)

    app = create_app("config.TestConfig")
    with app.app_context():
        load_dataset(tmp_path, include_transactions=False)

        merchant = Merchant.query.first()
        payer = Payer.query.first()
        device = payer.devices[0]
        beneficiary = [b for b in merchant.beneficiaries if b.status == "active"][0]

        session = QrVerificationSession(
            decode_source="text", merchant_id=merchant.merchant_id,
            qr_beneficiary=beneficiary.beneficiary_id, verdict="MATCH",
        )
        db.session.add(session)
        db.session.flush()

        txn = Transaction(
            transaction_id="TXN-TEST-000001",
            payer_id=payer.payer_id,
            merchant_id=merchant.merchant_id,
            beneficiary_id=beneficiary.beneficiary_id,
            qr_destination=beneficiary.beneficiary_id,
            amount_dzd=1800,
            timestamp=START_DATE,
            device_id=device.device_id,
            city=payer.home_city,
            latitude=payer.latitude,
            longitude=payer.longitude,
            merchant_verification_status=merchant.verification_status,
            merchant_category=merchant.category,
            payer_account_age_days=400,
            is_fraud=False,
            fraud_type=None,
            qr_session_id=session.qr_session_id,
        )
        db.session.add(txn)
        db.session.flush()

        decision = Decision(
            transaction_id=txn.transaction_id, qr_session_id=session.qr_session_id,
            qr_verdict="MATCH", decision="APPROVE", status="APPROVED",
            explanation="Demo explanation (Phase 2 schema smoke test).",
        )
        db.session.add(decision)
        db.session.flush()

        alert = Alert(
            transaction_id=txn.transaction_id, decision_id=decision.decision_id,
            severity="REVIEW", status="new", message="Demo alert.",
        )
        review = Review(
            transaction_id=txn.transaction_id, analyst_id="analyst_1",
            verdict="LEGITIMATE", note="Called the customer (demo).",
        )
        db.session.add_all([alert, review])
        db.session.commit()

        loaded = Transaction.query.one()
        assert loaded.payer.payer_id == payer.payer_id
        assert loaded.merchant.merchant_id == merchant.merchant_id
        assert loaded.device.device_id == device.device_id
        assert loaded.qr_session.qr_session_id == session.qr_session_id
        assert loaded.decision.decision_id == decision.decision_id
        assert loaded.alert.alert_id == alert.alert_id
        assert [r.verdict for r in loaded.reviews] == ["LEGITIMATE"]
        assert BlacklistedDestination.query.count() == 12
        assert Beneficiary.query.count() >= 60
        assert Device.query.count() >= 300


def test_transaction_amount_must_be_positive(tmp_path):
    registry = generate_registry(seed=42)
    write_registry_csvs(registry, tmp_path)
    app = create_app("config.TestConfig")
    with app.app_context():
        load_dataset(tmp_path, include_transactions=False)
        merchant = Merchant.query.first()
        payer = Payer.query.first()
        bad = Transaction(
            transaction_id="TXN-BAD-000001", payer_id=payer.payer_id,
            merchant_id=merchant.merchant_id, beneficiary_id="SYN-ALG-0001-99",
            qr_destination="SYN-ALG-0001-99", amount_dzd=0,
            timestamp=date(2026, 10, 15), device_id=None, city=payer.home_city,
            latitude=payer.latitude, longitude=payer.longitude,
            merchant_verification_status="verified", merchant_category="bakery",
            payer_account_age_days=10, is_fraud=False,
        )
        db.session.add(bad)
        with pytest.raises(Exception):
            db.session.commit()
        db.session.rollback()
