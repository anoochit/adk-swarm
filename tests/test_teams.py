"""Tests for Agent Teams support in SwarmRegistry and orchestration tools."""

from pathlib import Path
import pytest
import yaml
from google.adk.agents import Agent, LoopAgent, ParallelAgent, SequentialAgent

from swarm.registry import SwarmRegistry
from swarm.tools.orchestration import create_orchestration_tools


@pytest.fixture
def temp_swarm_config(tmp_path: Path) -> Path:
    cfg = {
        "version": "1.0",
        "swarm": {
            "name": "test_swarm",
            "default_model": "gemini-3.8-flash",
            "auto_fallback": False,
        },
        "agents": [
            {
                "name": "coordinator",
                "role": "Coordinator",
                "is_root": True,
                "instruction": "Coordinate.",
                "tools": [],
            },
            {
                "name": "researcher",
                "role": "Researcher",
                "instruction": "Research.",
                "tools": [],
            },
            {
                "name": "reviewer",
                "role": "Reviewer",
                "instruction": "Review.",
                "tools": [],
            },
        ],
        "teams": [
            {
                "name": "default_team",
                "pattern": "supervisor",
                "description": "Default supervisor team",
                "members": ["researcher", "reviewer"],
            }
        ],
    }
    config_file = tmp_path / "swarm_config.yaml"
    config_file.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    return config_file


def test_load_teams_from_config(temp_swarm_config: Path) -> None:
    registry = SwarmRegistry(auto_fallback=False)
    registry.load_from_config(str(temp_swarm_config))

    assert "default_team" in registry.teams
    team = registry.teams["default_team"]
    assert isinstance(team, Agent)
    assert [a.name for a in team.sub_agents] == ["researcher", "reviewer"]

    teams = registry.list_teams()
    assert len(teams) == 1
    assert teams[0]["name"] == "default_team"
    assert teams[0]["pattern"] == "supervisor"
    assert teams[0]["members"] == ["researcher", "reviewer"]


def test_create_runtime_teams_all_patterns(temp_swarm_config: Path) -> None:
    registry = SwarmRegistry(auto_fallback=False)
    registry.load_from_config(str(temp_swarm_config))

    seq = registry.create_runtime_team(
        name="seq_team",
        pattern="sequential",
        members=["researcher", "reviewer"],
        persist=False,
    )
    assert isinstance(seq, SequentialAgent)

    par = registry.create_runtime_team(
        name="par_team",
        pattern="parallel",
        members=["researcher", "reviewer"],
        persist=False,
    )
    assert isinstance(par, ParallelAgent)

    loop = registry.create_runtime_team(
        name="loop_team",
        pattern="loop",
        members=["researcher", "reviewer"],
        max_iterations=4,
        persist=False,
    )
    assert isinstance(loop, LoopAgent)
    assert loop.max_iterations == 4


def test_create_team_persists_to_yaml(temp_swarm_config: Path) -> None:
    registry = SwarmRegistry(auto_fallback=False)
    registry.load_from_config(str(temp_swarm_config))

    tools = {fn.__name__: fn for fn in create_orchestration_tools(registry)}
    res = tools["create_team"](
        name="persisted_team",
        members=["researcher", "reviewer"],
        pattern="supervisor",
        description="Persisted supervisor team",
        persist=True,
    )
    assert res["status"] == "success"
    assert res["team"]["name"] == "persisted_team"

    saved = yaml.safe_load(temp_swarm_config.read_text(encoding="utf-8"))
    team_names = [t["name"] for t in saved["teams"]]
    assert "persisted_team" in team_names

    listed = tools["list_teams"]()
    assert listed["status"] == "success"
    assert any(t["name"] == "persisted_team" for t in listed["teams"])


def test_create_team_validation_errors(temp_swarm_config: Path) -> None:
    registry = SwarmRegistry(auto_fallback=False)
    registry.load_from_config(str(temp_swarm_config))

    with pytest.raises(ValueError, match="Unknown member agent"):
        registry.create_runtime_team(
            name="bad_team",
            members=["nonexistent_agent"],
            persist=False,
        )

    with pytest.raises(ValueError, match="Unsupported team pattern"):
        registry.create_runtime_team(
            name="bad_pattern_team",
            pattern="invalid_pattern",
            members=["researcher"],
            persist=False,
        )
