"""Modular tool catalog for the ADK Agent Swarm."""

from collections.abc import Callable

from ..registry import SwarmRegistry
from .artifacts import (
    list_artifacts,
    load_artifact,
    save_artifact,
)
from .environment import get_current_datetime, get_weather_forecast
from .filesystem import (
    workspace_delete,
    workspace_list,
    workspace_read,
    workspace_search,
    workspace_write,
)
from .media import (
    generate_image,
    generate_music,
    generate_video,
    generate_voice,
)
from .orchestration import create_orchestration_tools
from .search import create_google_search_tool, serper_search
from .slidev import export_slidev_deck, start_slidev_server, stop_slidev_server
from .ui import render_chart, render_kpi_cards
from .wiki import (
    wiki_backlinks,
    wiki_delete,
    wiki_lint,
    wiki_list,
    wiki_read,
    wiki_search,
    wiki_write,
)


def create_swarm_tools(registry: SwarmRegistry) -> list[Callable]:
    """Factory returning orchestration, artifact, environment, and media tools for a SwarmRegistry."""
    return [
        *create_orchestration_tools(registry),
        save_artifact,
        load_artifact,
        list_artifacts,
        get_weather_forecast,
        get_current_datetime,
        export_slidev_deck,
        start_slidev_server,
        stop_slidev_server,
        generate_image,
        generate_video,
        generate_voice,
        generate_music,
        wiki_read,
        wiki_write,
        wiki_delete,
        wiki_list,
        wiki_search,
        wiki_backlinks,
        wiki_lint,
        workspace_list,
        workspace_read,
        workspace_search,
        workspace_write,
        workspace_delete,
        render_kpi_cards,
        render_chart,
    ]


__all__ = [
    "create_google_search_tool",
    "create_orchestration_tools",
    "create_swarm_tools",
    "export_slidev_deck",
    "generate_image",
    "generate_music",
    "generate_video",
    "generate_voice",
    "get_current_datetime",
    "wiki_backlinks",
    "wiki_delete",
    "wiki_lint",
    "wiki_list",
    "wiki_read",
    "wiki_search",
    "wiki_write",
    "get_weather_forecast",
    "list_artifacts",
    "load_artifact",
    "render_chart",
    "render_kpi_cards",
    "save_artifact",
    "serper_search",
    "start_slidev_server",
    "stop_slidev_server",
    "workspace_delete",
    "workspace_list",
    "workspace_read",
    "workspace_search",
    "workspace_write",
]
