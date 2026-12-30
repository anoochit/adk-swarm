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


def test_sub_agents_parented_to_coordinator(sample_config):
    """Sub-agents must carry parent_agent so ADK transfer_to_parent works."""
    registry = SwarmRegistry()
    registry.register_tool("test_tool", lambda x: x)
    for t in create_swarm_tools(registry):
        registry.register_tool(t.__name__, t)

    root_agent = registry.load_from_config(sample_config)

    researcher = registry.agents["researcher"]
    assert researcher.parent_agent is root_agent

    spawned = registry.spawn_runtime_agent(
        name="temp_agent",
        role="Temp",
        instruction="Temp instruction.",
        persist=False,
    )
    assert spawned.parent_agent is root_agent
    # nested delegate_to_agent runner must not inherit transfer-back
    clone = spawned.model_copy(
        update={
            "parent_agent": None,
            "disallow_transfer_to_parent": True,
            "disallow_transfer_to_peers": True,
        }
    )
    assert clone.parent_agent is None
    assert clone.disallow_transfer_to_parent is True
    assert spawned.disallow_transfer_to_parent is False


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
        tool_names=["save_artifact"],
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
    assert "save_artifact" in agent.instruction
    assert DEFAULT_ARTIFACT_INSTRUCTION in agent.instruction

    # 2. Instruction that already mentions the tool -> no duplication
    agent2 = registry.spawn_runtime_agent(
        name="already_persists",
        role="Specialist",
        instruction="Write reports and save them with save_artifact.",
        persist=False,
    )
    assert agent2.instruction.count("save_artifact") == 1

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


def test_slidev_skill_and_slide_designer_config():
    """Verify the built-in slidev-presentation skill and slide_designer wiring."""
    from pathlib import Path

    from google.adk.skills import load_skills_from_dir

    repo_root = Path(__file__).resolve().parent.parent
    skills_dir = repo_root / "swarm" / "skills"
    config_path = repo_root / "swarm" / "config" / "swarm_config.yaml"

    skills = {s.frontmatter.name: s for s in load_skills_from_dir(skills_dir)}
    assert "slidev-presentation" in skills
    slidev_skill = skills["slidev-presentation"]
    assert "slide-patterns.md" in slidev_skill.resources.references
    assert {"style.css", "global-bottom.vue", "package.json"} <= set(
        slidev_skill.resources.assets.keys()
    )

    registry = SwarmRegistry()
    registry.load_skills_toolset(skills_dir)
    for t in create_swarm_tools(registry):
        registry.register_tool(t.__name__, t)

    registry.load_from_config(str(config_path))
    slide_designer = registry.get_agent("slide_designer")
    assert slide_designer is not None
    assert "Slidev" in slide_designer.description
    assert "slidev-presentation" in slide_designer.instruction
    assert any("SkillToolset" in type(t).__name__ for t in slide_designer.tools)
    tool_names = {getattr(t, "__name__", "") for t in slide_designer.tools}
    assert {"export_slidev_deck", "start_slidev_server", "stop_slidev_server"} <= tool_names


def test_thinking_budget_config_loaded():
    from swarm.agent import registry

    coordinator = registry.agents["coordinator"]
    verifier = registry.agents["verifier"]
    assert coordinator.generate_content_config is not None
    assert coordinator.generate_content_config.thinking_config.thinking_budget == 0
    assert verifier.generate_content_config is not None
    assert verifier.generate_content_config.thinking_config.thinking_budget == 0
