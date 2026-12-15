"""End to end: submit payments, review a case, read the log and summary."""
import io

import cv2
import numpy as np
import pytest

from app import create_app, db
from app.models import PaymentLock
from app.methods.qr.code import make_payload
from config import TestConfig
from scripts.generate_data import generate_dataset, write_transactions_csv
from scripts.make_qr_samples import qr_image, samples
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


def png(image):
    return cv2.imencode(".png", image)[1].tobytes()


def upload(client, content, name="code.png", **fields):
    return client.post("/api/qr/decode", data={"image": (io.BytesIO(content), name), **fields},
                       content_type="multipart/form-data")


def test_qr_image_fills_the_payment(client):
    text = make_payload("M0001", "SYN-ALG-8000-01", 2500)
    response = upload(client, png(qr_image(text)))
    assert response.status_code == 200
    assert {k: v for k, v in response.json.items() if k != "check"} == {
        "merchant_id": "M0001", "beneficiary_id": "SYN-ALG-8000-01", "amount_dzd": 2500}


def test_qr_is_found_in_a_large_rotated_photo(client):
    photo = np.full((2400, 3200), 180, np.uint8)
    code = cv2.resize(qr_image(make_payload("M0001", "SYN-ALG-0001-01")), (900, 900),
                      interpolation=cv2.INTER_NEAREST)
    photo[700:1600, 1100:2000] = code
    turn = cv2.getRotationMatrix2D((1600, 1200), 12, 1)
    photo = cv2.warpAffine(photo, turn, (3200, 2400), borderValue=180)
    assert upload(client, png(photo)).json["beneficiary_id"] == "SYN-ALG-0001-01"


@pytest.mark.parametrize("content, name, message", [
    (png(np.full((200, 200), 255, np.uint8)), "blank.png", "No QR code"),
    (b"not an image", "code.png", "not a readable image"),
    (b"anything", "code.exe", "Use an image file"),
    (png(qr_image("https://example.com")), "link.png", "not a Sentinel demo"),
    (png(qr_image(make_payload("M9999", "SYN-ALG-0001-01"))), "m.png", "not in the registry"),
    (png(qr_image(make_payload("M0001", "SYN-ALG-0001-01", -5))), "a.png", "amount"),
])
def test_bad_qr_uploads_are_rejected(client, content, name, message):
    response = upload(client, content, name)
    assert response.status_code == 400 and message in response.json["message"]


def test_qr_upload_without_a_file(client):
    assert client.post("/api/qr/decode").status_code == 400


@pytest.mark.parametrize("sample, level, reason", [
    ("genuine_shop.png", "verified", None),
    ("fake_sticker.png", "danger", "does not belong"),
    ("altered_amount.png", "danger", "signature does not match"),
    ("other_city.png", "warning", "registered in Tlemcen"),
])
def test_scan_verdict_for_sample_codes(client, trained, sample, level, reason):
    content = png(qr_image(samples(trained)[sample]))
    result = upload(client, content, city="Constantine").json["check"]
    assert result["level"] == level
    assert reason is None and not result["reasons"] or any(reason in r for r in result["reasons"])


@pytest.mark.parametrize("payload, reason", [
    (make_payload("M0001", "SYN-ALG-0001-01", 2500), "not signed"),
    (make_payload("M0001", "SYN-ALG-0001-01", 2500, "wrong-key"), "signature does not match"),
    (make_payload("M0001", "SYN-ALG-9001-01", 2500, "wrong-key"), "blacklist"),
])
def test_unsigned_forged_and_blacklisted_codes_are_danger(client, payload, reason):
    result = upload(client, png(qr_image(payload))).json["check"]
    assert result["level"] == "danger" and any(reason in r for r in result["reasons"])


def test_failed_scan_stops_automatic_approval(client):
    content = png(qr_image(make_payload("M0001", "SYN-ALG-0001-01", 2500)))  # unsigned
    payment = body(device_id="D-0001", amount_dzd=2500)
    assert upload(client, content, payer_id="P0001").json["check"]["level"] == "danger"
    # Editing the amount afterwards does not escape it.
    result = client.post("/api/payments", json={**payment, "amount_dzd": 2400}).json
    assert result["decision"] in ("REVIEW", "BLOCK")
    assert any("failed the safety check" in r for r in result["reasons"])


def test_good_scan_clears_a_failed_one(client, trained):
    good = png(qr_image(samples(trained)["other_city.png"]))  # genuine, signed
    bad = png(qr_image(make_payload("M0001", "SYN-ALG-0001-01", 2500)))
    upload(client, bad, payer_id="P0001")
    upload(client, good, payer_id="P0001")
    result = client.post("/api/payments", json=body(device_id="D-0001")).json
    assert not any("safety check" in r for r in result["reasons"])


