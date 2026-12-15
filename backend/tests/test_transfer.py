"""Account transfer: data, destination check, both fraud patterns, secure payment, upgrade."""
import sqlite3

import pytest

from app import create_app
from app.methods.transfer.rules import name_matches
from config import TestConfig
from scripts.generate_data import generate_dataset, write_transactions_csv
from scripts.generate_transfers import generate, phone_end, write
from scripts.registry_data import generate_registry, write_registry_csvs
from scripts.train_model import train
from scripts.train_transfers import train as train_transfers


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    root = tmp_path_factory.mktemp("transfer")
    registry = generate_registry(seed=42)
    write_registry_csvs(registry, root)
    write_transactions_csv(generate_dataset(registry, seed=42, target_transactions=5000), root)
    write(*generate(registry, seed=42, target=8000), root)
    train(root, root, root)
    train_transfers(root, root, root)
    return root


def client_for(root, **settings):
    class Config(TestConfig):
        DATASET_DIR = root
        MODEL_DIR = root
        THRESHOLD_REVIEW = None
        THRESHOLD_BLOCK = None

    for name, value in settings.items():
        setattr(Config, name, value)
    return create_app(Config).test_client()


@pytest.fixture
def client(trained):
    return client_for(trained)


def recipient(registry_payers, number):
    """Account number and holder of a synthetic customer."""
    payer = registry_payers[number - 1]
    return {"beneficiary_id": f"SYN-ALG-C{number:04d}-01", "recipient_name": payer["name"]}


@pytest.fixture(scope="module")
def payers():
    return generate_registry(seed=42)["payers"]


def body(payers, to=2, **changes):
    return {"method": "transfer", "payer_id": "P0001", **recipient(payers, to),
            "amount_dzd": 3000, "device_id": "D-0001", "city": "Constantine",
            "timestamp": "2026-12-20T14:00:00", **changes}


def test_generator_labels_two_fraud_types_and_repeats(payers):
    registry = generate_registry(seed=42)
    _, first = generate(registry, seed=42, target=3000)
    assert first == generate(registry, seed=42, target=3000)[1]
    assert {r["fraud_type"] for r in first if r["is_fraud"]} == {"account_takeover", "mule_account"}
    assert len(first) == 3000


def test_names_ignore_case_order_and_accents():
    assert name_matches("benali  Wassíla", "Wassila Benali")
    assert not name_matches("Wassila", "Wassila Benali")


@pytest.mark.parametrize("changes, level, reason", [
    ({}, "verified", None),
    ({"recipient_name": "Someone Else"}, "warning", "does not match"),
    ({"beneficiary_id": "SYN-ALG-C7777-01"}, "danger", "No account"),
    ({"beneficiary_id": "SYN-ALG-9001-01"}, "danger", "blacklist"),
])
def test_destination_check_never_reveals_the_holder(client, payers, changes, level, reason):
    request = {**recipient(payers, 2), **changes}
    result = client.post("/api/transfer/check", json=request).json
    assert result["level"] == level
    assert reason is None and result["reasons"] == [] or reason in result["reasons"][0]
    assert payers[1]["name"] not in str(result)


def test_account_takeover_is_flagged_and_explained(client, payers):
    result = client.post("/api/payments", json=body(
        payers, to=250, amount_dzd=400_000, device_id="ATTACKER-1")).json
    assert result["decision"] in ("REVIEW", "BLOCK") and result["method"] == "transfer"
    assert any("account takeover" in r for r in result["reasons"])


def test_many_senders_to_one_account_are_flagged(client, payers):
    results = []
    for i in range(1, 6):
        results.append(client.post("/api/payments", json=body(
            payers, to=200, payer_id=f"P{i:04d}", device_id="D-0001",
            city=payers[i - 1]["home_city"], timestamp=f"2026-12-20T14:0{i}:00")).json)
    assert results[-1]["decision"] in ("REVIEW", "BLOCK")
    assert any("mule account" in r for r in results[-1]["reasons"])


def test_blacklisted_transfer_is_blocked_and_cannot_be_paid(client, payers):
    result = client.post("/api/payments", json=body(
        payers, beneficiary_id="SYN-ALG-9001-01")).json
    assert result["decision"] == "BLOCK" and result["payment"] is None


