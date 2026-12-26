"""Monitor CRUD behaviour."""


def test_create_monitor_applies_defaults(client):
    response = client.post(
        "/monitors", json={"name": "Homepage", "url": "https://example.com/"}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["id"] >= 1
    assert body["method"] == "GET"
    assert body["expected_status_codes"] == [200]
    assert body["interval_seconds"] == 300
    assert body["timeout_seconds"] == 10.0
    assert body["enabled"] is True
    assert body["tags"] == []
    assert body["created_at"] and body["updated_at"]


def test_create_monitor_with_all_fields(client):
    response = client.post(
        "/monitors",
        json={
            "name": "API health",
            "url": "https://api.example.com/health",
            "method": "head",
            "expected_status_codes": [200, 204, 200],
            "interval_seconds": 60,
            "timeout_seconds": 3,
            "enabled": False,
            "tags": ["API", " critical ", "api"],
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["method"] == "HEAD"  # normalised to upper case
    assert body["expected_status_codes"] == [200, 204]  # duplicates dropped
    assert body["tags"] == ["api", "critical"]  # lower-cased, de-duplicated
    assert body["enabled"] is False


def test_duplicate_name_is_conflict(client, make_monitor):
    make_monitor(name="Homepage")
    response = client.post(
        "/monitors", json={"name": "Homepage", "url": "https://example.org/"}
    )
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_same_url_under_two_names_is_allowed(client, make_monitor):
    make_monitor(name="One", url="https://example.com/")
    second = make_monitor(name="Two", url="https://example.com/")
    assert second["name"] == "Two"


def test_get_monitor(client, make_monitor):
    created = make_monitor(name="Homepage")
    response = client.get(f"/monitors/{created['id']}")
    assert response.status_code == 200
    assert response.json()["name"] == "Homepage"


def test_get_missing_monitor_is_404(client):
    response = client.get("/monitors/9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Monitor not found"


def test_list_monitors_sorted_by_name(client, make_monitor):
    make_monitor(name="Zebra")
    make_monitor(name="Alpha")
    make_monitor(name="Middle")
    names = [m["name"] for m in client.get("/monitors").json()]
    assert names == ["Alpha", "Middle", "Zebra"]


def test_list_monitors_enabled_filter(client, make_monitor):
    make_monitor(name="On", enabled=True)
    make_monitor(name="Off", enabled=False)
    enabled = client.get("/monitors", params={"enabled": True}).json()
    disabled = client.get("/monitors", params={"enabled": False}).json()
    assert [m["name"] for m in enabled] == ["On"]
    assert [m["name"] for m in disabled] == ["Off"]


def test_list_monitors_tag_filter(client, make_monitor):
    make_monitor(name="Web", tags=["website"])
    make_monitor(name="Api", tags=["api"])
    rows = client.get("/monitors", params={"tag": "API"}).json()
    assert [m["name"] for m in rows] == ["Api"]


def test_list_monitors_search(client, make_monitor):
    make_monitor(name="Homepage", url="https://example.com/")
    make_monitor(name="Docs", url="https://docs.example.org/")
    by_name = client.get("/monitors", params={"q": "home"}).json()
    by_url = client.get("/monitors", params={"q": "docs.example"}).json()
    assert [m["name"] for m in by_name] == ["Homepage"]
    assert [m["name"] for m in by_url] == ["Docs"]


def test_list_monitors_pagination(client, make_monitor):
    for name in ("A", "B", "C", "D"):
        make_monitor(name=name)
    page = client.get("/monitors", params={"limit": 2, "offset": 2}).json()
    assert [m["name"] for m in page] == ["C", "D"]


def test_patch_monitor_updates_selected_fields(client, make_monitor):
    created = make_monitor(name="Homepage", interval_seconds=300)
    response = client.patch(
        f"/monitors/{created['id']}",
        json={"interval_seconds": 60, "enabled": False},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["interval_seconds"] == 60
    assert body["enabled"] is False
    assert body["name"] == "Homepage"  # untouched fields stay


def test_patch_missing_monitor_is_404(client):
    response = client.patch("/monitors/9999", json={"enabled": False})
    assert response.status_code == 404


def test_patch_with_no_fields_is_422(client, make_monitor):
    created = make_monitor()
    response = client.patch(f"/monitors/{created['id']}", json={})
    assert response.status_code == 422


def test_patch_name_to_existing_name_is_conflict(client, make_monitor):
    make_monitor(name="First")
    second = make_monitor(name="Second")
    response = client.patch(f"/monitors/{second['id']}", json={"name": "First"})
    assert response.status_code == 409


def test_delete_monitor(client, make_monitor):
    created = make_monitor()
    response = client.delete(f"/monitors/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/monitors/{created['id']}").status_code == 404


def test_delete_missing_monitor_is_404(client):
    assert client.delete("/monitors/9999").status_code == 404


def test_delete_removes_history(client, make_monitor):
    created = make_monitor()
    client.post(f"/monitors/{created['id']}/check")
    assert len(client.get(f"/monitors/{created['id']}/checks").json()) == 1
    client.delete(f"/monitors/{created['id']}")
    assert client.get(f"/monitors/{created['id']}/checks").status_code == 404