def approved(client):
    payment = client.post("/api/payments", json=body(device_id="D-0001", amount_dzd=2500)).json
    assert payment["decision"] == "APPROVE" and payment["payment"]["status"] == "READY"
    return payment


def pay(client, payment, **changes):
    return client.post(f"/api/payments/{payment['transaction_id']}/pay", json={
        "payer_id": payment["payer_id"], "recipient_id": payment["beneficiary_id"],
        "amount_dzd": payment["amount_dzd"], **changes})


def actions(client, payment):
    return [e["action"] for e in client.get("/api/log").json
            if e["transaction_id"] == payment["transaction_id"]]


def test_approved_payment_is_paid_once_and_matches(client):
    payment = approved(client)
    done = pay(client, payment)
    assert done.json["payment"] == {
        "status": "MATCHED", "debited_dzd": 2500, "received_dzd": 2500}
    again = pay(client, payment)
    assert again.status_code == 409 and "only once" in again.json["message"]
    assert actions(client, payment) == ["APPROVE", "PAYMENT_MATCHED", "PAYMENT_REJECTED"]


@pytest.mark.parametrize("change", [
    {"amount_dzd": 25000}, {"recipient_id": "SYN-ALG-8000-01"}, {"payer_id": "P0002"},
])
def test_details_changed_after_approval_are_rejected(client, change):
    payment = approved(client)
    response = pay(client, payment, **change)
    assert response.status_code == 409 and "changed after approval" in response.json["message"]
    # Nothing was paid, and the approved payment can still be sent unchanged.
    assert pay(client, payment).json["payment"]["status"] == "MATCHED"


def test_underpaid_recipient_is_a_mismatch(client):
    payment = approved(client)
    result = pay(client, payment, simulate="underpaid").json["payment"]
    assert result == {"status": "MISMATCH", "debited_dzd": 2500, "received_dzd": 2000}


def test_altered_saved_approval_is_rejected(client):
    payment = approved(client)
    with client.application.app_context():
        db.session.get(PaymentLock, payment["transaction_id"]).amount_dzd = 9
        db.session.commit()
    response = pay(client, payment, amount_dzd=9)
    assert response.status_code == 409 and "altered" in response.json["message"]


def test_blocked_payment_can_never_be_paid(client):
    blocked = client.post("/api/payments", json=body(beneficiary_id="SYN-ALG-9001-01")).json
    assert blocked["payment"] is None and pay(client, blocked).status_code == 409
    client.post(f"/api/reviews/{blocked['transaction_id']}",
                json={"analyst_id": "demo", "verdict": "LEGITIMATE"})
    assert pay(client, blocked).status_code == 409


def test_held_payment_can_be_paid_only_after_an_analyst_clears_it(client):
    unsigned = png(qr_image(make_payload("M0001", "SYN-ALG-0001-01", 2500)))
    upload(client, unsigned, payer_id="P0001")  # a failed scan holds the next payment
    held = client.post("/api/payments", json=body(device_id="D-0001", amount_dzd=2500)).json
    assert held["decision"] == "REVIEW" and held["payment"] is None
    assert pay(client, held).status_code == 409
    cleared = client.post(f"/api/reviews/{held['transaction_id']}",
                          json={"analyst_id": "demo", "verdict": "LEGITIMATE"}).json
    assert cleared["payment"]["status"] == "READY"
    assert pay(client, held).json["payment"]["status"] == "MATCHED"


def test_bad_pay_requests(client):
    payment = approved(client)
    assert pay(client, payment, amount_dzd="2500").status_code == 400
    assert pay(client, payment, simulate="steal").status_code == 400
    assert client.post("/api/payments/nope/pay", json={
        "payer_id": "P0001", "recipient_id": "x", "amount_dzd": 1}).status_code == 404


def paid(client, **changes):
    payment = approved(client) if not changes else client.post(
        "/api/payments", json=body(**changes)).json
    return pay(client, payment).json


def report(client, payment, **changes):
    return client.post(f"/api/payments/{payment['transaction_id']}/report", json={
        "payer_id": payment["payer_id"], "reason": "not_received", **changes})


def verdict(client, payment, **fields):
    return client.post(f"/api/reviews/{payment['transaction_id']}",
                       json={"analyst_id": "demo", "verdict": "CONFIRMED_FRAUD", **fields})


