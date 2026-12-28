"""Tests for the ops dashboard: static page, telemetry APIs, and MCP redaction."""

from fastapi.testclient import TestClient

from main import _redact_mcp_headers, app as fastapi_app

EXPECTED_AGENT_COUNT = 22  # agents declared in swarm/config/swarm_config.yaml


def test_dashboard_serves_html():
    client = TestClient(fastapi_app)
    res = client.get("/dashboard")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")
    body = res.text
    assert "<title>ADK Agent Swarm — Ops Dashboard</title>" in body
    # Self-contained: no external <script>/<link> resources or CDN imports
    assert "<script src=" not in body
    assert "<link rel=" not in body
    assert "cdn." not in body
    assert "unpkg.com" not in body
    assert "jsdelivr" not in body


def test_summary_counts_match_roster():
    client = TestClient(fastapi_app)
    summary = client.get("/api/swarm/summary").json()
    roster = client.get("/api/swarm/roster").json()

    assert summary["root_agent"] == "coordinator"
    assert summary["agent_count"] == len(roster["agents"])
    assert summary["agent_count"] >= EXPECTED_AGENT_COUNT
    assert summary["tool_count"] > 0
    assert summary["default_model"]
    assert isinstance(summary["fallback_models"], list)
    assert isinstance(summary["auto_fallback"], bool)


def test_roster_contains_root_coordinator():
    client = TestClient(fastapi_app)
    data = client.get("/api/swarm/roster").json()

    coordinator = next(a for a in data["agents"] if a["name"] == "coordinator")
    assert coordinator["is_root"] is True
    assert coordinator["model"]
    assert coordinator["tools"]

    # Every non-root agent is a specialist with a role
    for agent in data["agents"]:
        assert agent["name"]
        assert agent["role"]
        if agent["name"] != "coordinator":
            assert agent["is_root"] is False
    assert data["root_agent"] == "coordinator"


def test_skills_endpoint_discovers_packaged_skills():
    client = TestClient(fastapi_app)
    data = client.get("/api/swarm/skills").json()
    names = {s["name"] for s in data["skills"]}

    assert "market-research" in names
    assert "slidev-presentation" in names
    for skill in data["skills"]:
        assert skill["path"].endswith("SKILL.md")
        assert skill["description"]


def test_mcp_endpoint_returns_servers_without_secrets():
    client = TestClient(fastapi_app)
    data = client.get("/api/swarm/mcp").json()

    assert "fetch" in data["mcpServers"]
    raw = data["mcpServers"]["fetch"]
    assert raw["command"] == "uvx"

    # No Authorization / secret header values may ever be exposed
    serialized = str(data)
    assert "Authorization" not in serialized
    assert "authorization" not in serialized
    assert "Bearer " not in serialized


def test_redact_mcp_headers_masks_auth_like_keys():
    config = {
        "mcpServers": {
            "remote": {
                "url": "https://example.invalid/mcp",
                "headers": {
                    "Authorization": "Bearer super-secret",
                    "X-API-Key": "abc123",
                    "X-Trace-Id": "visible-ok",
                    "Cookie": "session=1",
                    "api_key": "zzz",
                },
            }
        }
    }
    redacted = _redact_mcp_headers(config)
    headers = redacted["mcpServers"]["remote"]["headers"]

    assert headers["Authorization"] == "***REDACTED***"
    assert headers["X-API-Key"] == "***REDACTED***"
    assert headers["Cookie"] == "***REDACTED***"
    assert headers["api_key"] == "***REDACTED***"
    # Non-secret headers survive untouched
    assert headers["X-Trace-Id"] == "visible-ok"
    # And the secret values are gone from the tree entirely
    assert "super-secret" not in str(redacted)
    assert "abc123" not in str(redacted)


def test_dashboard_not_shadowed_by_dev_ui_mount():
    """ADK mounts /dev-ui/ — /dashboard must still resolve to our page."""
    client = TestClient(fastapi_app)
    res = client.get("/dashboard")
    assert res.status_code == 200
    assert "ADK Agent Swarm" in res.text


def test_wiki_graph_endpoint():
    client = TestClient(fastapi_app)
    data = client.get("/api/wiki/graph").json()
    ids = {n["id"] for n in data["nodes"]}
    assert "entities/9router" in ids
    assert "index" in ids
    for n in data["nodes"]:
        assert n["type"] in {"entity", "concept", "source", "synthesis", "meta"}
        assert n["path"].endswith(".md")
    for e in data["edges"]:
        assert e["source"] in ids and e["target"] in ids
        assert e["source"] != e["target"]
    indexed = {e["target"] for e in data["edges"] if e["source"] == "index"}
    assert "concepts/model_routing_proxies" in indexed


def test_default_cors_excludes_wildcard():
    from main import DEFAULT_ALLOWED_ORIGINS

    assert "*" not in DEFAULT_ALLOWED_ORIGINS


def test_api_key_auth_middleware(monkeypatch):
    client = TestClient(fastapi_app)
    monkeypatch.setenv("SWARM_API_KEY", "test-secret-key")

    assert client.get("/api/swarm/roster").status_code == 401
    assert client.get("/api/swarm/roster", headers={"X-API-Key": "wrong"}).status_code == 401
    assert (
        client.get("/api/swarm/roster", headers={"Authorization": "Bearer test-secret-key"}).status_code
        == 200
    )
    assert client.get("/api/swarm/roster", headers={"X-API-Key": "test-secret-key"}).status_code == 200
