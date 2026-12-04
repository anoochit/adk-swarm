# How-To: Connect & Use Model Context Protocol (MCP) Tools

This guide demonstrates how to configure, connect, and assign **Model Context Protocol (MCP)** tools to agents in **ADK Agent Swarm**.

---

## Overview

The swarm natively loads MCP servers declared in [swarm/config/mcp.json](../../swarm/config/mcp.json) using Google ADK's built-in `McpToolset`. It supports:

- **Local `stdio` processes**: CLI tools launched on demand via `uvx`, `npx`, `python`, or system executables.
- **Remote HTTP servers**: Connections over Server-Sent Events (`sse`) or `streamable_http` with custom authentication headers.
- **Tool filtering & prefixing**: Selecting specific tools from a server or prepending prefixes to avoid naming conflicts.
- **Dynamic agent equipping**: Supplying MCP tools when spawning agents at runtime.

---

## Step 1: Configure MCP Servers in `mcp.json`

Open or create [swarm/config/mcp.json](../../swarm/config/mcp.json). The file follows the universal `mcpServers` format:

```json
{
  "$schema": "https://json.schemastore.org/mcp-config.json",
  "mcpServers": {
    "fetch": {
      "command": "uvx",
      "args": ["mcp-server-fetch"],
      "description": "Web fetch and HTML-to-markdown content extraction MCP server"
    },
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "./data"],
      "timeout": 10.0
    },
    "github_remote": {
      "url": "https://api.githubcopilot.com/mcp",
      "transport": "sse",
      "headers": {
        "Authorization": "Bearer YOUR_GITHUB_TOKEN"
      },
      "timeout": 15.0
    }
  }
}
```

### Transport Options

| Transport | Required Keys | Optional Keys | Example Use Case |
| --- | --- | --- | --- |
| **`stdio`** | `command` | `args`, `env`, `timeout`, `tool_filter`, `tool_name_prefix` | Local CLI packages (`uvx mcp-server-fetch`, `npx @modelcontextprotocol/server-sqlite`). |
| **`sse`** *(default for URLs)* | `url` | `headers`, `timeout`, `transport="sse"`, `tool_filter` | Remote or local web services exposing Server-Sent Events. |
| **`streamable_http`** | `url`, `transport="streamable_http"` | `headers`, `timeout`, `tool_filter` | Modern streaming HTTP endpoints. |

### Disabling a Server Temporarily

To disable an MCP server without removing its configuration block, add `"disabled": true`:

```json
{
  "mcpServers": {
    "expensive_service": {
      "command": "uvx",
      "args": ["expensive-mcp"],
      "disabled": true
    }
  }
}
```

---

## Step 2: Assign MCP Tools to Agents in YAML

When `SwarmRegistry` loads `mcp.json`, each server is registered into the tool catalog under **two names**:
1. `mcp_<server_name>` (e.g. `mcp_fetch`, `mcp_filesystem`)
2. `<server_name>` (e.g. `fetch`, `filesystem` — assuming no conflict with built-in tools)

To equip an agent in [swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml), simply add the catalog key to its `tools` list:

```yaml
agents:
  - name: researcher
    role: General Technical Researcher
    model: gemini-3.8-flash
    instruction: |
      You are an expert researcher. Use `mcp_fetch` to extract web content,
      `serper_search` for search queries, and `skills` for structured market research.
    tools:
      - skills
      - serper_search
      - mcp_fetch
      - save_file_as_artifact
      - load_file_artifact
      - list_session_artifacts
```

---

## Step 3: Spawn Dynamic Agents with MCP Tools

The root `coordinator` can also equip dynamically spawned agents with MCP tools.

### Via Chat
> *"Spawn a file management specialist named `file_organizer` with the `mcp_filesystem` tool to organize the reports under `./data`."*

### In Python Code
```python
from swarm.agent import app

registry = app.root_agent  # or access via registry instance
coordinator = app.root_agent

# Dynamically spawn and assign MCP tool
new_agent = registry.spawn_runtime_agent(
    name="file_organizer",
    role="Local File Organizer",
    instruction="Inspect, move, and organize files in ./data using filesystem tools.",
    tool_names=["mcp_filesystem"],
    persist=True,  # Persists to swarm/config/swarm_config.yaml
)
```

---

## Step 4: Security & Environment Overrides

### Subprocess Execution Safeguard
By default, `SwarmRegistry.load_mcp_toolsets()` enables `_set_allow_config_stdio_servers(True)` so trusted local configs can run CLI commands. You can also explicitly control this via your `.env` file:

```env
# Optional environment overrides
SWARM_MCP_CONFIG_PATH=/custom/path/to/mcp.json
ADK_ALLOW_CONFIG_STDIO_MCP_SERVERS=1
```

### Graceful Degradation
If an MCP server fails to initialize (e.g., missing network connection or missing binary), `SwarmRegistry` logs a warning and continues loading the rest of the swarm. It will **not** block application startup.

---

## Step 5: Verify MCP Tool Registration

Run a quick check in your terminal to see all registered MCP tools in the catalog:

```bash
uv run python -c "from swarm.agent import app; print([t for t in app.root_agent.sub_agents if 'mcp_' in str(getattr(t, 'tools', []))])"
```

Or run the MCP test suite:

```bash
uv run pytest tests/test_mcp.py -v
```