def test_report_opens_a_case_and_blocking_protects_the_next_customer(client):
    payment = paid(client)
    reported = report(client, payment)
    assert reported.json["status"] == "REPORTED" and reported.json["report"]["reason"]
    assert [c["transaction_id"] for c in client.get("/api/reviews").json] == [payment["transaction_id"]]
    assert client.get("/api/summary").json["flagged_by_system"] == 0  # the customer flagged it

    done = verdict(client, payment, block_account=True).json
    assert done["status"] == "CONFIRMED_FRAUD" and done["account_blocked"]
    later = client.post("/api/payments", json=body(
        device_id="D-0001", amount_dzd=2500, timestamp="2026-12-20T18:00:00")).json
    assert later["decision"] == "BLOCK" and any("blacklist" in r for r in later["reasons"])
    assert actions(client, payment)[-3:] == ["REPORTED", "CONFIRMED_FRAUD", "ACCOUNT_BLOCKED"]
    # The block survives a restart of the service.
    client.application.extensions.pop("risk")
    again = client.post("/api/payments", json=body(timestamp="2026-12-20T19:00:00")).json
    assert again["decision"] == "BLOCK"


def test_confirming_fraud_does_not_block_unless_the_analyst_says_so(client):
    payment = paid(client)
    report(client, payment)
    assert not verdict(client, payment).json["account_blocked"]


def test_approval_to_a_blocked_account_can_no_longer_be_paid(client):
    first = paid(client)
    waiting = client.post("/api/payments", json=body(
        device_id="D-0001", amount_dzd=2500, timestamp="2026-12-20T18:00:00")).json
    assert waiting["payment"]["status"] == "READY"
    report(client, first)
    verdict(client, first, block_account=True)
    response = pay(client, waiting)
    assert response.status_code == 409 and "blocked" in response.json["message"]


def test_reported_payment_can_be_cleared(client):
    payment = paid(client)
    report(client, payment)
    done = verdict(client, payment, verdict="LEGITIMATE").json
    assert done["status"] == "CLEARED_LEGITIMATE" and done["payment"]["status"] == "MATCHED"


def test_report_rules(client):
    unpaid = approved(client)
    assert report(client, unpaid).status_code == 409
    pay(client, unpaid)
    assert report(client, unpaid, payer_id="P0002").status_code == 404
    assert report(client, unpaid, reason="other").status_code == 400
    assert report(client, unpaid).status_code == 200
    assert report(client, unpaid).status_code == 409
    assert verdict(client, unpaid, verdict="LEGITIMATE", block_account=True).status_code == 400
    assert verdict(client, unpaid, block_account="yes").status_code == 400


@pytest.mark.parametrize("sample", ["review_unsigned_copy.png", "review_wrong_signature.png"])
# (the other unsigned samples use the same scan check)
def test_review_sample_codes_that_fail_the_scan_are_held(client, trained, sample):
    content = png(qr_image(samples(trained)[sample]))
    assert upload(client, content, payer_id="P0001", city="Constantine").json["check"]["level"] == "danger"
    result = client.post("/api/payments", json=body(
        merchant_id="M0002", beneficiary_id="SYN-ALG-0002-01", amount_dzd=4000, device_id="D-0001")).json
    assert result["decision"] in ("REVIEW", "BLOCK")


def test_new_phone_review_samples_are_genuine_codes(trained):
    texts = samples(trained)
    for name in ("review_new_phone_9000.png", "review_new_phone_12000.png",
                 "review_new_phone_shop2_9000.png"):
        assert '"sig"' in texts[name]


def test_summary_kpis_count_only_analyst_decisions(client):
    empty = client.get("/api/summary").json["kpis"]
    assert empty["flag_rate"] is None and empty["cleared_share"] is None
    assert empty["oldest_waiting_minutes"] is None and empty["signals"] == []

    cases = [client.post("/api/payments", json=body(
        beneficiary_id="SYN-ALG-8000-01", timestamp=f"2026-12-20T1{i}:00:00")).json
        for i in range(3)]
    held = [c for c in cases if c["decision"] in ("REVIEW", "BLOCK")]
    assert len(held) == 3
    client.post(f"/api/reviews/{held[0]['transaction_id']}",
                json={"analyst_id": "demo", "verdict": "CONFIRMED_FRAUD"})
    client.post(f"/api/reviews/{held[1]['transaction_id']}",
                json={"analyst_id": "demo", "verdict": "LEGITIMATE"})
    k = client.get("/api/summary").json["kpis"]
    assert k["decided"] == 2 and k["confirmed_share"] == 0.5 and k["cleared_share"] == 0.5
    assert k["flag_rate"] == 1.0
    assert k["median_minutes_to_decision"] is not None and k["median_minutes_to_decision"] >= 0
    assert k["oldest_waiting_minutes"] is not None or k["waiting"] == 0
    signal = {s["signal"]: s for s in k["signals"]}["Account not registered"]
    assert signal["flagged"] == 3 and signal["decided"] == 2 and signal["cleared"] == 1
    assert signal["cleared_share"] == 0.5


