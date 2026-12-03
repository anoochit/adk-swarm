"""Tests for swarm tool submodules: artifacts, search, weather, and datetime."""

import json

import pytest
from google.adk.artifacts import InMemoryArtifactService
from google.adk.events import EventActions
from google.adk.sessions import Session
from google.adk.tools import ToolContext

from swarm.registry import SwarmRegistry
from swarm.tools import (
    create_swarm_tools,
    get_current_datetime,
    get_weather_forecast,
    serper_search,
)


def test_weather_and_datetime_tools():
    dt = get_current_datetime("UTC")
    assert dt["status"] == "success"
    assert "date" in dt
    assert "time" in dt
    assert dt["timezone"] == "UTC"

    dt_invalid = get_current_datetime("Invalid/TZ")
    assert dt_invalid["status"] == "warning"
    assert dt_invalid["timezone"] == "UTC"

    w = get_weather_forecast("London")
    assert w["status"] in ("success", "error")
    if w["status"] == "success":
        assert "temperature_C" in w
        assert "condition" in w


@pytest.mark.asyncio
async def test_artifact_tools():
    registry = SwarmRegistry()
    tools = {t.__name__: t for t in create_swarm_tools(registry)}
    save_tool = tools["save_file_as_artifact"]
    load_tool = tools["load_file_artifact"]
    list_tool = tools["list_session_artifacts"]

    artifact_service = InMemoryArtifactService()
    session = Session(id="test_session", app_name="test_app", user_id="test_user")

    class MockInvocationContext:
        def __init__(self, s, a):
            self.app_name = "test_app"
            self.user_id = "test_user"
            self.session = s
            self.artifact_service = a

    ctx = ToolContext(
        invocation_context=MockInvocationContext(session, artifact_service),
        event_actions=EventActions(),
    )

    save_res = await save_tool(
        filename="report.txt",
        content="Hello Artifact World",
        mime_type="text/plain",
        tool_context=ctx,
    )
    assert save_res["status"] == "success"
    assert save_res["filename"] == "report.txt"

    list_res = await list_tool(tool_context=ctx)
    assert list_res["status"] == "success"
    assert "report.txt" in list_res["artifacts"]

    load_res = await load_tool(filename="report.txt", tool_context=ctx)
    assert load_res["status"] == "success"
    assert load_res["content"] == "Hello Artifact World"


def test_serper_search_missing_key(monkeypatch):
    monkeypatch.delenv("SERPER_API_KEY", raising=False)
    res = serper_search("python adk")
    assert res["status"] == "error"
    assert "SERPER_API_KEY" in res["message"]


def test_serper_search_empty_query():
    res = serper_search("   ")
    assert res["status"] == "error"
    assert "Search query cannot be empty" in res["message"]


def test_serper_search_mocked_success(monkeypatch):
    monkeypatch.setenv("SERPER_API_KEY", "test_mock_serper_key")

    mock_response_data = {
        "organic": [
            {
                "title": "Google ADK Docs",
                "link": "https://google.github.io/adk",
                "snippet": "Official documentation for Google Agent Development Kit.",
                "position": 1,
            }
        ],
        "knowledgeGraph": {
            "title": "Agent Development Kit",
            "type": "Software",
            "description": "ADK is a framework for multi-agent systems.",
        },
        "peopleAlsoAsk": [
            {"question": "How to use ADK?", "snippet": "Install via pip or uv."}
        ],
    }

    class MockResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return json.dumps(mock_response_data).encode("utf-8")

    def mock_urlopen(req, timeout=10):
        assert req.get_header("X-api-key") == "test_mock_serper_key"
        return MockResponse()

    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen)

    res = serper_search("Google ADK", num_results=3)
    assert res["status"] == "success"
    assert res["query"] == "Google ADK"
    assert len(res["organic"]) == 1
    assert res["organic"][0]["title"] == "Google ADK Docs"
    assert res["knowledge_graph"]["title"] == "Agent Development Kit"
    assert len(res["people_also_ask"]) == 1
