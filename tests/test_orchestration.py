import pytest

from swarm.registry import SwarmRegistry
from swarm.tools.orchestration import create_orchestration_tools


@pytest.mark.asyncio
async def test_delegate_parallel_empty_and_validation():
    registry = SwarmRegistry()
    tools = {fn.__name__: fn for fn in create_orchestration_tools(registry)}
    delegate_parallel = tools["delegate_parallel"]

    empty_res = await delegate_parallel(tasks=[])
    assert empty_res["status"] == "error"

    invalid_res = await delegate_parallel(tasks=[{"agent_name": "missing"}])
    assert invalid_res["status"] == "partial_error"
    assert invalid_res["results"][0]["status"] == "error"
    assert "task_prompt" in invalid_res["results"][0]["message"]


@pytest.mark.asyncio
async def test_delegate_parallel_unknown_agents():
    registry = SwarmRegistry()
    tools = {fn.__name__: fn for fn in create_orchestration_tools(registry)}
    delegate_parallel = tools["delegate_parallel"]

    res = await delegate_parallel(
        tasks=[
            {"agent_name": "ghost_1", "task_prompt": "do A"},
            {"agent_name": "ghost_2", "task_prompt": "do B"},
        ]
    )
    assert res["status"] == "partial_error"
    assert len(res["results"]) == 2
    assert all(r["status"] == "error" for r in res["results"])
