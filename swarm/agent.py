"""
ADK Agent entry point for `adk run` and `adk web`.
Exports `root_agent` and `app` discovered automatically by the ADK CLI.
"""
from pathlib import Path

from google.adk.apps import App
from google.adk.apps.app import EventsCompactionConfig

from swarm_registry import SwarmRegistry
from swarm_tools import (
    create_swarm_tools,
    get_current_datetime,
    get_weather_forecast,
    serper_search,
)


def _build() -> App:
    registry = SwarmRegistry()
    registry.register_tool("serper_search", serper_search)
    registry.register_tool("get_weather_forecast", get_weather_forecast)
    registry.register_tool("get_current_datetime", get_current_datetime)

    # Auto-load skills from project root skills/ directory
    project_root = Path(__file__).parent.parent
    registry.load_skills_toolset(project_root / "skills")

    for fn in create_swarm_tools(registry):
        registry.register_tool(fn.__name__, fn)

    # Resolve swarm_config.yaml from project root (parent of swarm/)
    config = Path(__file__).parent.parent / "swarm_config.yaml"
    registry.load_from_config(str(config))

    return App(
        name="swarm",
        root_agent=registry.agents[registry.root_agent_name],
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=5,
            overlap_size=1,
        ),
    )


# Global instances discovered by ADK CLI (adk run / adk web / adk api_server)
app = _build()
root_agent = app.root_agent
