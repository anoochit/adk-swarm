# ADK Agent Swarm

[![Python Version](https://img.shields.io/badge/python-3.13%2B-blue.svg)](https://www.python.org/)
[![Google ADK](https://img.shields.io/badge/Google%20ADK-2.15%2B-green.svg)](https://github.com/google/adk)
[![License](https://img.shields.io/badge/license-MIT-purple.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)](tests/)

A flexible, production-ready **Agent Swarm Architecture** built upon the **Google Agent Development Kit (ADK)**.

It provides declarative agent definitions via YAML, dynamic runtime agent generation with automatic on-disk persistence, session-scoped versioned artifacts, native Agent Skills support, and real-time environment intelligence (live web search, weather, and timezone timestamps).

The default configuration ships with **17 specialist agents** spanning orchestration, engineering, research, children's content, solopreneur business ops, and creative media — all editable in a single `swarm_config.yaml`.

---

## Architecture Overview

```mermaid
flowchart TD
    User([User / CLI / Web UI]) <--> Coordinator[Root Coordinator Agent]

    subgraph Swarm Core
        Registry[(SwarmRegistry)]
        ConfigFile[(swarm_config.yaml)]
        Registry <-->|Read / Write Persistence| ConfigFile
    end

    Coordinator <-->|Look up & delegate| Registry

    subgraph Specialist Agents
        Researcher[researcher]
        Generalist[generalist]
        CodeReviewer[code_reviewer]
        SecurityAuditor[security_auditor]
        DynamicAgents[Dynamic Spawned Agents...]
    end

    Coordinator -->|delegate_to_agent| Researcher
    Coordinator -->|delegate_to_agent| Generalist
    Coordinator -->|delegate_to_agent| CodeReviewer
    Coordinator -->|delegate_to_agent| SecurityAuditor
    Coordinator -->|spawn_agent| DynamicAgents
    DynamicAgents -.->|persist=True| ConfigFile

    subgraph Tool Catalog
        T1[serper_search]
        T2[get_weather_forecast]
        T3[get_current_datetime]
        T4[save / load / list session artifacts]
        T5[skills: SkillToolset]
    end

    Researcher --> T1
    Researcher --> T5
    Coordinator --> T2
    Coordinator --> T3
    Coordinator --> T4
```

---

## Key Features

- **Declarative YAML Configuration (`swarm_config.yaml`)**: Define your swarm name, default model, coordinator agent, and specialist workforce cleanly in YAML.
- **Dynamic Runtime Agent Spawning**: When the coordinator encounters a problem requiring a missing specialty, it invokes `spawn_agent` to construct and equip a new specialist agent on the fly.
- **Automatic Disk Persistence**: Spawned agents are automatically appended back to `swarm_config.yaml` (`persist=True` by default) so that dynamic agents survive application restarts.
- **Dual Delegation Options**:
  - Direct execution via `delegate_to_agent(agent_name, task_prompt)` runner dispatch.
  - Native ADK sub-agent transfer hierarchies (all non-root agents are linked as `sub_agents` of the coordinator).
- **Session-Scoped Versioned Artifacts**: Full set of tools for saving, loading, and listing session deliverables (`save_file_as_artifact`, `load_file_artifact`, `list_session_artifacts`) across conversation rounds.
- **Native Agent Skills Support**: Agents can discover and execute standard Agent Skills (`skills/<skill-name>/SKILL.md`) using Google ADK's native `SkillToolset` (e.g. progressive disclosure via `list_skills` and `load_skill`). A `market-research` skill is included.
- **Live Real-World Tools**: Equips agents with Serper Google Search (`serper_search`), live weather (`get_weather_forecast`), and accurate datetime/timezone data (`get_current_datetime`).
- **Pre-built Specialist Workforce**: 17 ready-to-use agents for engineering, security, research, content creation, solopreneur operations, and creative production.
- **ADK Native Tooling**: Out-of-the-box support for `adk run` (terminal REPL), `adk web` (browser visual playground), and `adk api_server`.

---

## Project Structure

```
adk-swarm/
├── main.py                         # FastAPI server (get_fast_api_app + SQLite + file artifacts + CORS)
├── swarm/                          # Self-contained ADK agent package
│   ├── __init__.py                 # Exports 'app' and 'root_agent' for ADK CLI discovery
│   ├── agent.py                    # App factory wiring registry, tools, skills & compaction
│   ├── registry.py                 # SwarmRegistry: manages tools, parses YAML, spawns agents
│   ├── config/
│   │   └── swarm_config.yaml       # Declarative swarm configuration and persisted agents (17 specialists)
│   ├── skills/
│   │   └── market-research/
│   │       └── SKILL.md            # Example Agent Skill auto-discovered by the SkillToolset
│   └── tools/
│       ├── __init__.py             # Tool catalog re-exports & create_swarm_tools factory
│       ├── orchestration.py        # spawn_agent, list_swarm_agents, delegate_to_agent
│       ├── artifacts.py            # save_file_as_artifact, load_file_artifact, list_session_artifacts
│       ├── search.py               # serper_search
│       └── environment.py          # get_weather_forecast, get_current_datetime
├── tests/
│   ├── conftest.py                 # Shared pytest fixtures
│   ├── test_registry.py            # Registry, dynamic spawning, persistence & skills tests
│   ├── test_tools.py               # Artifact, Serper search, weather & datetime tool tests
│   └── test_server.py              # FastAPI server, storage URIs, compaction & CORS tests
├── docs/
│   ├── article.md                  # Long-form article: building a self-organizing agent swarm
│   ├── presentation.md             # Marp slide source (English)
│   ├── presentation.pdf            # Rendered slides (English)
│   └── presentation-th.pdf         # Rendered slides + speaker notes (Thai)
├── .env.example                    # Template for GEMINI_API_KEY / SERPER_API_KEY
├── pyproject.toml                  # Project metadata, dependencies, and pytest config
└── uv.lock                         # Locked dependency versions (uv)
```

---

## Quick Start

### 1. Prerequisites

- Python `>= 3.13`
- [uv](https://docs.astral.sh/uv/) package manager (recommended) or `pip`

### 2. Installation

Clone the repository and install dependencies:

```bash
git clone https://github.com/anoochit/adk-swarm.git
cd adk-swarm
uv sync
```

### 3. Configure Environment Variables

Copy the template and fill in your API keys:

```bash
cp .env.example .env
```

```env
GEMINI_API_KEY=your-gemini-api-key-here   # from Google AI Studio
SERPER_API_KEY=your-serper-api-key-here   # from serper.dev (powers serper_search)
```

> `GEMINI_API_KEY` is required to run the swarm. `SERPER_API_KEY` is only needed for live web search — without it, `serper_search` returns a friendly error and other tools keep working.

You can also export them inline instead of using `.env`:

```bash
# macOS / Linux
export GEMINI_API_KEY="your-gemini-api-key"

# Windows PowerShell
$env:GEMINI_API_KEY="your-gemini-api-key"

# Windows Command Prompt
set GEMINI_API_KEY=your-gemini-api-key
```

### 4. Running the Swarm

#### Option A: Visual Web Playground (ADK DevUI)

Run the built-in ADK Web interface:

```bash
uv run adk web . --port 8000
```

Open [http://localhost:8000](http://localhost:8000) in your browser to interact with the swarm.

#### Option B: Interactive Terminal REPL

Run the interactive CLI session directly in your terminal:

```bash
uv run adk run swarm
```

#### Option C: HTTP API Server

Expose the swarm as an OpenAI-compatible API server:

```bash
uv run adk api_server swarm
```

#### Option D: FastAPI Server (`main.py`)

Run the configured FastAPI server (SQLite session & memory services, filesystem artifacts, event compaction, and CORS):

```bash
uv run python main.py
# or with auto-reload:
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Included Specialist Agents

The default `swarm_config.yaml` registers the following workforce (all on `gemini-3.5-flash` by default):

| Category | Agents |
| --- | --- |
| **Orchestration** | `coordinator` _(root)_, `generalist` |
| **Research** | `researcher` |
| **Engineering & Ops** | `code_reviewer`, `security_auditor`, `docker_engineer`, `linux_admin` |
| **Children's Content** | `story_writer`, `childrens_editor` |
| **Solopreneur Business** | `cmo_growth_hacker`, `cfo_operations`, `customer_success`, `legal_advisor` |
| **Creative & Media** | `book_cover_designer`, `video_scriptwriter`, `video_editor`, `slide_designer` |

Need a specialist that isn't listed? Just ask the coordinator to spawn one — it persists to YAML automatically (see [Example Usage Scenarios](#example-usage-scenarios)).

---

## Tool Catalog Reference

All tools are modular and can be assigned to any agent in `swarm_config.yaml` or during runtime spawning.

| Category | Tool | Parameters | Description |
| --- | --- | --- | --- |
| **Swarm Orchestration** | `spawn_agent` | `name`, `role`, `instruction`, `tool_names`, `persist=True` | Creates a new specialist agent dynamically and persists it to YAML. |
| | `list_swarm_agents` | _(none)_ | Returns the roster of all registered agents and their assigned tools. |
| | `delegate_to_agent` | `agent_name`, `task_prompt` | Dispatches a specific task directly to a named agent and returns the output. |
| **Artifact Management** | `save_file_as_artifact` | `filename`, `content`, `mime_type` | Saves text, markdown, or code as a versioned session artifact. |
| | `load_file_artifact` | `filename`, `version=None` | Loads a saved artifact from the current session (latest or specific version). |
| | `list_session_artifacts` | _(none)_ | Lists all artifact files created during the active session. |
| **Agent Skills** | `skills` | _(managed)_ | Native `SkillToolset` exposing `list_skills`, `load_skill`, and skill resources loaded from `skills/`. |
| **Real-time Context & Search** | `serper_search` | `query`, `num_results=5` | Google Web Search via Serper API (`google.serper.dev`). Reads `SERPER_API_KEY` from `.env`. |
| | `get_weather_forecast` | `location="London"` | Real-time weather conditions and 3-day forecast via wttr.in. |
| | `get_current_datetime` | `timezone="UTC"` | Current time, date, weekday, and ISO timestamp for any IANA timezone. |

> **Demo-only tools** — `main.py` additionally registers `google_search` (Google ADK built-in) and `dummy_web_search` (mock) for demonstration purposes. They are not part of the `adk web` / `adk run` tool catalog unless you add them in `swarm/agent.py`.

---

## Agent Skills

Agents can load standard Agent Skills from the project-root `skills/` directory. Each skill is a folder containing a `SKILL.md` front-matter file:

```
skills/
└── market-research/
    └── SKILL.md    # name + description front matter, then workflow instructions
```

The registry auto-discovers skills at startup and registers them as the `skills` toolset. Assign `skills` to any agent in the YAML config (the `generalist` and `researcher` already have it) to enable progressive disclosure — the agent lists available skills, loads the relevant one, and follows its workflow.

---

## Configuration Reference (`swarm_config.yaml`)

Agents and settings are declared hierarchically:

```yaml
version: '1.0'
swarm:
  name: adk_agent_swarm
  default_model: gemini-3.5-flash
  shared_state:
    task_board: []
    active_workers: []

agents:
  - name: coordinator
    role: Swarm Orchestrator and Dispatcher
    is_root: true                       # Marks the entry-point agent for the App
    model: gemini-3.5-flash
    instruction: |
      You are the Coordinator of an ADK Agent Swarm...
    tools:
      - spawn_agent
      - list_swarm_agents
      - delegate_to_agent
      - save_file_as_artifact
      - load_file_artifact
      - list_session_artifacts
      - get_weather_forecast
      - get_current_datetime

  - name: researcher
    role: General Technical Researcher
    model: gemini-3.5-flash
    instruction: |
      You are an expert researcher...
    tools:
      - skills
      - serper_search
      - get_current_datetime
      - get_weather_forecast
      - save_file_as_artifact
      - load_file_artifact
      - list_session_artifacts
    disallow_transfer_to_parent: false
```

### Agent Fields

- `name` _(string, required)_: Unique identifier for the agent (e.g. `coordinator`, `researcher`).
- `role` _(string, required)_: Brief summary of purpose and domain capability (used as the agent's description).
- `instruction` _(string, required)_: System instructions governing behavior and expectations.
- `is_root` _(bool, optional)_: Set to `true` for the primary dispatcher agent.
- `model` _(string, optional)_: Gemini model name (defaults to `swarm.default_model`).
- `tools` _(list of strings, optional)_: Names of tools assigned from the registry tool catalog.
- `disallow_transfer_to_parent` / `disallow_transfer_to_peers` _(bool, optional)_: ADK transfer constraint flags.

---

## Example Usage Scenarios

### 1. Spawning a New Specialist at Runtime

In the web UI or CLI, ask the coordinator:
> _"We need a database architect to design our PostgreSQL schema for a multi-tenant SaaS app. Please spawn a specialist named db_architect."_

The coordinator calls `spawn_agent`:

```json
{
  "name": "db_architect",
  "role": "PostgreSQL Database Architect",
  "instruction": "You design optimized, normalized, and performant SQL database schemas...",
  "tool_names": ["save_file_as_artifact", "load_file_artifact", "list_session_artifacts"],
  "persist": true
}
```

The agent is instantly usable in the session, linked into the coordinator's sub-agent hierarchy, and permanently added to `swarm_config.yaml`.

### 2. Delegating and Producing Artifacts

> _"Coordinator, please have the researcher analyze quantum computing breakthroughs in 2026, and save the report as 'quantum_2026.md'."_

The coordinator calls:

1. `delegate_to_agent(agent_name="researcher", task_prompt="Research 2026 quantum computing breakthroughs...")`
2. Researcher analyzes the breakthroughs and saves the findings via `save_file_as_artifact(filename="quantum_2026.md", content="...")`.
3. The result is stored as a session artifact and available for downstream specialist review.

### 3. Running a Business Task with Pre-built Specialists

> _"Coordinator, draft a 30-day content marketing plan for my new SaaS product and review the pricing strategy."_

The coordinator delegates to `cmo_growth_hacker` (marketing plan, using `serper_search` for market context) and `cfo_operations` (pricing review), then saves both deliverables as versioned artifacts in the current session.

---

## Documentation & Presentations

More writing about the project lives in [`docs/`](docs/):

- [`docs/article.md`](docs/article.md) — *Building a Self-Organizing Agent Swarm with Google ADK*: the long-form design article.
- [`docs/presentation.md`](docs/presentation.md) — Marp source for the slide deck (English), with rendered PDFs alongside it.
- `docs/presentation-th.pdf` / `docs/presentation-speaker-note-th.pdf` — Thai translations with speaker notes.

---

## Running Automated Tests

Run the full test suite using `pytest`:

```bash
uv run pytest -v
```

This validates:

- YAML parsing and agent hierarchy configuration.
- Runtime dynamic agent spawning with permanent disk persistence.
- Ephemeral agent spawning (`persist=False`).
- Execution of `delegate_to_agent` via runners.
- Versioned artifact creation, listing, and retrieval.
- `serper_search` error handling and mocked API responses.
- Weather and datetime tool behavior (including invalid-timezone fallback).
- Agent Skills discovery via `SkillToolset`.

---

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