def test_approved_transfer_uses_the_same_secure_payment(client, payers):
    created = client.post("/api/payments", json=body(payers, to=2))
    result = created.json
    if result["decision"] != "APPROVE":  # held: an analyst clears it first
        client.post(f"/api/reviews/{result['transaction_id']}",
                    json={"analyst_id": "demo", "verdict": "LEGITIMATE"})
    url = f"/api/payments/{result['transaction_id']}/pay"
    request = {"payer_id": "P0001", "recipient_id": result["beneficiary_id"], "amount_dzd": 3000}
    assert client.post(url, json={**request, "amount_dzd": 30000}).status_code == 409
    assert client.post(url, json=request).json["payment"]["status"] == "MATCHED"
    assert client.post(url, json=request).status_code == 409


def test_form_choices_and_counts_by_method(client, payers):
    transfer = client.get("/api/options").json["transfer"]
    known = {a["id"] for a in transfer["accounts"]}
    assert set(transfer["contacts"]["P0001"]) <= known and transfer["usual"]["P0001"] > 0
    client.post("/api/payments", json=body(payers))
    assert client.get("/api/summary").json["by_method"] == {"qr": 0, "transfer": 1}


def test_each_method_has_its_own_results_and_input_checks(client, payers):
    qr, transfer = (client.get(f"/api/evaluation?method={m}").json for m in ("qr", "transfer"))
    assert transfer["method"] == "transfer" and transfer["payments"] != qr["payments"]
    assert client.get("/api/evaluation?method=cash").status_code == 400
    for change in ({"method": "cash"}, {"method": 5}, {"recipient_name": ""}):
        assert client.post("/api/payments", json=body(payers, **change)).status_code == 400


def test_qr_still_works_without_transfer_files(trained, payers, tmp_path):
    for path in trained.iterdir():
        if not path.name.startswith("transfer"):
            (tmp_path / path.name).symlink_to(path)
    client = client_for(tmp_path)
    assert client.get("/api/options").status_code == 200
    assert client.post("/api/payments", json=body(payers)).status_code == 503


def test_old_database_is_upgraded_without_losing_payments(trained, payers, tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE transactions (transaction_id VARCHAR(30) PRIMARY KEY, payer_id VARCHAR(20),
            merchant_id VARCHAR(20) NOT NULL, beneficiary_id VARCHAR(24),
            qr_destination VARCHAR(24) NOT NULL, amount_dzd INTEGER, timestamp DATETIME,
            device_id VARCHAR(20), city VARCHAR(60), latitude FLOAT, longitude FLOAT,
            merchant_verification_status VARCHAR(20) NOT NULL, merchant_category VARCHAR(40),
            payer_account_age_days INTEGER, is_fraud BOOLEAN, fraud_type VARCHAR(40),
            qr_session_id VARCHAR(36), created_at DATETIME DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO transactions VALUES ('LIVE-old', 'P0001', 'M0001', 'SYN-ALG-0001-01',
            'SYN-ALG-0001-01', 500, '2026-12-19 10:00:00.000000', 'D-0001', 'Constantine', 36.3,
            6.6, 'verified', 'restaurant', 100, 0, NULL, NULL, '2026-12-19 10:00:00');
    """)
    old.commit()
    old.close()
    client = client_for(trained, SQLALCHEMY_DATABASE_URI=f"sqlite:///{path}")
    assert client.post("/api/payments", json=body(payers)).status_code == 201
    rows = sqlite3.connect(path).execute(
        "SELECT transaction_id, method, amount_dzd FROM transactions ORDER BY timestamp").fetchall()
    assert rows[0] == ("LIVE-old", "qr", 500) and rows[1][1] == "transfer"
    assert (tmp_path / "old.db.before-upgrade.db").exists()


def test_phone_ending_tells_namesakes_apart(client, payers):
    right, wrong = phone_end("SYN-ALG-C0002-01"), phone_end("SYN-ALG-C0003-01")
    assert right != wrong
    recipient_two = recipient(payers, 2)
    check = lambda digits: client.post(
        "/api/transfer/check", json={**recipient_two, "recipient_phone_end": digits}).json
    assert check(right) == {"level": "verified", "reasons": []}
    assert check(wrong)["level"] == "warning" and "phone" in check(wrong)["reasons"][0]
    assert right not in str(check(wrong))  # the real digits are never shown

    held = client.post("/api/payments", json=body(payers, recipient_phone_end=wrong)).json
    assert held["decision"] == "REVIEW" and any("phone" in r for r in held["reasons"])
    for bad in ("12", "abcd", 1234):
        response = client.post("/api/payments", json=body(payers, recipient_phone_end=bad))
        assert response.status_code == 400
