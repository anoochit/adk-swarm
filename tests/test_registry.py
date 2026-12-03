"""Tests for SwarmRegistry: YAML loading, dynamic spawning, persistence, and skills."""

import yaml

from swarm.registry import DEFAULT_ARTIFACT_INSTRUCTION, SwarmRegistry
from swarm.tools import create_swarm_tools


def test_load_from_config(sample_config):
    registry = SwarmRegistry()
    registry.register_tool("test_tool", lambda x: x)
    for t in create_swarm_tools(registry):
        registry.register_tool(t.__name__, t)

    root_agent = registry.load_from_config(sample_config)

    assert root_agent is not None
    assert root_agent.name == "coordinator"
    assert registry.root_agent_name == "coordinator"
    assert len(registry.agents) == 2
    assert "researcher" in registry.agents
    assert len(root_agent.sub_agents) == 1
    assert root_agent.sub_agents[0].name == "researcher"


def test_spawn_runtime_agent_permanent_persistence(sample_config):
    registry = SwarmRegistry()
    tools = create_swarm_tools(registry)
    for t in tools:
        registry.register_tool(t.__name__, t)

    registry.load_from_config(sample_config)

    # 1. Spawn with persist=True
    new_agent = registry.spawn_runtime_agent(
        name="crypto_analyst",
        role="Crypto Market Analyst",
        instruction="Analyze cryptographic tokens and protocols.",
        tool_names=["save_file_as_artifact"],
        persist=True,
    )
    assert new_agent.name == "crypto_analyst"

    # 2. Inspect YAML file on disk directly
    with open(sample_config, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    persisted_names = [a["name"] for a in data["agents"]]
    assert "crypto_analyst" in persisted_names

    # 3. Load a completely fresh registry from the modified YAML
    fresh_registry = SwarmRegistry()
    fresh_registry.register_tool("test_tool", lambda x: x)
    for t in tools:
        fresh_registry.register_tool(t.__name__, t)
    fresh_registry.load_from_config(sample_config)

    assert "crypto_analyst" in fresh_registry.agents
    loaded_crypto = fresh_registry.get_agent("crypto_analyst")
    assert loaded_crypto.description == "Crypto Market Analyst"


def test_spawn_runtime_agent_ephemeral(sample_config):
    registry = SwarmRegistry()
    for t in create_swarm_tools(registry):
        registry.register_tool(t.__name__, t)

    registry.load_from_config(sample_config)

    # Spawn with persist=False
    new_agent = registry.spawn_runtime_agent(
        name="ephemeral_agent",
        role="Temporary Specialist",
        instruction="One-time tasks.",
        persist=False,
    )
    assert new_agent.name == "ephemeral_agent"

    # YAML should NOT contain ephemeral_agent
    with open(sample_config, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    names = [a["name"] for a in data["agents"]]
    assert "ephemeral_agent" not in names


def test_spawned_agent_gets_artifact_instruction(sample_config):
    """Spawned agents are always instructed to save results as artifacts."""
    registry = SwarmRegistry()
    for t in create_swarm_tools(registry):
        registry.register_tool(t.__name__, t)

    registry.load_from_config(sample_config)

    # 1. Plain instruction -> artifact instruction is appended
    agent = registry.spawn_runtime_agent(
        name="report_writer",
        role="Report Writer",
        instruction="Write reports.",
        persist=False,
    )
    assert "save_file_as_artifact" in agent.instruction
    assert DEFAULT_ARTIFACT_INSTRUCTION in agent.instruction

    # 2. Instruction that already mentions the tool -> no duplication
    agent2 = registry.spawn_runtime_agent(
        name="already_persists",
        role="Specialist",
        instruction="Write reports and save them with save_file_as_artifact.",
        persist=False,
    )
    assert agent2.instruction.count("save_file_as_artifact") == 1

    # 3. Augmented instruction is persisted to YAML when persist=True
    registry.spawn_runtime_agent(
        name="persisted_writer",
        role="Persistent Writer",
        instruction="Write reports.",
        persist=True,
    )
    with open(sample_config, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    persisted = next(a for a in data["agents"] if a["name"] == "persisted_writer")
    assert DEFAULT_ARTIFACT_INSTRUCTION in persisted["instruction"]


def test_load_skills_toolset(tmp_path):
    skills_dir = tmp_path / "skills"
    test_skill = skills_dir / "sample-skill"
    test_skill.mkdir(parents=True)
    (test_skill / "SKILL.md").write_text(
        "---\nname: sample-skill\ndescription: A sample skill for testing.\n---\n# Sample Skill\nInstructions.",
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    toolset = registry.load_skills_toolset(skills_dir)
    assert toolset is not None
    assert "skills" in registry.tool_catalog

    agent = registry.spawn_runtime_agent(
        name="skilled_worker",
        role="Skilled Specialist",
        instruction="Use your skills.",
        tool_names=["skills"],
        persist=False,
    )
    assert any("SkillToolset" in type(t).__name__ for t in agent.tools)
    roster = registry.list_agents()
    worker_entry = next(a for a in roster if a["name"] == "skilled_worker")
    assert "skills" in worker_entry["tools"]
