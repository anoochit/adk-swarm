"""Tests for MCP (Model Context Protocol) integration in SwarmRegistry."""
import json
import pytest
from pathlib import Path
from google.adk.tools import McpToolset
from swarm.registry import (
    DEFAULT_MCP_HTTP_TIMEOUT,
    DEFAULT_MCP_STDIO_TIMEOUT,
    SwarmRegistry,
)


def test_load_mcp_toolsets_missing_file(tmp_path: Path):
    """Missing config file should return empty dict without errors."""
    registry = SwarmRegistry()
    loaded = registry.load_mcp_toolsets(tmp_path / "non_existent.json")
    assert loaded == {}
    assert registry.mcp_toolsets == {}


def test_load_mcp_toolsets_invalid_json(tmp_path: Path):
    """Malformed config file should return empty dict and log warning."""
    bad_file = tmp_path / "bad_mcp.json"
    bad_file.write_text("{ not valid json }", encoding="utf-8")

    registry = SwarmRegistry()
    loaded = registry.load_mcp_toolsets(bad_file)
    assert loaded == {}


def test_load_mcp_toolsets_stdio(tmp_path: Path):
    """Stdio server definitions should create and register McpToolset."""
    config_file = tmp_path / "mcp.json"
    config_file.write_text(
        json.dumps({
            "mcpServers": {
                "fetch": {
                    "command": "uvx",
                    "args": ["mcp-server-fetch"],
                    "timeout": 8.0,
                }
            }
        }),
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    loaded = registry.load_mcp_toolsets(config_file)

    assert "fetch" in loaded
    assert isinstance(loaded["fetch"], McpToolset)
    assert "mcp_fetch" in registry.tool_catalog
    assert "fetch" in registry.tool_catalog
    assert registry.tool_catalog["mcp_fetch"] is loaded["fetch"]


def test_load_mcp_toolsets_sse_and_http(tmp_path: Path):
    """Remote SSE and streamable HTTP servers should be parsed correctly."""
    config_file = tmp_path / "mcp.json"
    config_file.write_text(
        json.dumps({
            "mcpServers": {
                "remote_sse": {
                    "url": "https://example.com/sse",
                    "transport": "sse",
                    "headers": {"Authorization": "Bearer test-token"},
                },
                "remote_http": {
                    "url": "https://example.com/mcp",
                    "transport": "streamable_http",
                },
            }
        }),
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    loaded = registry.load_mcp_toolsets(config_file)

    assert "remote_sse" in loaded
    assert "remote_http" in loaded
    assert "mcp_remote_sse" in registry.tool_catalog
    assert "mcp_remote_http" in registry.tool_catalog


def test_load_mcp_toolsets_disabled(tmp_path: Path):
    """Disabled servers should be ignored."""
    config_file = tmp_path / "mcp.json"
    config_file.write_text(
        json.dumps({
            "mcpServers": {
                "active_server": {
                    "command": "echo",
                    "args": ["hello"],
                },
                "disabled_server": {
                    "command": "fake-cmd",
                    "disabled": True,
                },
            }
        }),
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    loaded = registry.load_mcp_toolsets(config_file)

    assert "active_server" in loaded
    assert "disabled_server" not in loaded
    assert "mcp_disabled_server" not in registry.tool_catalog


def test_agent_resolves_mcp_tool(tmp_path: Path):
    """Agents can be bound to MCP tools and listed properly."""
    config_file = tmp_path / "mcp.json"
    config_file.write_text(
        json.dumps({
            "mcpServers": {
                "filesystem": {
                    "command": "npx",
                    "args": ["-y", "@modelcontextprotocol/server-filesystem", str(tmp_path)],
                }
            }
        }),
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    registry.load_mcp_toolsets(config_file)

    agent = registry.spawn_runtime_agent(
        name="file_specialist",
        role="File Manager",
        instruction="Manage files using filesystem MCP",
        tool_names=["mcp_filesystem"],
        persist=False,
    )

    assert len(agent.tools) >= 1
    mcp_tools = [t for t in agent.tools if isinstance(t, McpToolset)]
    assert len(mcp_tools) == 1

    roster = registry.list_agents()
    file_agent = next(a for a in roster if a["name"] == "file_specialist")
    assert "mcp_filesystem" in file_agent["tools"]


@pytest.mark.asyncio
async def test_close_mcp_toolsets(tmp_path: Path):
    """Closing MCP toolsets should execute without throwing exceptions."""
    config_file = tmp_path / "mcp.json"
    config_file.write_text(
        json.dumps({
            "mcpServers": {
                "dummy": {
                    "command": "echo",
                    "args": ["test"],
                }
            }
        }),
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    registry.load_mcp_toolsets(config_file)
    assert len(registry.mcp_toolsets) == 1

    await registry.close_mcp_toolsets()


def test_load_mcp_toolsets_default_and_custom_timeouts(tmp_path: Path):
    """Stdio and remote MCP servers should use generous default timeouts and honor overrides."""
    config_file = tmp_path / "mcp.json"
    config_file.write_text(
        json.dumps({
            "mcpServers": {
                "stdio_default": {
                    "command": "uvx",
                    "args": ["mcp-server-fetch"],
                },
                "stdio_custom": {
                    "command": "uvx",
                    "args": ["mcp-server-fetch"],
                    "timeout": 120.0,
                },
                "http_default": {
                    "url": "https://example.com/mcp",
                    "transport": "streamable_http",
                },
                "sse_custom": {
                    "url": "https://example.com/sse",
                    "transport": "sse",
                    "timeout": 45.0,
                },
            }
        }),
        encoding="utf-8",
    )

    registry = SwarmRegistry()
    loaded = registry.load_mcp_toolsets(config_file)

    assert loaded["stdio_default"]._connection_params.timeout == DEFAULT_MCP_STDIO_TIMEOUT
    assert loaded["stdio_custom"]._connection_params.timeout == 120.0
    assert loaded["http_default"]._connection_params.timeout == DEFAULT_MCP_HTTP_TIMEOUT
    assert loaded["sse_custom"]._connection_params.timeout == 45.0
