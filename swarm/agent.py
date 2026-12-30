"""
ADK Agent entry point for `adk run`, `adk web`, and `main.py`.
Exports `root_agent` and `app` discovered automatically by the ADK CLI.
"""
import os
from pathlib import Path

from google.adk.apps import App
from google.adk.apps.app import EventsCompactionConfig

from .registry import SwarmRegistry
from .tools import (
    create_google_search_tool,
    create_swarm_tools,
    get_current_datetime,
    get_weather_forecast,
    serper_search,
)

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = PACKAGE_DIR / "config" / "swarm_config.yaml"
DEFAULT_SKILLS_DIR = PACKAGE_DIR / "skills"
DEFAULT_MCP_CONFIG_PATH = PACKAGE_DIR / "config" / "mcp.json"


def _build() -> tuple[SwarmRegistry, App]:
    registry = SwarmRegistry()
    registry.register_tool("google_search", create_google_search_tool())
    registry.register_tool("serper_search", serper_search)
    registry.register_tool("get_weather_forecast", get_weather_forecast)
    registry.register_tool("get_current_datetime", get_current_datetime)

    # Auto-load skills from swarm/skills/ directory
    registry.load_skills_toolset(DEFAULT_SKILLS_DIR)

    # Auto-load MCP toolsets from swarm/config/mcp.json (overridable via SWARM_MCP_CONFIG_PATH)
    mcp_config_path = Path(os.environ.get("SWARM_MCP_CONFIG_PATH", str(DEFAULT_MCP_CONFIG_PATH)))
    registry.load_mcp_toolsets(mcp_config_path)

    for fn in create_swarm_tools(registry):
        registry.register_tool(fn.__name__, fn)

    # Resolve swarm_config.yaml from swarm/config/ (overridable via SWARM_CONFIG_PATH)
    config_path = Path(os.environ.get("SWARM_CONFIG_PATH", str(DEFAULT_CONFIG_PATH)))
    registry.load_from_config(str(config_path))

    compaction_interval = 3 if getattr(registry, "token_saver", False) else 5
    app = App(
        name="swarm",
        root_agent=registry.agents[registry.root_agent_name],
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=compaction_interval,
            overlap_size=1,
        ),
    )
    return registry, app


# Global instances discovered by ADK CLI (adk run / adk web / adk api_server).
# `registry` is also consumed by main.py to expose swarm telemetry to the
# dashboard (/api/swarm/* routes).
registry, app = _build()
root_agent = app.root_agent