def test_kpi_money_breakdowns_and_actions(client):
    cases = [client.post("/api/payments", json=body(
        beneficiary_id="SYN-ALG-8000-01", amount_dzd=1000 + i,
        timestamp=f"2026-12-20T{10 + i}:00:00")).json for i in range(6)]
    for case in cases[:5]:  # five honest customers cleared, one case left waiting
        client.post(f"/api/reviews/{case['transaction_id']}",
                    json={"analyst_id": "demo", "verdict": "LEGITIMATE"})
    k = client.get("/api/summary").json["kpis"]
    assert k["money_dzd"] == {"flagged": sum(1000 + i for i in range(6)),
                              "confirmed_fraud": 0,
                              "cleared": sum(1000 + i for i in range(5)), "waiting": 1005}
    assert k["by_method"][0]["name"] == "qr" and k["by_method"][0]["cleared"] == 5
    assert k["by_city"][0]["name"] == "Constantine" and k["by_city"][0]["flagged"] == 6
    kinds = {(a["kind"], a.get("name")) for a in k["actions"]}
    assert ("few", None) in kinds and ("retune", "Account not registered") in kinds
    assert ("place", "Constantine") in kinds


def test_actions_recommend_by_thresholds():
    from app.services.risk import actions
    signal = lambda name, confirmed, cleared: {
        "signal": name, "decided": confirmed + cleared, "confirmed": confirmed,
        "cleared": cleared, "cleared_share": cleared / (confirmed + cleared)}
    result = actions(20, 45.0, [signal("A", 1, 9), signal("B", 9, 1), signal("C", 3, 3),
                                signal("D", 0, 2)], [])
    kinds = [(a["kind"], a.get("name")) for a in result]
    assert kinds == [("retune", "A"), ("keep", "B"), ("queue", None)]
    assert actions(20, 5.0, [], []) == []  # nothing to say when nothing is wrong
    assert actions(3, None, [], [])[0]["kind"] == "few"


def test_case_report_has_the_full_record_and_a_checkable_fingerprint(client):
    import hashlib
    import json

    held = client.post("/api/payments", json=body(
        beneficiary_id="SYN-ALG-8000-01", amount_dzd=4321, timestamp="2026-12-20T18:00:00")).json
    tid = held["transaction_id"]
    client.post(f"/api/reviews/{tid}", json={
        "analyst_id": "demo", "verdict": "CONFIRMED_FRAUD", "note": "account not in registry",
        "block_account": True})
    report = client.get(f"/api/payments/{tid}/case-report").json

    assert report["report_id"] == f"CR-{tid}" and "Synthetic" in report["data_label"]
    assert report["payment"]["amount_dzd"] == 4321
    assert report["payment"]["payer"]["id"] == "P0001" and report["payment"]["merchant"]["id"] == "M0001"
    assert report["decision"]["decision"] in ("REVIEW", "BLOCK") and report["decision"]["reasons"]
    assert report["decision"]["thresholds"]["review_at"] <= report["decision"]["thresholds"]["block_at"]
    assert [r["verdict"] for r in report["analyst_reviews"]] == ["CONFIRMED_FRAUD"]
    assert report["analyst_reviews"][0]["note"] == "account not in registry"
    assert report["account_block"]["account"] == "SYN-ALG-8000-01"
    actions = [e["action"] for e in report["timeline"]]
    assert actions[0] in ("REVIEW", "BLOCK") and "CONFIRMED_FRAUD" in actions
    assert all(e["transaction_id"] == tid for e in report["timeline"])
    assert "hmac" not in json.dumps(report).lower()  # no signing keys in a report

    # Anyone can recompute the fingerprint from the file.
    fingerprint = report.pop("fingerprint")
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert fingerprint["value"] == hashlib.sha256(canonical.encode()).hexdigest()
    report["payment"]["amount_dzd"] = 1  # a changed copy no longer matches
    changed = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert fingerprint["value"] != hashlib.sha256(changed.encode()).hexdigest()


def test_case_report_for_an_approved_payment_and_an_unknown_one(client):
    approved = client.post("/api/payments", json=body(device_id="D-0001")).json
    report = client.get(f"/api/payments/{approved['transaction_id']}/case-report").json
    assert report["decision"]["decision"] == "APPROVE" and report["analyst_reviews"] == []
    assert report["customer_report"] is None and report["account_block"] is None
    assert client.get("/api/payments/NOPE/case-report").status_code == 404
