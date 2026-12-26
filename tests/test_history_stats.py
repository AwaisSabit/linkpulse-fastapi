"""Check history, latest check, and uptime statistics."""


def _check(client, monitor_id):
    response = client.post(f"/monitors/{monitor_id}/check")
    assert response.status_code == 200
    return response.json()


def test_history_pagination(client, make_monitor):
    monitor = make_monitor()
    for _ in range(5):
        _check(client, monitor["id"])
    page_one = client.get(
        f"/monitors/{monitor['id']}/checks", params={"limit": 2, "offset": 0}
    ).json()
    page_two = client.get(
        f"/monitors/{monitor['id']}/checks", params={"limit": 2, "offset": 2}
    ).json()
    assert len(page_one) == 2 and len(page_two) == 2
    ids = [c["id"] for c in page_one + page_two]
    assert len(set(ids)) == 4  # no overlap between pages


def test_history_status_filter(client, make_monitor, fake_http):
    monitor = make_monitor()
    _check(client, monitor["id"])  # up
    fake_http.status_code = 500
    _check(client, monitor["id"])  # down
    _check(client, monitor["id"])  # down
    ups = client.get(f"/monitors/{monitor['id']}/checks", params={"status": "up"}).json()
    downs = client.get(
        f"/monitors/{monitor['id']}/checks", params={"status": "down"}
    ).json()
    assert len(ups) == 1
    assert len(downs) == 2
    assert all(c["status"] == "down" for c in downs)


def test_history_invalid_status_filter_is_422(client, make_monitor):
    monitor = make_monitor()
    response = client.get(
        f"/monitors/{monitor['id']}/checks", params={"status": "sideways"}
    )
    assert response.status_code == 422


def test_history_for_missing_monitor_is_404(client):
    assert client.get("/monitors/9999/checks").status_code == 404


def test_latest_check(client, make_monitor, fake_http):
    monitor = make_monitor()
    _check(client, monitor["id"])
    fake_http.status_code = 500
    latest = _check(client, monitor["id"])
    response = client.get(f"/monitors/{monitor['id']}/checks/latest")
    assert response.status_code == 200
    assert response.json()["id"] == latest["id"]
    assert response.json()["status"] == "down"


def test_latest_check_before_any_check_is_404(client, make_monitor):
    monitor = make_monitor()
    response = client.get(f"/monitors/{monitor['id']}/checks/latest")
    assert response.status_code == 404
    assert "not been checked" in response.json()["detail"]


def test_stats_before_any_check(client, make_monitor):
    monitor = make_monitor()
    body = client.get(f"/monitors/{monitor['id']}/stats").json()
    assert body["current_status"] == "unknown"
    assert body["total_checks"] == 0
    assert body["uptime_percentage"] is None
    assert body["average_response_time_ms"] is None
    assert body["last_checked_at"] is None
    assert body["consecutive_failures"] == 0


def test_stats_uptime_percentage(client, make_monitor, fake_http):
    monitor = make_monitor()
    for _ in range(3):
        _check(client, monitor["id"])  # up x3
    fake_http.status_code = 500
    _check(client, monitor["id"])  # down x1
    body = client.get(f"/monitors/{monitor['id']}/stats").json()
    assert body["total_checks"] == 4
    assert body["up_checks"] == 3
    assert body["down_checks"] == 1
    assert body["uptime_percentage"] == 75.0
    assert body["current_status"] == "down"
    assert body["average_response_time_ms"] is not None
    assert body["last_checked_at"] is not None


def test_stats_consecutive_failures_resets_on_recovery(client, make_monitor, fake_http):
    monitor = make_monitor()
    fake_http.status_code = 500
    _check(client, monitor["id"])
    _check(client, monitor["id"])
    _check(client, monitor["id"])
    body = client.get(f"/monitors/{monitor['id']}/stats").json()
    assert body["consecutive_failures"] == 3
    fake_http.status_code = 200
    _check(client, monitor["id"])
    body = client.get(f"/monitors/{monitor['id']}/stats").json()
    assert body["consecutive_failures"] == 0
    assert body["current_status"] == "up"


def test_stats_windows_are_accepted(client, make_monitor):
    monitor = make_monitor()
    _check(client, monitor["id"])
    for window in ("24h", "7d", "30d", "all"):
        response = client.get(
            f"/monitors/{monitor['id']}/stats", params={"window": window}
        )
        assert response.status_code == 200, window
        assert response.json()["window"] == window
        assert response.json()["total_checks"] == 1


def test_stats_invalid_window_is_422(client, make_monitor):
    monitor = make_monitor()
    response = client.get(
        f"/monitors/{monitor['id']}/stats", params={"window": "last-year"}
    )
    assert response.status_code == 422


def test_stats_for_missing_monitor_is_404(client):
    assert client.get("/monitors/9999/stats").status_code == 404
