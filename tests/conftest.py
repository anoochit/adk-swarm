"""Shared pytest fixtures for the ADK Agent Swarm test suite."""

import pytest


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
