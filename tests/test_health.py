"""Health, root, and OpenAPI surface."""


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "linkpulse"
    assert body["version"]


def test_root_points_to_docs_and_status(client):
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["docs"] == "/docs"
    assert body["health"] == "/health"
    assert body["status"] == "/status"


def test_openapi_schema_lists_main_paths(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    for path in (
        "/health",
        "/monitors",
        "/monitors/{monitor_id}",
        "/monitors/{monitor_id}/check",
        "/monitors/check-all",
        "/monitors/{monitor_id}/checks",
        "/monitors/{monitor_id}/stats",
        "/status",
        "/incidents",
    ):
        assert path in paths, path


def test_unknown_route_is_404(client):
    assert client.get("/no-such-route").status_code == 404


def test_status_of_empty_system_is_unknown(client):
    response = client.get("/status")
    assert response.status_code == 200
    body = response.json()
    assert body["total_monitors"] == 0
    assert body["overall"] == "unknown"
    assert body["open_incidents"] == 0
