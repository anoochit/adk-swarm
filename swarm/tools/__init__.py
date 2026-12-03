"""Modular tool catalog for the ADK Agent Swarm."""

from collections.abc import Callable

from ..registry import SwarmRegistry
from .artifacts import (
    list_session_artifacts,
    load_file_artifact,
    save_file_as_artifact,
)
from .environment import get_current_datetime, get_weather_forecast
from .orchestration import create_orchestration_tools
from .search import serper_search
from .slidev import export_slidev_deck


def create_swarm_tools(registry: SwarmRegistry) -> list[Callable]:
    """Factory returning orchestration, artifact, and environment tools for a SwarmRegistry."""
    return [
        *create_orchestration_tools(registry),
        save_file_as_artifact,
        load_file_artifact,
        list_session_artifacts,
        get_weather_forecast,
        get_current_datetime,
        export_slidev_deck,
    ]


__all__ = [
    "create_orchestration_tools",
    "create_swarm_tools",
    "export_slidev_deck",
    "get_current_datetime",
    "get_weather_forecast",
    "list_session_artifacts",
    "load_file_artifact",
    "save_file_as_artifact",
    "serper_search",
]
