"""End to end: submit payments, review a case, read the log and summary."""
import pytest

from app import create_app
from config import TestConfig
from scripts.generate_data import generate_dataset, write_transactions_csv
from scripts.registry_data import generate_registry, write_registry_csvs
from scripts.train_model import train


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    root = tmp_path_factory.mktemp("api")
    registry = generate_registry(seed=42)
    write_registry_csvs(registry, root)
    write_transactions_csv(generate_dataset(registry, seed=42, target_transactions=5000), root)
    train(root, root, root)
    return root


@pytest.fixture
def client(trained):
    class Config(TestConfig):
        DATASET_DIR = trained
        MODEL_DIR = trained
        THRESHOLD_REVIEW = None
        THRESHOLD_BLOCK = None

    return create_app(Config).test_client()


def body(**changes):
    return {"payer_id": "P0001", "merchant_id": "M0001", "beneficiary_id": "SYN-ALG-0001-01",
            "amount_dzd": 300, "device_id": "NEW-DEVICE", "city": "Constantine",
            "timestamp": "2026-12-20T14:00:00", **changes}


def test_burst_is_flagged_reviewed_and_logged(client):
    results = [client.post("/api/payments", json=body(timestamp=f"2026-12-20T14:0{i}:00")).json
               for i in range(4)]
    assert all(r["decision"] in ("REVIEW", "BLOCK") for r in results[2:])
    assert any("within 10 minutes" in reason for reason in results[-1]["reasons"])

    # An unregistered account is always queued or blocked.
    case = client.post("/api/payments", json=body(
        beneficiary_id="SYN-ALG-8000-01", timestamp="2026-12-20T18:00:00")).json
    assert case["decision"] in ("REVIEW", "BLOCK")
    before = client.get("/api/summary").json
    assert before["analyst_confirmed_fraud"] == 0 and before["flagged_by_system"] >= 3

    url = f"/api/reviews/{case['transaction_id']}"
    done = client.post(url, json={"analyst_id": "demo", "verdict": "CONFIRMED_FRAUD"})
    assert done.json["status"] == "CONFIRMED_FRAUD"
    assert client.post(url, json={"analyst_id": "demo", "verdict": "LEGITIMATE"}).status_code == 409
    assert case["transaction_id"] not in [c["transaction_id"] for c in client.get("/api/reviews").json]
    assert [e["actor"] for e in client.get("/api/log").json
            if e["transaction_id"] == case["transaction_id"]] == ["system", "demo"]
    assert client.get("/api/summary").json["analyst_confirmed_fraud"] == 1


def test_escalated_case_stays_in_queue(client):
    case = client.post("/api/payments", json=body(beneficiary_id="SYN-ALG-8000-01")).json
    url = f"/api/reviews/{case['transaction_id']}"
    if case["decision"] != "APPROVE":
        client.post(url, json={"analyst_id": "demo", "verdict": "ESCALATED", "note": "check"})
    assert case["transaction_id"] in [c["transaction_id"] for c in client.get("/api/reviews").json]


@pytest.mark.parametrize("change", [
    {"amount_dzd": -5}, {"amount_dzd": "300"}, {"amount_dzd": True}, {"payer_id": "nobody"},
    {"city": "Paris"}, {"timestamp": "2020-01-01T00:00:00"}, {"timestamp": "soon"},
    {"timestamp": "2026-12-20T14:00:00+01:00"}, {"device_id": ""},
])
def test_bad_input_is_rejected(client, change):
    response = client.post("/api/payments", json=body(**change))
    assert response.status_code == 400 and response.json["message"]
    assert client.get("/api/summary").json["payments"] == 0


def test_unknown_case_and_non_json(client):
    assert client.post("/api/payments", data="hello").status_code == 400
    assert client.post("/api/reviews/nope",
                       json={"analyst_id": "a", "verdict": "LEGITIMATE"}).status_code == 404


def test_form_options_payment_list_and_test_results(client):
    options = client.get("/api/options").json
    assert options["payers"][0]["devices"] and options["merchants"][0]["accounts"]
    client.post("/api/payments", json=body())
    assert len(client.get("/api/payments").json) == 1
    result = client.get("/api/evaluation").json
    assert 0 <= result["caught"] <= result["fraud"] and 0 <= result["review_at"] <= result["block_at"]
    recalls = [p["recall"] for p in result["curve"]["points"]]
    assert recalls == sorted(recalls) and all(0 <= r <= 1 for r in recalls)


def test_blocked_payment_is_listed_and_can_be_cleared(client):
    blocked = client.post("/api/payments", json=body(beneficiary_id="SYN-ALG-9001-01")).json
    assert blocked["status"] == "BLOCKED"
    assert [c["transaction_id"] for c in client.get("/api/reviews").json] == [blocked["transaction_id"]]
    done = client.post(f"/api/reviews/{blocked['transaction_id']}",
                       json={"analyst_id": "demo", "verdict": "LEGITIMATE"})
    assert done.json["status"] == "CLEARED_LEGITIMATE" and done.json["decision"] == "BLOCK"
    assert client.get("/api/reviews").json == []
    assert client.get("/api/summary").json["analyst_cleared_legitimate"] == 1
