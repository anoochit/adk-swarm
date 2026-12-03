"""Tests for the FastAPI server, ADK app discovery, compaction, storage URIs, and CORS."""

from fastapi.testclient import TestClient

from main import (
    ARTIFACT_SERVICE_URI,
    MEMORY_SERVICE_URI,
    SESSION_SERVICE_URI,
    app as fastapi_app,
)
from swarm import app as swarm_app, root_agent


def test_swarm_app_and_compaction():
    assert swarm_app.name == "swarm"
    assert root_agent.name == "coordinator"
    assert len(root_agent.sub_agents) > 0
    assert swarm_app.events_compaction_config is not None
    assert swarm_app.events_compaction_config.compaction_interval == 5
    assert swarm_app.events_compaction_config.overlap_size == 1


def test_storage_uris_configured():
    assert SESSION_SERVICE_URI.startswith("sqlite:///")
    assert MEMORY_SERVICE_URI.startswith("sqlite:///")
    assert ARTIFACT_SERVICE_URI.startswith("file:///")


def test_list_apps_and_session_lifecycle():
    client = TestClient(fastapi_app)
    res = client.get("/list-apps")
    assert res.status_code == 200
    assert "swarm" in res.json()

    create_res = client.post("/apps/swarm/users/pytest_user/sessions", json={})
    assert create_res.status_code == 200
    session_id = create_res.json()["id"]

    delete_res = client.delete(f"/apps/swarm/users/pytest_user/sessions/{session_id}")
    assert delete_res.status_code == 200


def test_cors_allows_localhost_and_any_domain():
    client = TestClient(fastapi_app)
    for origin in ("http://localhost:3000", "http://localhost:8000", "https://example.com"):
        res = client.options(
            "/list-apps",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == origin
