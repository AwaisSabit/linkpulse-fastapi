"""Input validation: bad input is a clear 422, never a crash."""

import pytest


@pytest.mark.parametrize(
    "url",
    [
        "example.com",
        "ftp://example.com/",
        "https://",
        "https://user:secret@example.com/",
        "",
        "javascript:alert(1)",
    ],
)
def test_invalid_urls_are_rejected(client, url):
    response = client.post("/monitors", json={"name": "Bad", "url": url})
    assert response.status_code == 422


@pytest.mark.parametrize("url", ["http://example.com", "https://example.com/path?q=1"])
def test_valid_urls_are_accepted(client, url):
    response = client.post("/monitors", json={"name": f"Ok {url}", "url": url})
    assert response.status_code == 201


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", ""])
def test_unsupported_methods_are_rejected(client, method):
    response = client.post(
        "/monitors",
        json={"name": "Bad method", "url": "https://example.com/", "method": method},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("interval", [0, 9, 86401, -5])
def test_interval_out_of_bounds_is_rejected(client, interval):
    response = client.post(
        "/monitors",
        json={
            "name": "Bad interval",
            "url": "https://example.com/",
            "interval_seconds": interval,
        },
    )
    assert response.status_code == 422


@pytest.mark.parametrize("timeout", [0, 0.5, 61, -1])
def test_timeout_out_of_bounds_is_rejected(client, timeout):
    response = client.post(
        "/monitors",
        json={
            "name": "Bad timeout",
            "url": "https://example.com/",
            "timeout_seconds": timeout,
        },
    )
    assert response.status_code == 422


@pytest.mark.parametrize("codes", [[], [99], [600], [200, 1000]])
def test_expected_codes_are_validated(client, codes):
    response = client.post(
        "/monitors",
        json={
            "name": "Bad codes",
            "url": "https://example.com/",
            "expected_status_codes": codes,
        },
    )
    assert response.status_code == 422


def test_blank_name_is_rejected(client):
    response = client.post(
        "/monitors", json={"name": "   ", "url": "https://example.com/"}
    )
    assert response.status_code == 422


def test_missing_fields_are_rejected(client):
    assert client.post("/monitors", json={"name": "Only name"}).status_code == 422
    assert client.post("/monitors", json={}).status_code == 422


def test_name_whitespace_is_normalised(client):
    response = client.post(
        "/monitors", json={"name": "  My   Site  ", "url": "https://example.com/"}
    )
    assert response.status_code == 201
    assert response.json()["name"] == "My Site"


def test_patch_with_invalid_url_is_422(client, make_monitor):
    created = make_monitor()
    response = client.patch(f"/monitors/{created['id']}", json={"url": "not-a-url"})
    assert response.status_code == 422


def test_list_limit_bounds_are_validated(client):
    assert client.get("/monitors", params={"limit": 0}).status_code == 422
    assert client.get("/monitors", params={"limit": 501}).status_code == 422
    assert client.get("/monitors", params={"offset": -1}).status_code == 422
