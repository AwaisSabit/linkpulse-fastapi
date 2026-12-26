"""Running checks: success, failure, and error classification."""

import httpx


def test_check_success_records_up(client, make_monitor, fake_http):
    fake_http.status_code = 200
    monitor = make_monitor()
    response = client.post(f"/monitors/{monitor['id']}/check")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "up"
    assert body["http_status_code"] == 200
    assert body["response_time_ms"] is not None
    assert body["error_type"] is None
    assert body["error_message"] is None
    assert body["monitor_id"] == monitor["id"]
    assert body["checked_at"]


def test_check_unexpected_status_is_down(client, make_monitor, fake_http):
    fake_http.status_code = 503
    monitor = make_monitor()
    body = client.post(f"/monitors/{monitor['id']}/check").json()
    assert body["status"] == "down"
    assert body["http_status_code"] == 503
    assert body["error_type"] == "unexpected_status"
    assert "503" in body["error_message"]


def test_check_accepts_any_expected_code(client, make_monitor, fake_http):
    fake_http.status_code = 204
    monitor = make_monitor(expected_status_codes=[200, 204])
    body = client.post(f"/monitors/{monitor['id']}/check").json()
    assert body["status"] == "up"


def test_check_timeout_is_classified(client, make_monitor, fake_http):
    fake_http.exception = httpx.ConnectTimeout("timed out")
    monitor = make_monitor()
    body = client.post(f"/monitors/{monitor['id']}/check").json()
    assert body["status"] == "down"
    assert body["http_status_code"] is None
    assert body["error_type"] == "timeout"


def test_check_dns_failure_is_classified(client, make_monitor, fake_http):
    fake_http.exception = httpx.ConnectError(
        "[Errno -2] Name or service not known"
    )
    monitor = make_monitor()
    body = client.post(f"/monitors/{monitor['id']}/check").json()
    assert body["status"] == "down"
    assert body["error_type"] == "dns"


def test_check_connection_failure_is_classified(client, make_monitor, fake_http):
    fake_http.exception = httpx.ConnectError("Connection refused")
    monitor = make_monitor()
    body = client.post(f"/monitors/{monitor['id']}/check").json()
    assert body["status"] == "down"
    assert body["error_type"] == "connection"


def test_check_other_network_error_is_classified(client, make_monitor, fake_http):
    fake_http.exception = httpx.ReadError("connection reset by peer")
    monitor = make_monitor()
    body = client.post(f"/monitors/{monitor['id']}/check").json()
    assert body["status"] == "down"
    assert body["error_type"] == "network"


def test_check_invalid_url_error_is_classified(client, make_monitor, fake_http):
    fake_http.exception = httpx.InvalidURL("Invalid port: ':1]'")
    monitor = make_monitor()
    body = client.post(f"/monitors/{monitor['id']}/check").json()
    assert body["status"] == "down"
    assert body["error_type"] == "network"
    assert "proxy" in body["error_message"]


def test_check_missing_monitor_is_404(client):
    assert client.post("/monitors/9999/check").status_code == 404


def test_check_uses_configured_method_and_user_agent(client, make_monitor, fake_http):
    monitor = make_monitor(method="HEAD")
    client.post(f"/monitors/{monitor['id']}/check")
    assert len(fake_http.requests) == 1
    request = fake_http.requests[0]
    assert request.method == "HEAD"
    assert "LinkPulse" in request.headers["user-agent"]


def test_check_disabled_monitor_manually_is_allowed(client, make_monitor):
    monitor = make_monitor(enabled=False)
    response = client.post(f"/monitors/{monitor['id']}/check")
    assert response.status_code == 200
    assert response.json()["status"] == "up"


def test_check_all_checks_only_enabled(client, make_monitor, fake_http):
    make_monitor(name="Enabled one")
    make_monitor(name="Enabled two")
    make_monitor(name="Disabled", enabled=False)
    response = client.post("/monitors/check-all")
    assert response.status_code == 200
    body = response.json()
    assert body["checked"] == 2
    assert body["up"] == 2
    assert body["down"] == 0
    assert len(body["results"]) == 2


def test_check_all_mixed_results(client, make_monitor, fake_http):
    make_monitor(name="Good", url="https://good.example.com/")
    make_monitor(name="Bad", url="https://bad.example.com/")
    fake_http.by_host = {"bad.example.com": 500}
    body = client.post("/monitors/check-all").json()
    assert body["checked"] == 2
    assert body["up"] == 1
    assert body["down"] == 1


def test_check_all_with_no_monitors(client):
    body = client.post("/monitors/check-all").json()
    assert body == {"checked": 0, "up": 0, "down": 0, "results": []}


def test_each_check_is_recorded(client, make_monitor, fake_http):
    monitor = make_monitor()
    client.post(f"/monitors/{monitor['id']}/check")
    fake_http.status_code = 500
    client.post(f"/monitors/{monitor['id']}/check")
    history = client.get(f"/monitors/{monitor['id']}/checks").json()
    assert len(history) == 2
    assert history[0]["status"] == "down"  # newest first
    assert history[1]["status"] == "up"
