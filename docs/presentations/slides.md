---
theme: seriph
title: ADK Agent Swarm
info: |
  ## ADK Agent Swarm
  A Self-Organizing Multi-Agent System Built on Google ADK
class: text-center
drawings:
  persist: false
transition: slide-left
mdc: true
duration: 25min
---

# ADK Agent Swarm

## A Self-Organizing Multi-Agent System on Google ADK

Define an army of AI specialists in a single YAML file — then let the coordinator **spawn new specialists at runtime** when it meets a task no one anticipated.

<div class="pt-6 text-sm opacity-75">
Python 3.13+ · Google ADK ≥ 2.15 · Gemini 3.5 Flash · FastAPI · Docker · MIT
</div>

<!--
Welcome to ADK Agent Swarm. Today we'll walk through how to build a declarative, self-expanding multi-agent system on Google ADK that spawns and persists its own specialists at runtime.
-->

---
layout: two-cols
layoutClass: gap-8
---

# Why One Agent Isn't Enough

<v-clicks>

- **Instruction dilution** — packing every role into one giant prompt degrades accuracy on every single task.
- **Static multi-agent frameworks** — force you to hard-code every specialist up front.
- **The gap** — what happens when the coordinator encounters a domain nobody anticipated?

</v-clicks>

::right::

<div v-click class="mt-12 p-6 rounded-xl border border-blue-500/40 bg-blue-500/10">

### The ADK Swarm Answer

The coordinator **spawns new specialist agents at runtime**, equips them from a shared tool catalog, links them into its sub-agent hierarchy, and **persists them to YAML**.

*The swarm doesn't just execute — it evolves.*

</div>

<!--
Single monolithic agents degrade as prompts grow. Multi-agent systems solve specialization, and ADK Swarm adds runtime self-expansion with automatic disk persistence.
-->

---

# Architecture at a Glance

```mermaid {scale: 0.78}
flowchart TD
    User(["User / DevUI / CLI / FastAPI"]) <--> Coordinator["Root Coordinator Agent"]

    subgraph Swarm Core
        Registry[("SwarmRegistry")]
        Config[("swarm/config/swarm_config.yaml")]
        Skills[("swarm/skills/*/SKILL.md")]
        Registry <-->|"Read / Append"| Config
        Skills -->|"SkillToolset"| Registry
    end

    Coordinator <-->|"Orchestration Tools"| Registry
    Coordinator -->|"delegate_to_agent / sub_agents"| Specialists["17+ Specialist Agents"]

    subgraph Persistence
        Sessions[("SQLite / PostgreSQL Sessions")]
        Memory[("SQLite Memory")]
        Artifacts[("File / GCS Artifacts")]
    end

    Specialists -.->|"Inherited artifact_service & delta"| Artifacts
```

<!--
Three clean layers: declarative YAML configuration, the SwarmRegistry runtime brain, and a modular tool catalog backed by ADK's session, memory, and artifact services.
-->

---
layout: two-cols-header
layoutClass: gap-8
---

# Four Core Design Decisions

::left::

<v-clicks>

### 1. YAML-First, Code-Second
Agents live in `swarm/config/swarm_config.yaml` — diffable in Git, editable by non-engineers, and symmetric with runtime-spawned entries.

### 2. Late-Bound Tool Catalog
Tools register by string name *before* YAML loads, decoupling tool code from agent definitions.

</v-clicks>

::right::

<v-clicks>

### 3. Coordinator is an Agent
Not a brittle keyword router — a full LLM agent that reasons about delegation and decides when to spawn a new specialist.

### 4. Persistence by Default
`spawn_agent(persist=True)` writes new agents back to YAML (with deduplication). Ephemeral agents use `persist=False`.

</v-clicks>

<!--
These four principles keep the codebase small, testable, and easy to evolve over time.
-->

---

# Declarative Config: `swarm_config.yaml`

```yaml {1-5|7-16|18-24}
version: '1.0'
swarm:
  name: adk_agent_swarm
  default_model: gemini-3.5-flash

agents:
  - name: coordinator
    role: Swarm Orchestrator and Dispatcher
    is_root: true
    model: gemini-3.5-flash
    instruction: |
      You are the Coordinator of an ADK Agent Swarm...
    tools:
      - spawn_agent
      - list_swarm_agents
      - delegate_to_agent

  - name: researcher
    role: General Technical Researcher
    tools:
      - skills
      - serper_search
      - save_file_as_artifact
    disallow_transfer_to_parent: false
```

<div class="text-xs opacity-75 mt-2">
Default path: <code>swarm/config/swarm_config.yaml</code> · Override via <code>SWARM_CONFIG_PATH</code>
</div>

<!--
Step through the three highlighted blocks: swarm-level defaults, the root coordinator agent, and a specialist agent with late-bound tools.
-->

---

