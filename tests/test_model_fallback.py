"""
Tests for LLM dynamic runtime model switching and multi-tiered fallback in ADK Swarm.
"""
import asyncio
from pathlib import Path
from typing import Any
import pytest
import yaml

from google.adk.agents import Agent
from google.adk.models import BaseLlm, FallbackModel, LlmRequest, LlmResponse
from google.adk.runners import InMemoryRunner
from google.adk.tools import ToolContext
from google.genai import types
from google.genai.errors import APIError

from swarm.registry import SwarmRegistry
from swarm.tools.orchestration import create_orchestration_tools


class FailingLlm(BaseLlm):
    """Mock LLM that simulates an API rate limit or outage."""
    model: str = "failing-model"

    async def generate_content_async(self, request: LlmRequest, stream: bool = False):
        raise APIError(429, "Resource quota exceeded.")
        yield


class SuccessLlm(BaseLlm):
    """Mock LLM that returns a successful response."""
    model: str = "fallback-model"

    async def generate_content_async(self, request: LlmRequest, stream: bool = False):
        yield LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part(text="Successfully answered by fallback model.")],
            )
        )


def test_resolve_agent_model_auto_fallback():
    registry = SwarmRegistry(default_model="gemini-3.8-flash", auto_fallback=True)

    # Primary model differs from default -> should wrap in FallbackModel
    resolved = registry._resolve_agent_model("gemini-4-carbon")
    assert isinstance(resolved, FallbackModel)
    assert resolved.model == "gemini-4-carbon"
    assert [m if isinstance(m, str) else m.model for m in resolved.models] == [
        "gemini-4-carbon",
        "gemini-3.8-flash",
    ]

    # Primary model is the default -> no fallback needed unless defined
    resolved_default = registry._resolve_agent_model("gemini-3.8-flash")
    assert isinstance(resolved_default, str)
    assert resolved_default == "gemini-3.8-flash"


def test_resolve_agent_model_explicit_fallbacks():
    registry = SwarmRegistry(default_model="gemini-3.8-flash")
    resolved = registry._resolve_agent_model(
        "gemini-4-carbon",
        fallback_models=["gemini-2.5-pro", "gemini-2.5-flash"],
    )
    assert isinstance(resolved, FallbackModel)
    assert [m if isinstance(m, str) else m.model for m in resolved.models] == [
        "gemini-4-carbon",
        "gemini-2.5-pro",
        "gemini-2.5-flash",
    ]


def test_load_from_config_fallback_metadata(tmp_path: Path):
    cfg_file = tmp_path / "test_swarm.yaml"
    cfg_data = {
        "version": "1.0",
        "swarm": {
            "name": "test_swarm",
            "default_model": "gemini-3.8-flash",
            "fallback_models": ["gemini-3.8-flash", "gemini-2.5-flash"],
            "auto_fallback": True,
        },
        "agents": [
            {
                "name": "coordinator",
                "role": "Orchestrator",
                "is_root": True,
                "model": "gemini-4-neon",
                "instruction": "Coordinate",
            },
            {
                "name": "worker",
                "role": "Worker",
                "model": "gemini-3.8-flash",
                "instruction": "Work",
            },
        ],
    }
    cfg_file.write_text(yaml.dump(cfg_data), encoding="utf-8")

    registry = SwarmRegistry()
    registry.load_from_config(str(cfg_file))

    assert registry.default_model == "gemini-3.8-flash"
    assert registry.fallback_models == ["gemini-3.8-flash", "gemini-2.5-flash"]
    assert registry.auto_fallback is True

    coord = registry.get_agent("coordinator")
    assert isinstance(coord.model, FallbackModel)
    assert coord.model.model == "gemini-4-neon"

    worker = registry.get_agent("worker")
    assert isinstance(worker.model, FallbackModel)
    assert worker.model.model == "gemini-3.8-flash"
    assert [m if isinstance(m, str) else m.model for m in worker.model.models] == [
        "gemini-3.8-flash",
        "gemini-2.5-flash",
    ]

    roster = registry.list_agents()
    coord_entry = next(a for a in roster if a["name"] == "coordinator")
    assert coord_entry["model"] == "gemini-4-neon"
    assert "gemini-3.8-flash" in coord_entry["fallback_models"]


