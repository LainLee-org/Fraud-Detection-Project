"""Request limits, the phone-guessing lockout and response headers."""
from app.security import Window
from scripts.generate_transfers import phone_end
from tests.test_transfer import body, client_for, payers, recipient, trained  # noqa: F401


def test_window_counts_and_forgets(monkeypatch):
    now = [100.0]
    monkeypatch.setattr("app.security.time.monotonic", lambda: now[0])
    window = Window(2, 60)
    assert window.take("a") == 0 and window.take("a") == 0
    assert 0 < window.take("a") <= 61         # third one is refused, with a wait time
    assert window.take("b") == 0               # another client is unaffected
    now[0] += 61
    assert window.take("a") == 0               # the old events have expired


def test_api_requests_are_limited_but_health_is_not(trained):
    client = client_for(trained, RATE_LIMIT_PER_MINUTE=3)
    for _ in range(3):
        assert client.get("/api/nope").status_code == 404
    limited = client.get("/api/nope")
    assert limited.status_code == 429
    assert limited.json["error"] == "too_many_requests" and int(limited.headers["Retry-After"]) > 0
    assert client.get("/api/health").status_code == 200


def test_posts_have_a_lower_limit(trained):
    client = client_for(trained, RATE_LIMIT_WRITES_PER_MINUTE=2)
    statuses = [client.post("/api/nope", json={}).status_code for _ in range(3)]
    assert statuses == [404, 404, 429]
    assert client.get("/api/nope").status_code == 404   # reading is a separate, higher limit


def test_wrong_phone_endings_lock_the_account(trained, payers):
    client = client_for(trained, MAX_WRONG_PHONE_ENDINGS=3)
    right = phone_end("SYN-ALG-C0002-01")
    wrong = [d for d in ("0000", "1111", "2222", "3333") if d != right][:3]
    check = lambda digits, to=2: client.post(
        "/api/transfer/check", json={**recipient(payers, to), "recipient_phone_end": digits})
    for digits in wrong:
        assert check(digits).status_code == 200
    locked = check(right)                       # even the right digits are refused now
    assert locked.status_code == 429 and "wrong phone endings" in locked.json["message"]
    sent = client.post("/api/payments", json=body(payers, recipient_phone_end=right))
    assert sent.status_code == 429              # sending a payment cannot get around it
    # Another account, and a request without digits, are not affected.
    other = phone_end("SYN-ALG-C0003-01")
    assert check(other, to=3).status_code == 200
    assert client.post("/api/transfer/check", json=recipient(payers, 2)).status_code == 200


def test_right_phone_endings_never_lock(trained, payers):
    client = client_for(trained, MAX_WRONG_PHONE_ENDINGS=2)
    right = phone_end("SYN-ALG-C0002-01")
    for _ in range(5):
        res = client.post("/api/transfer/check", json={**recipient(payers, 2), "recipient_phone_end": right})
        assert res.status_code == 200


def test_security_headers(trained):
    res = client_for(trained).get("/api/health")
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Cache-Control"] == "no-store"
    assert "default-src 'none'" in res.headers["Content-Security-Policy"]
    assert client_for(trained).post("/api/health").status_code == 405
