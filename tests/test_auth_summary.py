"""API-key protection, status summary, and the seed script."""

from app.config import Settings
from scripts.seed import seed

KEY = {"X-API-Key": "test-secret-key"}


def test_writes_are_open_when_no_key_is_configured(client):
    response = client.post(
        "/monitors", json={"name": "Open", "url": "https://example.com/"}
    )
    assert response.status_code == 201


def test_write_without_key_is_401_when_key_is_configured(auth_client):
    response = auth_client.post(
        "/monitors", json={"name": "Locked", "url": "https://example.com/"}
    )
    assert response.status_code == 401


def test_write_with_wrong_key_is_401(auth_client):
    response = auth_client.post(
        "/monitors",
        json={"name": "Locked", "url": "https://example.com/"},
        headers={"X-API-Key": "wrong-key"},
    )
    assert response.status_code == 401


def test_write_with_correct_key_succeeds(auth_client):
    response = auth_client.post(
        "/monitors",
        json={"name": "Locked", "url": "https://example.com/"},
        headers=KEY,
    )
    assert response.status_code == 201
    monitor_id = response.json()["id"]
    assert auth_client.post(f"/monitors/{monitor_id}/check").status_code == 401
    assert (
        auth_client.post(f"/monitors/{monitor_id}/check", headers=KEY).status_code
        == 200
    )
    assert auth_client.delete(f"/monitors/{monitor_id}").status_code == 401
    assert (
        auth_client.delete(f"/monitors/{monitor_id}", headers=KEY).status_code == 204
    )


def test_reads_stay_open_when_key_is_configured(auth_client):
    auth_client.post(
        "/monitors",
        json={"name": "Readable", "url": "https://example.com/"},
        headers=KEY,
    )
    assert auth_client.get("/monitors").status_code == 200
    assert auth_client.get("/status").status_code == 200
    assert auth_client.get("/health").status_code == 200


def test_summary_all_up_is_operational(client, make_monitor):
    first = make_monitor(name="First")
    second = make_monitor(name="Second")
    client.post(f"/monitors/{first['id']}/check")
    client.post(f"/monitors/{second['id']}/check")
    body = client.get("/status").json()
    assert body["total_monitors"] == 2
    assert body["enabled_monitors"] == 2
    assert body["up"] == 2
    assert body["down"] == 0
    assert body["unknown"] == 0
    assert body["overall"] == "operational"


def test_summary_mixed_is_degraded(client, make_monitor, fake_http):
    good = make_monitor(name="Good", url="https://good.example.com/")
    bad = make_monitor(name="Bad", url="https://bad.example.com/")
    make_monitor(name="Never checked")
    fake_http.by_host = {"bad.example.com": 500}
    client.post(f"/monitors/{good['id']}/check")
    client.post(f"/monitors/{bad['id']}/check")
    body = client.get("/summary").json()  # alias of /status
    assert body["up"] == 1
    assert body["down"] == 1
    assert body["unknown"] == 1
    assert body["open_incidents"] == 1
    assert body["overall"] == "degraded"


def test_summary_all_down(client, make_monitor, fake_http):
    monitor = make_monitor()
    fake_http.status_code = 500
    client.post(f"/monitors/{monitor['id']}/check")
    body = client.get("/status").json()
    assert body["down"] == 1
    assert body["overall"] == "down"


def test_seed_creates_sample_monitors_once(tmp_path):
    settings = Settings(database_url=f"sqlite:///{tmp_path}/seed.db")
    created, skipped = seed(settings)
    assert created == 3
    assert skipped == 0
    created_again, skipped_again = seed(settings)
    assert created_again == 0
    assert skipped_again == 3
