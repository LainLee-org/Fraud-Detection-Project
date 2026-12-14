from app import create_app


def test_health_ok():
    app = create_app("config.TestConfig")
    client = app.test_client()
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["simulation_mode"] is True


def test_unknown_route_returns_json_404():
    client = create_app("config.TestConfig").test_client()
    res = client.get("/api/nope")
    assert res.status_code == 404
    assert res.get_json()["error"] == "not_found"
