import pytest
import yaml
from google.adk.runners import InMemoryRunner
from google.adk.artifacts import InMemoryArtifactService
from swarm_registry import SwarmRegistry
from swarm_tools import create_swarm_tools

@pytest.fixture
def sample_config(tmp_path):
    config_content = """
version: "1.0"
swarm:
  name: "test_swarm"
  default_model: "gemini-2.5-flash"

agents:
  - name: "coordinator"
    role: "Orchestrator"
    is_root: true
    instruction: "You coordinate agents."
    tools:
      - "spawn_agent"
      - "list_swarm_agents"
      - "save_file_as_artifact"
      - "load_file_artifact"
      - "list_session_artifacts"

  - name: "researcher"
    role: "Researcher"
    instruction: "You research topics."
    tools:
      - "test_tool"
      - "save_file_as_artifact"
"""
    config_file = tmp_path / "test_swarm.yaml"
    config_file.write_text(config_content, encoding="utf-8")
    return str(config_file)

def test_load_from_config(sample_config):
    registry = SwarmRegistry()
    registry.register_tool("test_tool", lambda x: x)
    tools = create_swarm_tools(registry)
    for t in tools:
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
        persist=True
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
    tools = create_swarm_tools(registry)
    for t in tools:
        registry.register_tool(t.__name__, t)

    registry.load_from_config(sample_config)

    # Spawn with persist=False
    new_agent = registry.spawn_runtime_agent(
        name="ephemeral_agent",
        role="Temporary Specialist",
        instruction="One-time tasks.",
        persist=False
    )
    assert new_agent.name == "ephemeral_agent"

    # YAML should NOT contain ephemeral_agent
    with open(sample_config, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    names = [a["name"] for a in data["agents"]]
    assert "ephemeral_agent" not in names

def test_spawned_agent_gets_artifact_instruction(sample_config):
    """Spawned agents are always instructed to save results as artifacts."""
    from swarm_registry import DEFAULT_ARTIFACT_INSTRUCTION

    registry = SwarmRegistry()
    tools = create_swarm_tools(registry)
    for t in tools:
        registry.register_tool(t.__name__, t)

    registry.load_from_config(sample_config)

    # 1. Plain instruction -> artifact instruction is appended
    agent = registry.spawn_runtime_agent(
        name="report_writer",
        role="Report Writer",
        instruction="Write reports.",
        persist=False
    )
    assert "save_file_as_artifact" in agent.instruction
    assert DEFAULT_ARTIFACT_INSTRUCTION in agent.instruction

    # 2. Instruction that already mentions the tool -> no duplication
    agent2 = registry.spawn_runtime_agent(
        name="already_persists",
        role="Specialist",
        instruction="Write reports and save them with save_file_as_artifact.",
        persist=False
    )
    assert agent2.instruction.count("save_file_as_artifact") == 1

    # 3. Augmented instruction is persisted to YAML when persist=True
    registry.spawn_runtime_agent(
        name="persisted_writer",
        role="Persistent Writer",
        instruction="Write reports.",
        persist=True
    )
    with open(sample_config, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    persisted = next(a for a in data["agents"] if a["name"] == "persisted_writer")
    assert DEFAULT_ARTIFACT_INSTRUCTION in persisted["instruction"]

def test_weather_and_datetime_tools():
    from swarm_tools import get_current_datetime, get_weather_forecast

    # Test datetime tool
    dt = get_current_datetime("UTC")
    assert dt["status"] == "success"
    assert "date" in dt
    assert "time" in dt
    assert dt["timezone"] == "UTC"

    # Test invalid timezone fallback
    dt_invalid = get_current_datetime("Invalid/TZ")
    assert dt_invalid["status"] == "warning"
    assert dt_invalid["timezone"] == "UTC"

    # Test weather tool response structure (mock or live)
    w = get_weather_forecast("London")
    assert w["status"] in ("success", "error")
    if w["status"] == "success":
        assert "temperature_C" in w
        assert "condition" in w


@pytest.mark.asyncio
async def test_artifact_tools():
    from google.adk.tools import ToolContext
    from google.adk.events import EventActions
    from google.adk.sessions import Session
    from google.genai import types

    registry = SwarmRegistry()
    tools = {t.__name__: t for t in create_swarm_tools(registry)}
    save_tool = tools["save_file_as_artifact"]
    load_tool = tools["load_file_artifact"]
    list_tool = tools["list_session_artifacts"]

    artifact_service = InMemoryArtifactService()
    session = Session(id="test_session", app_name="test_app", user_id="test_user")

    # Mock InvocationContext for ToolContext
    class MockInvocationContext:
        def __init__(self, s, a):
            self.app_name = "test_app"
            self.user_id = "test_user"
            self.session = s
            self.artifact_service = a

    ctx = ToolContext(
        invocation_context=MockInvocationContext(session, artifact_service),
        event_actions=EventActions()
    )

    # Test saving artifact
    save_res = await save_tool(
        filename="report.txt",
        content="Hello Artifact World",
        mime_type="text/plain",
        tool_context=ctx
    )
    assert save_res["status"] == "success"
    assert save_res["filename"] == "report.txt"

    # Test listing artifacts
    list_res = await list_tool(tool_context=ctx)
    assert list_res["status"] == "success"
    assert "report.txt" in list_res["artifacts"]

    # Test loading artifact
    load_res = await load_tool(filename="report.txt", tool_context=ctx)
    assert load_res["status"] == "success"
    assert load_res["content"] == "Hello Artifact World"

def test_serper_search_missing_key(monkeypatch):
    from swarm_tools import serper_search
    monkeypatch.delenv("SERPER_API_KEY", raising=False)
    res = serper_search("python adk")
    assert res["status"] == "error"
    assert "SERPER_API_KEY" in res["message"]

def test_serper_search_empty_query():
    from swarm_tools import serper_search
    res = serper_search("   ")
    assert res["status"] == "error"
    assert "Search query cannot be empty" in res["message"]

def test_serper_search_mocked_success(monkeypatch):
    import io
    import json
    from swarm_tools import serper_search

    monkeypatch.setenv("SERPER_API_KEY", "test_mock_serper_key")

    mock_response_data = {
        "organic": [
            {
                "title": "Google ADK Docs",
                "link": "https://google.github.io/adk",
                "snippet": "Official documentation for Google Agent Development Kit.",
                "position": 1
            }
        ],
        "knowledgeGraph": {
            "title": "Agent Development Kit",
            "type": "Software",
            "description": "ADK is a framework for multi-agent systems."
        },
        "peopleAlsoAsk": [
            {"question": "How to use ADK?", "snippet": "Install via pip or uv."}
        ]
    }

    class MockResponse:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self):
            return json.dumps(mock_response_data).encode("utf-8")

    def mock_urlopen(req, timeout=10):
        # Verify request headers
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

def test_load_skills_toolset(tmp_path):
    from swarm_registry import SwarmRegistry

    # Create temporary skill directory
    skills_dir = tmp_path / "skills"
    test_skill = skills_dir / "sample-skill"
    test_skill.mkdir(parents=True)
    (test_skill / "SKILL.md").write_text(
        "---\nname: sample-skill\ndescription: A sample skill for testing.\n---\n# Sample Skill\nInstructions.",
        encoding="utf-8"
    )

    registry = SwarmRegistry()
    toolset = registry.load_skills_toolset(skills_dir)
    assert toolset is not None
    assert "skills" in registry.tool_catalog

    # Assign to an agent
    agent = registry.spawn_runtime_agent(
        name="skilled_worker",
        role="Skilled Specialist",
        instruction="Use your skills.",
        tool_names=["skills"],
        persist=False
    )
    assert any("SkillToolset" in type(t).__name__ for t in agent.tools)
    roster = registry.list_agents()
    worker_entry = next(a for a in roster if a["name"] == "skilled_worker")
    assert "skills" in worker_entry["tools"]