# Built-In Workforce: 17 Specialist Agents

| Category | Pre-Built Agents (`gemini-3.5-flash`) |
| --- | --- |
| **Orchestration** | `coordinator` *(root)* · `generalist` |
| **Research** | `researcher` |
| **Engineering & Ops** | `code_reviewer` · `security_auditor` · `docker_engineer` · `linux_admin` |
| **Children's Content** | `story_writer` · `childrens_editor` |
| **Solopreneur Business** | `cmo_growth_hacker` · `cfo_operations` · `customer_success` · `legal_advisor` |
| **Creative & Media** | `book_cover_designer` · `video_scriptwriter` · `video_editor` · `slide_designer` |

<div v-click class="mt-4 text-sm opacity-85">
Every specialist comes pre-equipped with versioned session artifact tools — and missing roles can be spawned on demand.
</div>

<!--
Out of the box, the swarm covers engineering, research, business operations, and creative media.
-->

---

# Modular Tool Catalog (`swarm/tools/`)

| Module | Tools | Capability |
| --- | --- | --- |
| `orchestration.py` | `spawn_agent` · `list_swarm_agents` · `delegate_to_agent` | Registry-bound swarm control |
| `artifacts.py` | `save_file_as_artifact` · `load_file_artifact` · `list_session_artifacts` | Versioned session deliverables |
| `search.py` | `serper_search` | Live Google Search via `google.serper.dev` |
| `environment.py` | `get_weather_forecast` · `get_current_datetime` | Real-time weather & IANA timezones |
| `swarm/skills/` | `skills` (`SkillToolset` → `list_skills`, `load_skill`) | Progressive skill discovery (`SKILL.md`) |

<div v-click class="mt-4">

```python
# Closure factory avoids globals and makes unit testing trivial
def create_orchestration_tools(registry: SwarmRegistry) -> list[Callable]:
    ...
```

</div>

<!--
All tools return structured dicts with a status field and handle errors gracefully without crashing the agent loop.
-->

---

# Dynamic Spawning & Persistence

```mermaid {scale: 0.72}
sequenceDiagram
    participant C as Coordinator
    participant R as SwarmRegistry
    participant Y as swarm_config.yaml
    participant A as New Agent

    C->>R: spawn_runtime_agent(name, role, instruction, tools, persist=True)
    R->>R: Validate uniqueness & append DEFAULT_ARTIFACT_INSTRUCTION
    R->>R: Resolve tools & auto-equip DEFAULT_ARTIFACT_TOOLS
    R->>A: Construct ADK Agent
    R->>R: Register & link to root_agent.sub_agents
    R->>Y: _persist_agent_to_yaml() (deduplicated)
    R-->>C: Ready immediately & survives restarts
```

<!--
Notice the two safety rails built into spawn_runtime_agent: auto-equipping artifact tools and auto-appending DEFAULT_ARTIFACT_INSTRUCTION so newly spawned agents always save their deliverables.
-->

---

# Delegation with Parent Artifact Inheritance

```python {1-7|9-11|13-17}
async def delegate_to_agent(agent_name: str, task_prompt: str, tool_context=None):
    inv = getattr(tool_context, "_invocation_context", None) if tool_context else None
    app_name = getattr(inv, "app_name", None) or "swarm"
    user_id = getattr(inv, "user_id", None) or "swarm_coordinator"
    session_id = inv.session.id if inv and inv.session else f"session_{agent_name}"

    runner = InMemoryRunner(agent=registry.get_agent(agent_name), app_name=app_name)

    # Inherit the parent's ArtifactService so worker files land in the active session
    if inv and getattr(inv, "artifact_service", None):
        runner.artifact_service = inv.artifact_service

    async for event in runner.run_async(user_id=user_id, session_id=session_id, ...):
        if tool_context and event.actions and event.actions.artifact_delta:
            tool_context.actions.artifact_delta.update(event.actions.artifact_delta)
        ...
```

<div v-click class="mt-2 text-sm opacity-85">
No stray <code>swarm_task_*</code> directories — worker deliverables appear immediately in the parent session.
</div>

<!--
Walk through how delegate_to_agent inherits the parent invocation's app_name, user_id, session_id, and artifact_service, and propagates artifact_delta back up to the coordinator.
-->

---
layout: two-cols
layoutClass: gap-8
---

# App Wiring & Compaction

```python {1-6|8-16}
# swarm/agent.py
registry = SwarmRegistry()
registry.register_tool("serper_search", serper_search)
registry.load_skills_toolset(DEFAULT_SKILLS_DIR)
for fn in create_swarm_tools(registry):
    registry.register_tool(fn.__name__, fn)

config_path = Path(
    os.environ.get("SWARM_CONFIG_PATH", str(DEFAULT_CONFIG_PATH))
)
registry.load_from_config(str(config_path))

app = App(
    name="swarm",
    root_agent=registry.agents[registry.root_agent_name],
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=5, overlap_size=1
    ),
)
```

