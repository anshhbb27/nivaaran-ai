import pytest
from fastapi.testclient import TestClient

from app.db import Database
from app.main import COOKIE, create_app

HEADERS = {"X-Nivaaran-Request": "1"}
FORM = {
    "cluster": "water",
    "title": "Test pressure logs",
    "owner": "Water operations",
    "deadline": "2026-11-22",
}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Database(tmp_path / "test.sqlite3"))) as session:
        yield session


def test_health_openapi_pagination_and_filters(client):
    health = client.get("/api/health")
    assert health.json() == {"status": "ok", "dataset": "synthetic"}
    assert health.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in health.headers["content-security-policy"]
    assert "/api/interventions" in client.get("/openapi.json").json()["paths"]
    params = {"service": "water", "district": "Indore", "status": "Resolved", "size": 3}
    first = client.get("/api/grievances", params=params).json()
    second = client.get("/api/grievances", params={**params, "page": 2}).json()
    assert first["total"] > len(first["items"]) == 3
    assert not {item["id"] for item in first["items"]} & {
        item["id"] for item in second["items"]
    }
    assert all(
        item["service"] == "water" and item["status"] == "Resolved"
        for item in first["items"]
    )
    assert client.get("/api/grievances", params={"q": "पानी"}).json()["total"] > 0
    assert (
        client.get("/api/grievances", params={"q": "' OR 1=1 --"}).json()["total"] == 0
    )
    assert (
        client.get(
            "/api/grievances", params={"district": "'; DROP TABLE complaints;--"}
        ).json()["total"]
        == 0
    )
    assert client.get("/api/grievances").json()["total"] > 0


def test_validation_guard_and_structured_errors(client):
    for bad in (
        {"page": 0},
        {"size": 101},
        {"service": "Invalid Service"},
        {"q": "x" * 121},
    ):
        result = client.get("/api/grievances", params=bad)
        assert result.status_code == 422 and result.json()["fields"]
    assert client.post("/api/interventions", json=FORM).status_code == 403
    assert (
        client.post("/api/interventions", content="x", headers=HEADERS).status_code
        == 415
    )
    json_headers = {**HEADERS, "Content-Type": "application/json"}
    assert (
        client.post(
            "/api/interventions", content=b'{"bad', headers=json_headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/interventions", content=b"x" * 16_385, headers=json_headers
        ).status_code
        == 413
    )
    for deadline in (123456, "2026-02-30", "2026-11-22T00:00:00Z", "typo"):
        result = client.post(
            "/api/interventions", headers=HEADERS, json={**FORM, "deadline": deadline}
        )
        assert result.status_code == 422
    assert (
        client.post(
            "/api/interventions", headers=HEADERS, json={**FORM, "scope": "other"}
        ).status_code
        == 422
    )