def test_set_agent_model_transient():
    registry = SwarmRegistry(default_model="gemini-3.8-flash")
    agent = Agent(name="tester", model="gemini-3.8-flash", instruction="Test")
    registry.agents["tester"] = agent

    res = registry.set_agent_model("tester", "gemini-2.5-flash")
    assert res["status"] == "success"
    assert res["model"] == "gemini-2.5-flash"
    assert res["persisted"] is False
    assert agent.model == "gemini-2.5-flash" or getattr(agent.model, "model", None) == "gemini-2.5-flash"


def test_set_agent_model_persist(tmp_path: Path):
    cfg_file = tmp_path / "swarm_config.yaml"
    cfg_data = {
        "version": "1.0",
        "swarm": {"default_model": "gemini-3.8-flash"},
        "agents": [
            {
                "name": "tester",
                "role": "Tester",
                "model": "gemini-3.8-flash",
                "instruction": "Test",
            }
        ],
    }
    cfg_file.write_text(yaml.dump(cfg_data), encoding="utf-8")

    registry = SwarmRegistry()
    registry.load_from_config(str(cfg_file))

    res = registry.set_agent_model(
        "tester",
        "gemini-2.5-pro",
        fallback_models=["gemini-2.5-flash"],
        persist=True,
    )
    assert res["status"] == "success"
    assert res["persisted"] is True

    # Check file was updated
    updated_data = yaml.safe_load(cfg_file.read_text(encoding="utf-8"))
    tester_entry = updated_data["agents"][0]
    assert tester_entry["model"] == "gemini-2.5-pro"
    assert tester_entry["fallback_models"] == ["gemini-2.5-flash"]


def test_set_agent_model_tool():
    registry = SwarmRegistry(default_model="gemini-3.8-flash")
    agent = Agent(name="tester", model="gemini-3.8-flash", instruction="Test")
    registry.agents["tester"] = agent

    tools = create_orchestration_tools(registry)
    set_model_fn = next(fn for fn in tools if fn.__name__ == "set_agent_model")

    result = set_model_fn("tester", "gemini-2.5-flash")
    assert result["status"] == "success"
    assert "tester" in result["message"]

    err = set_model_fn("unknown_agent", "gemini-2.5-flash")
    assert err["status"] == "error"


@pytest.mark.asyncio
async def test_fallback_model_transparent_failover():
    """Verifies that FallbackModel catches 429 and transparently returns fallback response."""
    fb = FallbackModel(models=[FailingLlm(), SuccessLlm()])
    req = LlmRequest(
        model="failing-model",
        contents=[types.Content(role="user", parts=[types.Part(text="hello")])],
    )

    responses = []
    async for resp in fb.generate_content_async(req):
        responses.append(resp)

    assert len(responses) == 1
    assert responses[0].content.parts[0].text == "Successfully answered by fallback model."


@pytest.mark.asyncio
async def test_delegate_to_agent_recovery():
    """Verifies that delegate_to_agent catches execution errors on primary model and recovers using default_model."""
    registry = SwarmRegistry(default_model="fallback-model")
    # Agent starts with a failing primary model
    failing_agent = Agent(
        name="flaky_agent",
        model=FailingLlm(),
        instruction="Answer questions",
    )
    registry.agents["flaky_agent"] = failing_agent

    tools = create_orchestration_tools(registry)
    delegate_fn = next(fn for fn in tools if fn.__name__ == "delegate_to_agent")

    # In our test, default_model is a model name, but let's mock agent.model switch to SuccessLlm()
    registry.default_model = SuccessLlm()

    res = await delegate_fn("flaky_agent", "Please answer this.")
    assert res["status"] == "success"
    assert res["agent"] == "flaky_agent"
    assert "Successfully answered by fallback model." in res["output"]
    assert res.get("model_fallback_recovered") is True
    assert "fell back and recovered" in res.get("fallback_note", "")