::right::

# Every Runtime Surface

<v-clicks>

- **Visual DevUI**
  `uv run adk web . --port 8000`
- **Terminal REPL**
  `uv run adk run swarm`
- **ADK API Server**
  `uv run adk api_server swarm`
- **FastAPI Server (`main.py`)**
  `uv run python main.py`
  SQLite sessions & memory, local file artifacts, CORS, and optional DevUI.

</v-clicks>

<!--
EventsCompactionConfig keeps long multi-turn sessions compact, while main.py exposes the full ADK FastAPI server with persistent SQLite and file artifact backends.
-->

---
layout: two-cols
layoutClass: gap-8
---

# Universal Docker Deployment

Multi-stage `Dockerfile` (Python 3.13 + `uv`, non-root `adk` user, `/list-apps` healthcheck) + `docker-compose.yaml`:

```bash
# Default zero-config stack (SQLite + file artifacts)
docker compose up -d --build

# Optional production profiles
docker compose --profile postgres up -d
docker compose --profile proxy up -d
docker compose --profile observability up -d
docker compose --profile full up -d
```

::right::

# Pluggable Services

<v-clicks>

- **Core (`adk-swarm`)** — SQLite sessions/memory in `adk_data` volume + bind-mounted `./swarm/config`
- **`postgres`** — PostgreSQL 17 for ADK `DatabaseSessionService` (`postgresql+asyncpg://`)
- **`proxy`** — Caddy 2 with automatic HTTPS & `flush_interval -1` for `/run_sse`
- **`observability`** — Jaeger 2 OTLP collector & trace UI (`:16686`)

</v-clicks>

<!--
The exact same container image runs locally, on a single VPS with Caddy HTTPS, or on Cloud Run / Kubernetes with managed Postgres and GCS.
-->

---

# Session Walkthrough: End-to-End Pipeline

> *"Create a children's ebook about a robot learning to paint — 5 short stories, edited, with a cover concept and formatted outline."*

<v-clicks>

1. **Inspect roster** → finds `story_writer`, `childrens_editor`, `book_cover_designer`
2. **Spawn missing role** → `spawn_agent("ebook_formatter", persist=True)` writes to `swarm_config.yaml`
3. **Draft** → `story_writer` saves `story_1.md` … `story_5.md` as session artifacts
4. **Edit** → `childrens_editor` loads each artifact and saves `story_1_edited.md` …
5. **Art direct** → `book_cover_designer` saves `cover_concept.md`
6. **Compile** → `ebook_formatter` saves `ebook_content_outline.md`
7. **Deliver** → `coordinator` summarizes the full pipeline to the user

</v-clicks>

<!--
One natural-language prompt coordinates pre-built specialists, dynamically spawns a missing one, and shares versioned artifacts across the entire session.
-->

---
layout: two-cols
layoutClass: gap-8
---

# Modular Test Suite (`tests/`)

```bash
uv run pytest -v
```

<v-clicks>

- **`test_registry.py`** — YAML loading, persistence round-trip, ephemeral spawning, `DEFAULT_ARTIFACT_INSTRUCTION`, `SkillToolset` discovery
- **`test_tools.py`** — Async artifact lifecycle, delegated parent artifact scope & `artifact_delta`, mocked Serper API, weather & UTC fallback
- **`test_server.py`** — FastAPI `/list-apps` & session CRUD, SQLite/file URIs, `EventsCompactionConfig`, CORS

</v-clicks>

::right::

# Technical Stack

| Component | Technology |
| --- | --- |
| Runtime | Python ≥ 3.13 · `uv` |
| Framework | Google ADK ≥ 2.15 · Gemini 3.5 Flash |
| API & Proxy | FastAPI · Uvicorn · Caddy 2 |
| Storage | SQLite · PostgreSQL 17 · Local / GCS |
| Docs | Diátaxis (`docs/`) · Slidev |
| Testing | `pytest` · `pytest-asyncio` |

<!--
All 15 tests run fast and deterministically without hitting live LLM or search APIs.
-->

---
layout: center
class: text-center
---

# Get Started

```bash
git clone https://github.com/anoochit/adk-swarm.git
cd adk-swarm && uv sync
cp .env.example .env    # set GEMINI_API_KEY + SERPER_API_KEY

uv run python main.py          # FastAPI server + DevUI
docker compose up -d --build   # Universal container deployment
uv run pytest -v               # Run 15 automated tests
```

<div class="pt-6 text-sm opacity-75">
ADK Agent Swarm · Declarative · Self-Expanding · Persistent · MIT License
</div>

<!--
Thank you! Clone the repo, explore the Diátaxis documentation in docs/, and try spawning your first specialist agent.
-->
