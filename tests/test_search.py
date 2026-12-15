"""Tests for the Google Search AgentTool and researcher configuration."""

from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool

from swarm.agent import registry
from swarm.tools.search import create_google_search_tool


def test_create_google_search_tool():
    tool = create_google_search_tool()
    assert isinstance(tool, AgentTool)
    assert tool.agent.name == "google_search_agent"
    assert google_search in tool.agent.tools


def test_researcher_has_google_search_tool():
    researcher = registry.agents["researcher"]
    assert any(
        isinstance(t, AgentTool) and t.agent.name == "google_search_agent"
        for t in researcher.tools
    )
