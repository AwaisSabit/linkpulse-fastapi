"""Incident lifecycle: open on failure, close on recovery."""


def _check(client, monitor_id):
    return client.post(f"/monitors/{monitor_id}/check").json()


def test_failure_opens_an_incident(client, make_monitor, fake_http):
    monitor = make_monitor()
    fake_http.status_code = 500
    _check(client, monitor["id"])
    incidents = client.get(f"/monitors/{monitor['id']}/incidents").json()
    assert len(incidents) == 1
    incident = incidents[0]
    assert incident["is_open"] is True
    assert incident["ended_at"] is None
    assert incident["duration_seconds"] is None
    assert incident["reason"]


def test_repeated_failures_keep_one_open_incident(client, make_monitor, fake_http):
    monitor = make_monitor()
    fake_http.status_code = 500
    _check(client, monitor["id"])
    _check(client, monitor["id"])
    _check(client, monitor["id"])
    incidents = client.get(f"/monitors/{monitor['id']}/incidents").json()
    assert len(incidents) == 1
    assert incidents[0]["is_open"] is True


def test_recovery_closes_incident_with_duration(client, make_monitor, fake_http):
    monitor = make_monitor()
    fake_http.status_code = 500
    _check(client, monitor["id"])
    fake_http.status_code = 200
    _check(client, monitor["id"])
    incidents = client.get(f"/monitors/{monitor['id']}/incidents").json()
    assert len(incidents) == 1
    incident = incidents[0]
    assert incident["is_open"] is False
    assert incident["ended_at"] is not None
    assert incident["duration_seconds"] is not None
    assert incident["duration_seconds"] >= 0


def test_second_outage_opens_a_new_incident(client, make_monitor, fake_http):
    monitor = make_monitor()
    fake_http.status_code = 500
    _check(client, monitor["id"])
    fake_http.status_code = 200
    _check(client, monitor["id"])
    fake_http.status_code = 503
    _check(client, monitor["id"])
    incidents = client.get(f"/monitors/{monitor['id']}/incidents").json()
    assert len(incidents) == 2
    states = sorted(i["is_open"] for i in incidents)
    assert states == [False, True]


def test_success_without_incident_creates_none(client, make_monitor):
    monitor = make_monitor()
    _check(client, monitor["id"])
    assert client.get(f"/monitors/{monitor['id']}/incidents").json() == []


def test_incident_state_filter(client, make_monitor, fake_http):
    monitor = make_monitor()
    fake_http.status_code = 500
    _check(client, monitor["id"])
    fake_http.status_code = 200
    _check(client, monitor["id"])  # closes incident one
    fake_http.status_code = 500
    _check(client, monitor["id"])  # opens incident two
    open_rows = client.get("/incidents", params={"state": "open"}).json()
    closed_rows = client.get("/incidents", params={"state": "closed"}).json()
    all_rows = client.get("/incidents", params={"state": "all"}).json()
    assert len(open_rows) == 1 and open_rows[0]["is_open"] is True
    assert len(closed_rows) == 1 and closed_rows[0]["is_open"] is False
    assert len(all_rows) == 2


def test_incidents_across_monitors_and_monitor_filter(client, make_monitor, fake_http):
    first = make_monitor(name="First", url="https://first.example.com/")
    second = make_monitor(name="Second", url="https://second.example.com/")
    fake_http.status_code = 500
    _check(client, first["id"])
    _check(client, second["id"])
    assert len(client.get("/incidents").json()) == 2
    filtered = client.get("/incidents", params={"monitor_id": first["id"]}).json()
    assert len(filtered) == 1
    assert filtered[0]["monitor_id"] == first["id"]


def test_incident_invalid_state_is_422(client):
    assert client.get("/incidents", params={"state": "pending"}).status_code == 422


def test_incidents_for_missing_monitor_is_404(client):
    assert client.get("/monitors/9999/incidents").status_code == 404
    assert client.get("/incidents", params={"monitor_id": 9999}).status_code == 404
