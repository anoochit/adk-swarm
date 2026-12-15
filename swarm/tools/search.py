"""Web search tool powered by the Serper API (google.serper.dev)."""

import json
import os
from typing import Any
import urllib.request

from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool

load_dotenv()


def create_google_search_tool(model: str = "gemini-3.8-flash") -> AgentTool:
    """Create an AgentTool wrapping a dedicated Google Search agent.

    Gemini API does not allow mixing the built-in `google_search` tool with
    custom function-calling tools on the same agent, so we wrap it in an
    AgentTool for use by multi-tool agents like `researcher`.
    """
    search_agent = Agent(
        name="google_search_agent",
        model=model,
        description="Search the web using Google Search for up-to-date information and sources.",
        instruction=(
            "Use `google_search` to find accurate, up-to-date information for the query. "
            "Return concise, well-sourced results."
        ),
        tools=[google_search],
    )
    return AgentTool(agent=search_agent)


def serper_search(query: str, num_results: int = 5) -> dict[str, Any]:
    """Performs a web search using the Serper API (google.serper.dev).

    Args:
        query: Search query string.
        num_results: Number of organic search results to return (default: 5).
    """
    clean_query = query.strip()
    if not clean_query:
        return {"status": "error", "message": "Search query cannot be empty."}

    api_key = os.getenv("SERPER_API_KEY", "").strip()
    if not api_key:
        return {
            "status": "error",
            "message": "SERPER_API_KEY environment variable is missing. Please set SERPER_API_KEY in your .env file or environment.",
        }

    url = "https://google.serper.dev/search"
    payload = json.dumps({"q": clean_query, "num": max(1, min(num_results, 20))}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "X-API-KEY": api_key,
            "Content-Type": "application/json",
            "User-Agent": "ADK-Swarm/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        organic_results = [
            {
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet"),
                "position": item.get("position"),
            }
            for item in data.get("organic", [])
        ]

        output: dict[str, Any] = {
            "status": "success",
            "query": clean_query,
            "organic": organic_results,
        }

        if "knowledgeGraph" in data:
            kg = data["knowledgeGraph"]
            output["knowledge_graph"] = {
                "title": kg.get("title"),
                "type": kg.get("type"),
                "description": kg.get("description"),
            }

        if "peopleAlsoAsk" in data:
            output["people_also_ask"] = [
                {"question": q.get("question"), "snippet": q.get("snippet")}
                for q in data["peopleAlsoAsk"][:3]
            ]

        return output
    except Exception as e:
        return {
            "status": "error",
            "query": clean_query,
            "message": f"Serper API search failed: {e!s}",
        }