def test_review_create_verify_and_isolate_workspaces(client):
    first = client.get("/api/analytics")
    assert (
        "HttpOnly" in first.headers["set-cookie"]
        and "SameSite=strict" in first.headers["set-cookie"]
    )
    assert first.headers["cache-control"] == "no-store"
    assert first.json()["total"] > 0
    token = client.cookies.get(COOKIE)
    response = client.put(
        "/api/clusters/water/hypotheses/shared",
        headers=HEADERS,
        json={"decision": "Accepted", "feedback": "Contact team@example.org"},
    )
    assert response.json()["feedback"] == "Contact [email masked]"
    assert client.get("/api/decisions").json()[0]["decision"] == "Accepted"
    create = client.post("/api/interventions", headers=HEADERS, json=FORM)
    assert create.status_code == 201
    item = create.json()
    endpoint = f"/api/interventions/{item['id']}"
    assert item["status"] == "Planned" and item["outcome"] is None
    assert (
        client.patch(endpoint, headers=HEADERS, json={"status": "Verified"}).status_code
        == 409
    )
    assert (
        client.patch(
            endpoint, headers=HEADERS, json={"status": "In progress"}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            endpoint, headers=HEADERS, json={"status": "Implemented"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            endpoint,
            headers=HEADERS,
            json={"status": "In progress", "completed": "2026-11-11"},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            endpoint,
            headers=HEADERS,
            json={"status": "Implemented", "completed": "2026-12-11"},
        ).status_code
        == 422
    )
    implemented = client.patch(
        endpoint,
        headers=HEADERS,
        json={"status": "Implemented", "completed": "2026-11-12"},
    )
    assert implemented.json()["outcome"]["complete"]
    assert implemented.json()["outcome"]["before"]["total"] > 0
    assert implemented.json()["outcome"]["after"]["total"] > 0
    verified = client.patch(
        endpoint,
        headers=HEADERS,
        json={"status": "Verified", "feedback": "Inspected, call 9876543210"},
    )
    assert verified.json()["feedback"] == "Inspected, call [phone masked]"
    assert verified.json()["completed"] == "2026-11-12"
    next_update = client.patch(endpoint, headers=HEADERS, json={"status": "Verified"})
    assert next_update.json()["feedback"] == "Inspected, call [phone masked]"
    client.cookies.clear()
    assert not client.get("/api/decisions").json()
    assert client.cookies.get(COOKIE) != token
    assert not any(row["editable"] for row in client.get("/api/interventions").json())
    assert (
        client.patch(endpoint, headers=HEADERS, json={"status": "Verified"}).status_code
        == 404
    )
    assert (
        client.patch(
            "/api/interventions/-1", headers=HEADERS, json={"status": "Verified"}
        ).status_code
        == 404
    )


def test_copilot_and_rate_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("NIVAARAN_RATE_LIMIT", "2")
    with TestClient(create_app(Database(tmp_path / "rate.sqlite3"))) as client:
        response = client.post(
            "/api/copilot",
            headers=HEADERS,
            json={"question": "Which suppliers are linked?"},
        )
        assert "SUP-014" in response.json()["evidence"][0]["label"]
        assert client.get("/api/interventions").is_success
        assert client.get("/api/interventions").status_code == 429
        assert client.get("/api/health").is_success


def test_cors_rejects_unlisted_origins(tmp_path, monkeypatch):
    monkeypatch.setenv("NIVAARAN_CORS", "https://allowed.example")
    with TestClient(create_app(Database(tmp_path / "cors.sqlite3"))) as client:
        assert (
            "access-control-allow-origin"
            not in client.get(
                "/api/health", headers={"Origin": "https://other.example"}
            ).headers
        )
        assert (
            client.get(
                "/api/health", headers={"Origin": "https://allowed.example"}
            ).headers["access-control-allow-origin"]
            == "https://allowed.example"
        )


def test_unseen_dataset_runs_all_engines_and_scoped_workflow(tmp_path, monkeypatch):
    from pathlib import Path

    monkeypatch.setenv(
        "NIVAARAN_DATASET", str(Path(__file__).parent / "fixtures" / "unseen.json")
    )
    with TestClient(create_app(Database(tmp_path / "unseen.sqlite3"))) as client:
        snapshot = client.get("/api/analytics").json()
        assert snapshot["as_of"] == "2027-02-16"
        assert snapshot["services"] == ["power", "water"]
        power = next(
            item for item in snapshot["clusters"] if item["service"] == "power"
        )
        assert power["district"] == "Sehore"
        assert power["count"] == 5
        assert power["recent"] == 4
        assert power["baseline"] == 0.25
        assert (
            power["hypotheses"][0]["title"]
            == "Possible fault involving Central transformer (XF-801)"
        )
        assert power["exposed"] == ["Hill Feeder"]
        assert {item["id"] for item in power["records"]} == {
            "NEW-D0",
            "NEW-D1",
            "NEW-D2",
        }
        assert {link["id"] for link in power["recurrences"]} == {
            "NEW-01",
            "NEW-02",
            "NEW-03",
        }
        assert next(
            item for item in snapshot["risks"] if item["location"] == "East Feeder"
        )["spike"]
        assert any(
            item["service"] == "water" and item["district"] == "Dewas"
            for item in snapshot["clusters"]
        )
        assert "Ujjain" in snapshot["districts"]
        assert (
            client.get(
                "/api/grievances", params={"service": "power", "district": "Sehore"}
            ).json()["total"]
            == 6
        )
        cluster = power["id"]
        decision = client.put(
            f"/api/clusters/{cluster}/hypotheses/shared",
            headers=HEADERS,
            json={"decision": "Accepted"},
        )
        assert decision.status_code == 200
        created = client.post(
            "/api/interventions", headers=HEADERS, json={**FORM, "cluster": cluster}
        )
        assert created.status_code == 201
        assert (
            created.json()["service"] == "power"
            and created.json()["district"] == "Sehore"
        )


def test_custom_dataset_rejects_invalid_records(tmp_path, monkeypatch):
    path = tmp_path / "invalid.json"
    path.write_text('{"grievances":[{"id":"bad"}],"dependencies":[]}')
    monkeypatch.setenv("NIVAARAN_DATASET", str(path))
    with pytest.raises(ValueError, match="Invalid synthetic dataset"):
        Database(tmp_path / "invalid.sqlite3").initialize()


def test_verified_completion_cannot_be_rewritten(client):
    action = client.post("/api/interventions", json=FORM, headers=HEADERS).json()
    endpoint = f"/api/interventions/{action['id']}"
    for update in (
        {"status": "In progress"},
        {"status": "Implemented", "completed": "2026-11-12"},
        {"status": "Verified", "feedback": "Evidence checked"},
    ):
        assert client.patch(endpoint, headers=HEADERS, json=update).status_code == 200
    rejected = client.patch(
        endpoint,
        headers=HEADERS,
        json={"status": "Verified", "completed": "2026-11-15"},
    )
    assert rejected.status_code == 409
    assert client.get("/api/interventions").json()[0]["completed"] == "2026-11-12"


def test_guard_times_out_slow_bodies_and_caps_streamed_chunks():
    import asyncio
    from app.security import ApiGuard

    async def exercise():
        async def unexpected(*_):
            pytest.fail("Oversized or stalled request reached the route")

        guard = ApiGuard(unexpected, body_timeout=0.005)
        scope = {
            "type": "http",
            "path": "/api/copilot",
            "method": "POST",
            "scheme": "https",
            "headers": [
                (b"x-nivaaran-request", b"1"),
                (b"content-type", b"application/json"),
            ],
        }
        responses = []

        async def send(message):
            responses.append(message)

        async def stalled():
            await asyncio.sleep(1)

        async def oversized():
            return {"type": "http.request", "body": b"x" * 16_385, "more_body": True}

        await guard(scope, stalled, send)
        assert responses[0]["status"] == 408
        assert b"strict-transport-security" in dict(responses[0]["headers"])
        responses.clear()
        await guard(scope, oversized, send)
        assert responses[0]["status"] == 413

    asyncio.run(exercise())
