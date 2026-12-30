# ADK Agent Swarm

[![Python Version](https://img.shields.io/badge/python-3.13%2B-blue.svg)](https://www.python.org/)
[![Google ADK](https://img.shields.io/badge/Google%20ADK-2.15%2B-green.svg)](https://github.com/google/adk)
[![License](https://img.shields.io/badge/license-MIT-purple.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)](tests/)

A flexible, production-ready **Agent Swarm Architecture** built upon the **Google Agent Development Kit (ADK)**.

It provides declarative agent definitions via YAML, dynamic runtime agent generation with automatic on-disk persistence, session-scoped versioned artifacts, native Agent Skills support, Model Context Protocol (MCP) server integrations, multi-media generation (image, video, voice, and music), Slidev live preview server & PDF export, and real-time environment intelligence (live web search, weather, and timezone timestamps).

The default configuration ships with **24 registered agents** (root `coordinator` + 23 specialists) spanning orchestration, engineering, research, knowledge curation, children's content, solopreneur business ops, and creative/multi-media production — all editable in a single `swarm/config/swarm_config.yaml`.

---

## Architecture Overview

```mermaid
flowchart TD
    User([User / CLI / Web UI / FastAPI]) <--> Coordinator[Root Coordinator Agent]

    subgraph Swarm Core
        Registry[(SwarmRegistry)]
        ConfigFile[(swarm/config/swarm_config.yaml)]
        Fallback[FallbackModel Chains]
        Registry <-->|Read / Write Persistence| ConfigFile
        Registry -.->|Wraps Agents| Fallback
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
    Coordinator -->|set_agent_model| Registry
    DynamicAgents -.->|persist=True| ConfigFile

    subgraph Tool Catalog
        T1[google_search]
        T1b[serper_search]
        T2[get_weather_forecast]
        T3[get_current_datetime]
        T4[save / load / list session artifacts]
        T5[skills: SkillToolset]
        T6[generate_image / video / voice / music]
        T7[export_slidev_deck / start & stop Slidev server]
        T8[set_agent_model]
        T9[mcp_fetch / MCP servers]
    end

    Researcher --> T1
    SecurityAuditor --> T1b
    Researcher --> T5
    Researcher --> T9
    Coordinator --> T2
    Coordinator --> T3
    Coordinator --> T4
    Coordinator --> T8
```

---

## Key Features

- **Declarative YAML Configuration (`swarm/config/swarm_config.yaml`)**: Define your swarm name, default model, coordinator agent, and specialist workforce cleanly in YAML (overridable via `SWARM_CONFIG_PATH`).
- **Dynamic Runtime Agent Spawning**: When the coordinator encounters a problem requiring a missing specialty, it invokes `spawn_agent` to construct and equip a new specialist agent on the fly. Spawned agents are automatically equipped with the session artifact tools and instructed to persist deliverables as artifacts.
- **Automatic Disk Persistence**: Spawned agents are automatically appended back to `swarm/config/swarm_config.yaml` (`persist=True` by default) so that dynamic agents survive application restarts.
- **Dual Delegation Options**:
  - Direct execution via `delegate_to_agent(agent_name, task_prompt)` and concurrent fan-out via `delegate_parallel(tasks)` — delegated workers inherit the parent session's `app_name`, `user_id`, `session_id`, and `artifact_service`, and propagate `artifact_delta` back so worker deliverables appear immediately in the parent session.
  - Per-agent `thinking_budget` configuration in `swarm_config.yaml` to minimize reasoning latency on routing and verification agents.
  - Native ADK sub-agent transfer hierarchies (all non-root agents are linked as `sub_agents` of the coordinator).
- **Session-Scoped Versioned Artifacts**: Full set of tools for saving, loading, and listing session deliverables (`save_artifact`, `load_artifact`, `list_artifacts`) across conversation rounds.
- **Automatic Context Compaction & Guardrails**: Configures ADK's `EventsCompactionConfig(compaction_interval=5, overlap_size=1)` (or `compaction_interval=3` when `token_saver: true`) on the `App` to keep long multi-turn sessions compact, paired with `before_model_guard` and `on_model_error_guard` in `swarm/context_guard.py` to proactively trim oversized requests and gracefully handle `400 INVALID_ARGUMENT` token-limit errors.
- **Native Agent Skills Support**: Agents can discover and execute standard Agent Skills (`swarm/skills/<skill-name>/SKILL.md`, plus optional `references/` and `assets/`) using Google ADK's native `SkillToolset` with `UnsafeLocalCodeExecutor` (progressive disclosure via `list_skills`, `load_skill`, and `load_skill_resource`). Includes `market-research`, `slidev-presentation`, and `document-export` skills.
- **Model Context Protocol (MCP) Integration**: Loads external tool servers from `swarm/config/mcp.json` (overridable via `SWARM_MCP_CONFIG_PATH`) — local stdio servers (`uvx`, `npx`) and remote SSE/HTTP servers — and exposes each under `mcp_<server_name>` (and `<server_name>`) in the tool catalog. Shipped with a `fetch` web-extraction server assigned to `researcher`.
- **Slidev Live Preview & PDF Export**: `slide_designer` pairs the `slidev-presentation` skill with `start_slidev_server`, `stop_slidev_server`, and `export_slidev_deck` to author Slidev decks, launch a live hot-reloading preview server returning clickable URLs in chat, and export decks directly to **PDF** (`slidev export`) as versioned session artifacts.
- **Multi-Media Generation (Image, Video, Voice, Music)**: Built-in `google-genai` tools (`generate_image`, `generate_video`, `generate_voice`, `generate_music`) powered by Imagen, Veo, Gemini TTS, and Lyria RealTime — saving generated PNG/JPEG, MP4, and WAV files directly as versioned session artifacts.
- **Tiered Gemini Model Routing & 3-Tier Resilience**: Each specialist in `swarm/config/swarm_config.yaml` is assigned an appropriate Gemini model (`gemini-4-carbon`, `gemini-4-neon`, `gemini-3.8-flash`, or `gemini-3.5-flash-lite`) matched to its reasoning depth and latency profile. Built-in 3-tier resilience ensures zero downtime:
  1. **Transparent in-flight failover** via ADK's `FallbackModel` on retriable HTTP errors (429 rate limit, 500, 502, 503, 504).
  2. **Delegation recovery** in `delegate_to_agent` retrying with `swarm.default_model` if a specialist model fails.
  3. **Runtime model switching** via `set_agent_model` allowing live updates with automatic YAML persistence.
- **Live Real-World Tools**: Equips agents with Google Search (`google_search`), Serper Google Search (`serper_search`), live weather (`get_weather_forecast`), and accurate datetime/timezone data (`get_current_datetime`).
- **Second-Brain LLM Wiki (`wiki/`)**: Persistent, git-tracked Markdown knowledge base (`wiki/index.md`, `wiki/log.md`, `wiki/SCHEMA.md`, plus `wiki/entities/`, `wiki/concepts/`, and `wiki/sources/` pages) curated by the `librarian` specialist using `wiki_read`, `wiki_write`, `wiki_delete`, `wiki_list`, `wiki_search`, `wiki_backlinks`, and `wiki_lint` (overridable via `SWARM_WIKI_DIR`).
- **Pre-built Specialist Workforce**: 24 registered agents (the root `coordinator` plus 23 specialists) for engineering, security, research, knowledge curation, content creation, solopreneur operations, and creative/multi-media production.
- **ADK Native Tooling & FastAPI Server**: Out-of-the-box support for `adk run` (terminal REPL), `adk web` (browser visual playground), `adk api_server`, and a configured FastAPI server (`main.py`) with SQLite session/memory persistence, local filesystem artifacts, and CORS.

---

## Project Structure

```
adk-swarm/
├── main.py                         # FastAPI server (get_fast_api_app + SQLite + file artifacts + CORS)
├── dashboard/
│   └── index.html                  # Self-contained Ops Dashboard UI (served at /dashboard)
├── swarm/                          # Self-contained ADK agent package
│   ├── __init__.py                 # Exports 'app' and 'root_agent' for ADK CLI discovery
│   ├── agent.py                    # App factory wiring registry, tools, skills & compaction
│   ├── registry.py                 # SwarmRegistry: manages tools, parses YAML, spawns agents
│   ├── config/
│   │   ├── swarm_config.yaml       # Declarative swarm configuration and persisted agents (24 registered agents)
│   │   └── mcp.json                # MCP server definitions (stdio / SSE / HTTP), shipped with 'fetch'
│   ├── skills/
│   │   ├── document-export/
│   │   │   └── SKILL.md            # Exportable PDF, DOCX, XLSX, CSV & HTML skill
│   │   ├── market-research/
│   │   │   └── SKILL.md            # Competitive & SWOT market research skill
│   │   └── slidev-presentation/
│   │       ├── SKILL.md            # Slidev presentation workflow skill
│   │       ├── references/         # Copy-ready Slidev layout & Mermaid patterns
│   │       └── assets/             # Swiss-Technical style.css, global-bottom.vue, package.json
│   └── tools/
│       ├── __init__.py             # Tool catalog re-exports & create_swarm_tools factory
│       ├── orchestration.py        # spawn_agent, list_swarm_agents, delegate_to_agent, delegate_parallel, set_agent_model, create_team, list_teams
│       ├── artifacts.py            # save_artifact, load_artifact, list_artifacts
│       ├── media.py                # generate_image, generate_video, generate_voice, generate_music
│       ├── slidev.py               # export_slidev_deck, start_slidev_server, stop_slidev_server
│       ├── search.py               # google_search, serper_search
│       ├── filesystem.py           # workspace_list, workspace_read, workspace_search, workspace_write, workspace_delete
│       ├── wiki.py                 # wiki_read, wiki_write, wiki_delete, wiki_list, wiki_search, wiki_backlinks, wiki_lint
│       └── environment.py          # get_weather_forecast, get_current_datetime
├── wiki/                           # Second-brain LLM Wiki (git-tracked: index.md, log.md, SCHEMA.md, entities/, concepts/, sources/)
├── tests/
│   ├── conftest.py                 # Shared pytest fixtures
│   ├── test_commands.py            # Slash command config & routing tests
│   ├── test_dashboard.py           # Ops dashboard & telemetry API tests
│   ├── test_filesystem_tools.py    # Workspace filesystem tool & path-safety tests
│   ├── test_mcp.py                 # MCP toolset loading (stdio/SSE/HTTP), timeouts & catalog resolution
│   ├── test_media.py               # Multi-media generation (image, video, voice, music) & agent tests
│   ├── test_model_fallback.py      # FallbackModel failover, delegation recovery & runtime model switching
│   ├── test_registry.py            # Registry, dynamic spawning, persistence & skills tests
│   ├── test_search.py              # Google Search & Serper search tool tests
│   ├── test_server.py              # FastAPI server, storage URIs, compaction & CORS tests
│   ├── test_teams.py               # Agent team creation & pattern tests
│   ├── test_tools.py               # Artifact, Slidev, Serper search, weather & datetime tool tests
│   ├── test_wiki.py                # Wiki structure & knowledge base tests
│   └── test_wiki_tools.py          # Wiki read/write/search/backlinks/lint tool tests
├── docs/                           # Diátaxis technical documentation & presentations
│   ├── README.md                   # Documentation hub (Tutorials, How-To, Reference, Explanation)
│   ├── tutorials/                  # Hands-on learning guides (getting-started.md)
│   ├── how-to/                     # Task recipes (agents, tools, skills, MCP, Docker deployment)
│   ├── reference/                  # Schemas, tools/registry API, server & env vars
│   ├── explanation/                # Architecture deep dive & long-form design article
│   └── presentations/              # Slidev interactive deck (slides.md, style.css) & PDF (presentation.pdf)
├── Dockerfile                      # Multi-stage Python 3.13 + uv production image
├── .dockerignore                   # Docker build context exclusions
├── docker-compose.yaml             # Universal Compose stack (core + postgres/proxy/observability profiles)
├── Caddyfile                       # Caddy reverse proxy config (automatic HTTPS + SSE streaming)
├── .env.example                    # Template for GEMINI_API_KEY / SERPER_API_KEY & deployment vars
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

Run the configured FastAPI server (SQLite session & memory services in `.adk/`, filesystem artifacts in `.adk/artifacts/`, event compaction, and CORS):

```bash
uv run python main.py
# or with auto-reload:
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

It also exposes `PATCH /apps/{app_name}/users/{user_id}/sessions/{session_id}/state` (accepting `{"state": {...}}`) to merge keys into an existing session's state via `EventActions.state_delta`.

##### Ops Dashboard

`main.py` serves a self-contained operations dashboard at **http://localhost:8000/dashboard** — no build step, no CDN, vanilla HTML/CSS/JS (`dashboard/index.html`). It also works standalone: open the file directly via `file://` and it defaults to `http://localhost:8000` as the API base (override with `?api=http://host:port` or the ⚙ settings dialog; the choice persists in `localStorage`).

| Tab | Contents |
| --- | --- |
| **Overview** | KPIs (agents/tools/MCP/skills), model-tier distribution, fallback chain, top tools, swarm config, role list |
| **Roster** | Searchable table of all registered agents (runtime `SwarmRegistry` truth, including runtime spawns) with model badges, fallback chains, tool chips, and a detail drawer showing the full instruction |
| **Sessions** | Per-user session list with an event timeline (text, function calls, transfers, artifact deltas) |
| **Artifacts** | Per-session artifact browser with version history and inline preview (text/images/downloads) |
| **Skills & MCP** | `SKILL.md` front-matter cards and MCP server configs (Authorization/secret header values are redacted server-side) |
| **Live Chat** | Streams the swarm over `POST /run_sse` — partial-token deltas, tool-call chips, artifact-save toasts, and a `POST /run` fallback |

Supporting telemetry APIs (also usable standalone):

- `GET /api/swarm/summary` — swarm name, model tiers, fallback config, counts
- `GET /api/swarm/roster` — full agent roster with instructions
- `GET /api/swarm/skills` — discovered `SKILL.md` packages
- `GET /api/swarm/mcp` — MCP config with secret header values redacted
- `GET /api/wiki/graph` — wiki knowledge graph nodes and edges

#### Option E: Docker & Docker Compose (Universal Deployment)

Build and launch the containerized FastAPI server anywhere (local, VPS, Cloud Run, Fly.io, Kubernetes):

```bash
# Default zero-config stack (SQLite sessions/memory + local file artifacts + bind-mounted swarm/config)
docker compose up -d --build

# Optional production profiles:
docker compose --profile postgres up -d        # + PostgreSQL 17 (set SESSION_SERVICE_URI in .env)
docker compose --profile proxy up -d           # + Caddy reverse proxy (automatic HTTPS & SSE streaming)
docker compose --profile observability up -d   # + Jaeger OTLP trace UI (http://localhost:16686)
docker compose --profile full up -d            # All services together
```

#### Environment Variables Reference

| Variable | Default | Description |
| --- | --- | --- |
| `GEMINI_API_KEY` | _(required)_ | Google AI Studio API key powering Gemini agents and multi-media tools (also accepts `GOOGLE_API_KEY`). |
| `SERPER_API_KEY` | _(optional)_ | Serper API key for `serper_search` live web search. |
| `MEDIA_IMAGE_MODEL` | `imagen-4.0-generate-001` | Default model override for `generate_image` (supports Imagen and `gemini-*` image models). |
| `MEDIA_VIDEO_MODEL` | `veo-3.0-generate-001` | Default Veo model override for `generate_video`. |
| `MEDIA_VOICE_MODEL` | `gemini-2.5-flash-preview-tts` | Default Gemini TTS model override for `generate_voice`. |
| `MEDIA_MUSIC_MODEL` | `models/lyria-realtime-exp` | Default Lyria RealTime model override for `generate_music`. |
| `SWARM_CONFIG_PATH` | `swarm/config/swarm_config.yaml` | Override path to the YAML swarm configuration file. |
| `SWARM_MCP_CONFIG_PATH` | `swarm/config/mcp.json` | Override path to the MCP server configuration file loaded by `SwarmRegistry.load_mcp_toolsets()`. |
| `SLIDEV_RUNTIME_DIR` | `.adk/slidev_runtime` | Cache directory for Slidev CLI, theme, Playwright, and staged server decks used by `swarm/tools/slidev.py`. |
| `SLIDEV_DEFAULT_PORT` | `3030` | Starting TCP port searched by `start_slidev_server` when `port` is omitted. |
| `SLIDEV_SERVER_HOST` | `127.0.0.1` | Bind interface for `start_slidev_server` (passing `--remote` to Slidev when set to a non-loopback host such as `0.0.0.0`). |
| `SLIDEV_PUBLIC_BASE_URL` | _(optional)_ | Public base URL override returned by `start_slidev_server` (e.g. behind a reverse proxy or container). |
| `SESSION_SERVICE_URI` | `sqlite:///.../.adk/sessions.db` | ADK session store URI used by `main.py`. |
| `MEMORY_SERVICE_URI` | `sqlite:///.../.adk/memory.db` | ADK memory store URI used by `main.py`. |
| `ARTIFACT_SERVICE_URI` | `file:///.../.adk/artifacts` | ADK artifact store URI used by `main.py`. |
| `ALLOWED_ORIGINS` | localhost + `*` | Comma-separated CORS origins for `main.py`. |
| `SERVE_WEB_INTERFACE` | `true` | Toggle serving the ADK DevUI from `main.py` (`true`/`1`/`yes`). |
| `ENABLE_DASHBOARD` | `true` | Toggle serving `/dashboard` and `/api/swarm/*` / `/api/wiki/graph` endpoints from `main.py`. |
| `SWARM_API_KEY` | _(optional)_ | Enable Bearer / `X-API-Key` authentication on API and agent-run routes in `main.py`. |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Bind host and port when running `python main.py`. |

---

## Included Specialist Agents

The default `swarm/config/swarm_config.yaml` uses `gemini-3.8-flash` as `swarm.default_model` and assigns each specialist an appropriate Gemini tier:

| Category | Agents | Assigned Models |
| --- | --- | --- |
| **Orchestration** | `coordinator` _(root)_, `generalist` | `gemini-4-neon`, `gemini-3.8-flash` |
| **Research & Docs** | `researcher`, `technical_writer` | `gemini-3.8-flash` |
| **Engineering & Ops** | `code_reviewer`, `security_auditor`, `docker_engineer`, `linux_admin` | `gemini-4-carbon` (review/security), `gemini-3.8-flash` (infra) |
| **Children's Content** | `story_writer`, `childrens_editor` | `gemini-3.8-flash`, `gemini-3.5-flash-lite` |
| **Solopreneur Business** | `cmo_growth_hacker`, `cfo_operations`, `customer_success`, `legal_advisor` | `gemini-4-carbon` (CFO/legal), `gemini-3.8-flash` (CMO), `gemini-3.5-flash-lite` (support) |
| **Creative & Media** | `book_cover_designer`, `video_scriptwriter`, `video_editor`, `slide_designer` | `gemini-4-neon` (slides), `gemini-3.8-flash` (cover/script), `gemini-3.5-flash-lite` (editor) |
| **Multi-Media Generation** | `media_producer`, `image_generator`, `video_generator`, `voice_artist`, `music_composer` | `gemini-4-neon` (producer), `gemini-3.8-flash` (image/video/voice/music) |

Need a specialist that isn't listed? Just ask the coordinator to spawn one — it persists to YAML automatically (see [Example Usage Scenarios](#example-usage-scenarios)).

### Configured Agent Teams

`swarm/config/swarm_config.yaml` also defines 5 agent teams (four `supervisor` teams and one `sequential` pipeline) that coordinate multiple specialists:

| Team | Pattern | Members | Purpose |
| --- | --- | --- | --- |
| `engineering_review_team` | `supervisor` | `code_reviewer`, `security_auditor`, `docker_engineer`, `linux_admin` | Full-stack engineering review covering code quality, security, Docker, and Linux ops. |
| `research_and_strategy_team` | `supervisor` | `researcher`, `cmo_growth_hacker`, `cfo_operations`, `legal_advisor`, `technical_writer` | Market research, growth strategy, financial operations, legal review, and technical writing. |
| `media_production_team` | `supervisor` | `media_producer`, `video_scriptwriter`, `image_generator`, `video_generator`, `voice_artist`, `music_composer` | End-to-end multimedia production including scripts, images, video, voiceovers, and music. |
| `content_publishing_team` | `supervisor` | `story_writer`, `childrens_editor`, `book_cover_designer`, `slide_designer` | Writing, editing, cover art, and Slidev presentation creation. |
| `knowledge_curation_team` | `sequential` | `researcher`, `librarian` | Sequential research and second-brain wiki ingestion pipeline. |

### Configured Slash Commands

`swarm/config/swarm_config.yaml` also defines 7 reusable slash commands under `commands:` that route prompts directly to a target agent or team:

| Command | Target | Purpose |
| --- | --- | --- |
| `/review` | `code_reviewer` | Run a code and security review on a target file, diff, or topic. |
| `/research` | `researcher` | Research a topic and save structured findings to the wiki. |
| `/sec` | `security_auditor` | Audit a file, endpoint, or feature for security vulnerabilities. |
| `/code-review` | `engineering_review_team` | Run the engineering review team on a change or module. |
| `/wiki` | `knowledge_curation_team` | Research a topic and ingest structured notes into the wiki. |
| `/slides` | `slide_designer` | Create a Slidev presentation on a given topic. |
| `/docs` | `technical_publishing_team` | Draft and proofread technical documentation. |

---

## Tool Catalog Reference

All tools are modular (organized under `swarm/tools/`) and can be assigned to any agent in `swarm/config/swarm_config.yaml` or during runtime spawning.

| Category | Tool | Parameters | Description |
| --- | --- | --- | --- |
| **Swarm Orchestration** | `spawn_agent` | `name`, `role`, `instruction`, `tool_names`, `persist=True` | Creates a new specialist agent dynamically, equips it with artifact tools & instructions, and persists it to YAML. |
| | `list_swarm_agents` | _(none)_ | Returns the roster of all registered agents, their active models, fallback chains, and assigned tools. |
| | `delegate_to_agent` | `agent_name`, `task_prompt` | Dispatches a specific task to a named agent **or team** with automatic fallback recovery to `default_model` on model failure, inheriting parent session scope. |
| | `create_team` | `name`, `members`, `pattern="supervisor"`, `description=""`, `instruction=""`, `max_iterations=3`, `persist=True` | Creates a new agent team (`supervisor`, `sequential`, `parallel`, or `loop`) at runtime and optionally persists it to `swarm_config.yaml`. |
| | `list_teams` | _(none)_ | Returns all configured and runtime-created agent teams with their patterns and members. |
| | `set_agent_model` | `agent_name`, `model`, `persist=True` | Dynamically changes the active LLM model of an agent at runtime, rebuilding its fallback chain and updating `swarm_config.yaml`. |
| **Artifact Management** | `save_artifact` | `filename`, `content`, `mime_type` | Saves text, markdown, or code as a versioned session artifact. |
| | `load_artifact` | `filename`, `version=None` | Loads a saved artifact from the current session (latest or specific version). |
| | `list_artifacts` | _(none)_ | Lists all artifact files created during the active session. |
| **Second-Brain Wiki** | `wiki_read` | `path` | Reads a Markdown page from `wiki/` by relative path. |
| | `wiki_write` | `path`, `content`, `summary="Updated page"` | Creates or updates a Markdown page in `wiki/` and appends to `wiki/log.md`. |
| | `wiki_delete` | `path`, `summary="Deleted page"` | Deletes a Markdown page from `wiki/` and logs the removal. |
| | `wiki_list` | `folder=""` | Lists Markdown pages in `wiki/` or a subfolder. |
| | `wiki_search` | `query` | Ranked search across `wiki/**/*.md` by keyword, frontmatter `tag`, and/or folder. |
| | `wiki_backlinks` | `path` | Finds all wiki pages linking to `path` via `[[wikilinks]]`. |
| | `wiki_lint` | _(none)_ | Audits `wiki/` for missing frontmatter, unindexed pages, and broken wikilinks. |
| **Workspace Filesystem** | `workspace_list` | `path="."`, `max_depth=2` | Lists files and directories in the workspace safely. |
| | `workspace_read` | `path`, `start_line=1`, `end_line=None` | Reads a text file from the workspace with optional line range. |
| | `workspace_search` | `query`, `path="."`, `max_results=30` | Searches for a text pattern across workspace files. |
| | `workspace_write` | `path`, `content`, `overwrite=True` | Writes or overwrites a file in the workspace. |
| | `workspace_delete` | `path` | Deletes a file from the workspace. |
| **Agent Skills** | `skills` | _(managed)_ | Native `SkillToolset` exposing `list_skills`, `load_skill`, and `load_skill_resource` loaded from `swarm/skills/`. |
| **Model Context Protocol (MCP)** | `mcp_<server_name>` or `<server_name>` | _(managed)_ | Native `McpToolset` loaded from `swarm/config/mcp.json`. Connects to local stdio (`uvx`, `npx`) or remote SSE/HTTP MCP servers. |
| **Slidev Presentations** | `export_slidev_deck` | `slides_artifact="slides.md"`, `output_filename=None`, `with_clicks=False` | Exports a Slidev Markdown artifact to **PDF** (`application/pdf`) and saves it as a session artifact. |
| | `start_slidev_server` | `slides_artifact="slides.md"`, `port=None` | Starts (or hot-reloads) a live Slidev dev server for a session artifact and returns clickable `url`, `presenter_url`, and `overview_url`. |
| | `stop_slidev_server` | `port=None` | Stops the active Slidev dev server for the current session (or a specific port). |
| **Multi-Media Generation** | `generate_image` | `prompt`, `output_filename="generated_image.png"`, `aspect_ratio="1:1"`, `negative_prompt=None`, `model=None` | Generates an image via Imagen (or `gemini-*` image model) and saves it as a versioned session artifact. |
| | `generate_video` | `prompt`, `output_filename="generated_video.mp4"`, `aspect_ratio="16:9"`, `duration_seconds=8`, `reference_image_artifact=None`, `negative_prompt=None`, `model=None` | Generates a text-to-video or image-to-video clip via Google Veo and saves the MP4 as a session artifact. |
| | `generate_voice` | `text`, `output_filename="generated_voice.wav"`, `voice_name="Kore"`, `speaker_voices=None`, `style_instructions=None`, `model=None` | Synthesizes single- or multi-speaker speech via Gemini TTS and saves a RIFF WAV artifact (`audio/wav`). |
| | `generate_music` | `prompt`, `output_filename="generated_music.wav"`, `duration_seconds=15`, `bpm=None`, `density=None`, `brightness=None`, `model=None` | Composes an instrumental track via Lyria RealTime and saves a 48 kHz stereo WAV artifact (`audio/wav`). |
| **Real-time Context & Search** | `google_search` | _(none — AgentTool wrapper)_ | Google Search via ADK's built-in `google_search` tool, wrapped in an `AgentTool` so multi-tool agents can use it alongside custom tools. |
| | `serper_search` | `query`, `num_results=5` | Google Web Search via Serper API (`google.serper.dev`). Reads `SERPER_API_KEY` from `.env`. |
| | `get_weather_forecast` | `location="London"` | Real-time weather conditions and 3-day forecast via wttr.in. |
| | `get_current_datetime` | `timezone="UTC"` | Current time, date, weekday, and ISO timestamp for any IANA timezone. |

---

## Agent Skills

Agents can load standard Agent Skills from the `swarm/skills/` directory. Each skill is a folder containing a `SKILL.md` front-matter file:

```
swarm/skills/
├── market-research/
│   └── SKILL.md                # Competitive & SWOT market research workflow
└── slidev-presentation/
    ├── SKILL.md                # Slidev presentation authoring, live preview & export workflow
    ├── references/
    │   └── slide-patterns.md   # Copy-ready Slidev layouts & Mermaid theme
    └── assets/                 # style.css, global-bottom.vue, package.json
```

The registry auto-discovers skills at startup and registers them as the `skills` toolset. Assign `skills` to any agent in the YAML config (`generalist`, `researcher`, and `slide_designer` already have it) to enable progressive disclosure — the agent lists available skills, loads the relevant `SKILL.md` and supporting resources on demand, and follows its workflow.

---

## Model Context Protocol (MCP)

Swarm natively supports MCP servers configured via `swarm/config/mcp.json` (overridable via `SWARM_MCP_CONFIG_PATH`). The configuration follows the standard `mcpServers` format:

```json
{
  "mcpServers": {
    "fetch": {
      "command": "uvx",
      "args": ["mcp-server-fetch"],
      "description": "Web fetch and content extraction MCP tool"
    },
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "./data"]
    },
    "remote_service": {
      "url": "https://example.com/mcp",
      "transport": "sse",
      "headers": { "Authorization": "Bearer YOUR_TOKEN" }
    }
  }
}
```

Registered MCP servers are exposed in the swarm tool catalog under `mcp_<server_name>` (e.g. `mcp_fetch`) as well as `<server_name>` (e.g. `fetch`). You can assign them to agents in `swarm/config/swarm_config.yaml` or pass them when spawning agents dynamically:

```yaml
  - name: researcher
    tools:
      - skills
      - serper_search
      - mcp_fetch
```

---

## Configuration Reference (`swarm/config/swarm_config.yaml`)

Agents and settings are declared hierarchically:

```yaml
version: '1.0'
swarm:
  name: adk_agent_swarm
  default_model: gemini-3.8-flash
  fallback_models:
    - gemini-2.5-flash                  # Global fallback model chain
  auto_fallback: true                   # Wrap models with FallbackModel automatically
  shared_state:
    task_board: []
    active_workers: []

agents:
  - name: coordinator
    role: Swarm Orchestrator and Dispatcher
    is_root: true                       # Marks the entry-point agent for the App
    model: gemini-4-neon
    fallback_models:                    # Optional agent-specific fallback chain
      - gemini-3.8-flash
      - gemini-2.5-flash
    instruction: |
      You are the Coordinator of an ADK Agent Swarm...
    tools:
      - spawn_agent
      - list_swarm_agents
      - delegate_to_agent
      - set_agent_model
      - save_artifact
      - load_artifact
      - list_artifacts
      - get_weather_forecast
      - get_current_datetime

  - name: researcher
    role: General Technical Researcher
    model: gemini-3.8-flash
    instruction: |
      You are an expert researcher...
    tools:
      - skills
      - serper_search
      - mcp_fetch
      - get_current_datetime
      - get_weather_forecast
      - save_artifact
      - load_artifact
      - list_artifacts
    disallow_transfer_to_parent: false
```

### Agent Fields

- `name` _(string, required)_: Unique identifier for the agent (e.g. `coordinator`, `researcher`).
- `role` _(string, required)_: Brief summary of purpose and domain capability (used as the agent's description).
- `instruction` _(string, required)_: System instructions governing behavior and expectations.
- `is_root` _(bool, optional)_: Set to `true` for the primary dispatcher agent.
- `model` _(string, optional)_: Gemini model name (defaults to `swarm.default_model`).
- `fallback_models` _(list of strings, optional)_: Ordered list of fallback models for in-flight failover (defaults to `swarm.fallback_models`).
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
  "tool_names": ["save_artifact", "load_artifact", "list_artifacts"],
  "persist": true
}
```

The agent is instantly usable in the session, linked into the coordinator's sub-agent hierarchy, and permanently added to `swarm/config/swarm_config.yaml`.

### 2. Delegating and Producing Artifacts

> _"Coordinator, please have the researcher analyze quantum computing breakthroughs in 2026, and save the report as 'quantum_2026.md'."_

The coordinator calls:

1. `delegate_to_agent(agent_name="researcher", task_prompt="Research 2026 quantum computing breakthroughs...")`
2. Researcher analyzes the breakthroughs and saves the findings via `save_artifact(filename="quantum_2026.md", content="...")`.
3. The result is stored as a session artifact and available for downstream specialist review.

### 3. Running a Business Task with Pre-built Specialists

> _"Coordinator, draft a 30-day content marketing plan for my new SaaS product and review the pricing strategy."_

The coordinator delegates to `cmo_growth_hacker` (marketing plan, using `serper_search` for market context) and `cfo_operations` (pricing review), then saves both deliverables as versioned artifacts in the current session.

### 4. Creating, Previewing, and Exporting a Slidev Presentation

> _"Create a 10-slide technical presentation about Zero-Trust Architecture for Kubernetes with a Mermaid diagram, run the Slidev preview server so I can view it, and export it to PDF."_

The coordinator delegates to `slide_designer`, which loads the `slidev-presentation` skill (`SKILL.md`, `references/slide-patterns.md`, and Swiss-Technical starter assets), saves `slides.md` and companion files via `save_artifact`, calls `start_slidev_server` to return the live Slidev URL (plus presenter and overview links) in chat, and calls `export_slidev_deck` to persist `slides.pdf` as a session artifact. When you are done previewing, ask to stop the server and `slide_designer` calls `stop_slidev_server`.

### 5. Generating Multi-Media Assets (Image, Video, Voice, Music)

> _"Produce a 10-second launch teaser for our AI coffee roaster: generate a hero image, animate it into a short video, record an energetic voiceover, and compose an upbeat lo-fi backing track."_

The coordinator delegates to `media_producer` (or individual specialists `image_generator`, `video_generator`, `voice_artist`, `music_composer`), which creates the hero visual via `generate_image`, passes it as `reference_image_artifact` into `generate_video`, synthesizes narration with `generate_voice`, composes the backing score with `generate_music`, and saves a production manifest via `save_artifact`.

---

## Documentation & Presentations

Full technical documentation lives in [`docs/`](docs/README.md) and is organized using the [Diátaxis](https://diataxis.fr/) framework:

- **Tutorials**: [`docs/tutorials/getting-started.md`](docs/tutorials/getting-started.md) — step-by-step first session, delegation, and dynamic agent spawning.
- **How-To Guides**: [Add a Specialist Agent](docs/how-to/add-specialist-agent.md) · [Switch Models & Fallbacks](docs/how-to/switch-models-and-fallbacks.md) · [Create a Custom Tool](docs/how-to/create-custom-tool.md) · [Use MCP Tools](docs/how-to/use-mcp-tools.md) · [Add an Agent Skill](docs/how-to/add-agent-skill.md) · [Deploy with Docker](docs/how-to/deploy-with-docker.md).
- **Reference**: [YAML Configuration & Roster](docs/reference/configuration.md) · [Tools & Registry API](docs/reference/tools-api.md) · [Server, CLI & Environment Variables](docs/reference/server-and-env.md).
- **Explanation**: [Swarm Architecture & Design Decisions](docs/explanation/architecture.md) · [Long-Form Design Article](docs/explanation/article.md).
- **Presentations**: [`docs/presentations/slides.md`](docs/presentations/slides.md) — interactive [Slidev](https://sli.dev/) deck styled with the design system from [`docs/presentations/presentation.pdf`](docs/presentations/presentation.pdf) (`cd docs/presentations && npm install && npm run dev`, or `npm run build` for static SPA).

---

## Running Automated Tests

Run the full test suite using `pytest`:

```bash
uv run pytest -v
```

The modular test suite under [`tests/`](tests/) validates:

- **`tests/test_commands.py`** — Slash command configuration and routing tests.
- **`tests/test_dashboard.py`** — Ops dashboard UI serving and `/api/swarm/*` / `/api/wiki/graph` telemetry endpoint tests.
- **`tests/test_filesystem_tools.py`** — Workspace filesystem tools (`workspace_list`, `workspace_read`, `workspace_search`, `workspace_write`, `workspace_delete`) and path-safety tests.
- **`tests/test_registry.py`** — YAML parsing and sub-agent hierarchy wiring, dynamic spawning with permanent disk persistence, ephemeral spawning (`persist=False`), automatic `DEFAULT_ARTIFACT_INSTRUCTION` injection, and Agent Skills discovery via `SkillToolset`.
- **`tests/test_model_fallback.py`** — Multi-tiered model resilience: automatic `FallbackModel` resolution and in-flight 429/500 retriable failover, delegation runtime error recovery to `default_model`, dynamic `set_agent_model` tool execution, and YAML configuration updates.
- **`tests/test_search.py`** — Google Search (`google_search`) and Serper search (`serper_search`) tool tests.
- **`tests/test_teams.py`** — Agent team creation (`create_team`, `list_teams`) and `supervisor` / `sequential` / `parallel` / `loop` pattern tests.
- **`tests/test_tools.py`** — Versioned artifact creation/listing/retrieval, delegated agent inheritance of parent session/artifact scope and `artifact_delta` propagation, `export_slidev_deck` validation and mocked PDF export, `start_slidev_server` / `stop_slidev_server` lifecycle and hot-reload reuse, `serper_search` error handling and mocked API responses, and weather/datetime tools (including invalid-timezone fallback).
- **`tests/test_media.py`** — Validation and mocked end-to-end tests for `generate_image` (Imagen & Gemini), `generate_video` (Veo text-to-video & image-to-video polling), `generate_voice` (single- and multi-speaker WAV wrapping), `generate_music` (Lyria RealTime stereo WAV streaming), and YAML wiring of the 5 media specialist agents.
- **`tests/test_mcp.py`** — MCP configuration loading (missing file, invalid JSON, stdio, SSE/HTTP transports, `disabled` servers), default/custom timeouts, agent-level MCP tool resolution, and graceful `close_mcp_toolsets()` shutdown.
- **`tests/test_server.py`** — FastAPI server app discovery and session lifecycle, SQLite & filesystem storage URIs, `EventsCompactionConfig`, and CORS headers.
- **`tests/test_wiki.py`** & **`tests/test_wiki_tools.py`** — Second-brain wiki structure and `wiki_read` / `wiki_write` / `wiki_delete` / `wiki_list` / `wiki_search` / `wiki_backlinks` / `wiki_lint` tool tests.

---

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
