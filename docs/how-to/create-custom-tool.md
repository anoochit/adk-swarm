# How-To: Create and Register a Custom Tool

Tools in ADK Agent Swarm are modular Python callables stored under [swarm/tools/](../../swarm/tools/) and bound by name in `SwarmRegistry`.

---

## Step 1: Write the Tool Function

Create a new module (for example `swarm/tools/finance.py`) or add a function to an existing module. Follow the swarm tool conventions:

- Use explicit type annotations and a clear docstring (ADK uses both to build the LLM tool schema).
- Return a structured `dict[str, Any]` containing a `"status"` key (`"success"` or `"error"`).
- Catch external errors gracefully instead of raising unhandled exceptions.

```python
"""Custom finance utilities."""

from typing import Any


def calculate_mrr_growth(current_mrr: float, previous_mrr: float) -> dict[str, Any]:
    """Calculates month-over-month MRR growth rate as a percentage.

    Args:
        current_mrr: Current month's Monthly Recurring Revenue.
        previous_mrr: Previous month's Monthly Recurring Revenue.
    """
    if previous_mrr <= 0:
        return {"status": "error", "message": "previous_mrr must be greater than zero."}

    growth_pct = ((current_mrr - previous_mrr) / previous_mrr) * 100.0
    return {
        "status": "success",
        "current_mrr": current_mrr,
        "previous_mrr": previous_mrr,
        "growth_percent": round(growth_pct, 2),
    }
```

If your tool needs session state or artifacts, accept `tool_context: ToolContext | None = None` as an optional parameter (see [swarm/tools/artifacts.py](../../swarm/tools/artifacts.py) for an example).

---

## Step 2: Export and Register the Tool

1. Re-export the function from [swarm/tools/\_\_init\_\_.py](../../swarm/tools/__init__.py) — import it there, include it in `create_swarm_tools` (so it is registered automatically), and list it in `__all__`.
2. Or register it directly in [swarm/agent.py](../../swarm/agent.py) inside `_build()` **before** `registry.load_from_config(...)`:

```python
from .tools import (
    calculate_mrr_growth,
    create_swarm_tools,
    get_current_datetime,
    get_weather_forecast,
    serper_search,
)

# Inside _build():
registry.register_tool("calculate_mrr_growth", calculate_mrr_growth)
```

---

## Step 3: Assign the Tool to an Agent

Add `"calculate_mrr_growth"` to any agent's `tools:` list in [swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml) (for example `cfo_operations`):

```yaml
- name: cfo_operations
  tools:
    - calculate_mrr_growth
    - serper_search
    - get_current_datetime
    - save_file_as_artifact
    - load_file_artifact
    - list_session_artifacts
```

---

## Step 4: Add a Unit Test

Add a test in [tests/test_tools.py](../../tests/test_tools.py) and run `pytest`:

```python
def test_calculate_mrr_growth():
    res = calculate_mrr_growth(12000.0, 10000.0)
    assert res["status"] == "success"
    assert res["growth_percent"] == 20.0

    err = calculate_mrr_growth(12000.0, 0.0)
    assert err["status"] == "error"
```

```bash
uv run pytest -v
```

---

## Custom Tool vs. Model Context Protocol (MCP)

Before writing a Python function, consider whether your tool should be a native Python callable or an external MCP server:

| Consideration | Native Python Tool (`swarm/tools/`) | External MCP Toolset (`swarm/config/mcp.json`) |
| :--- | :--- | :--- |
| **Runtime & Language** | Python only, runs in-process | Any language (Node.js, Go, Rust, Python) via stdio/HTTP/SSE |
| **Tool Ecosystem** | Tailored application logic, custom SDKs | Standard ecosystem tools (PostgreSQL, GitHub, Brave Search, Puppeteer) |
| **Lifecycle & Process** | In-process, synchronous or async Python | Subprocess or remote HTTP server lifecycle |
| **Session Artifacts** | Direct access via `ToolContext` parameter | Standard JSON inputs and text outputs |
| **Configuration** | Python registration + agent YAML | Declarative JSON config in `swarm/config/mcp.json` |

For connecting existing standard tools and servers, consult [How-To: Connect External MCP Tools](use-mcp-tools.md).
