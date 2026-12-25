# Building a Self-Organizing Agent Swarm with Google ADK

## How to Build a Declarative, Self-Expanding Multi-Agent System That Spawns Its Own Specialists at Runtime

---

> **TL;DR** — We built an open-source Agent Swarm framework on top of Google's Agent Development Kit (ADK) that lets you define an army of AI specialists in a single YAML file, then watch the coordinator spawn brand-new agents on the fly when it encounters a task no existing specialist can handle. Spawned agents are automatically persisted to disk, survive restarts, and immediately join the swarm's hierarchy. The system ships with live web search, weather intelligence, timezone-aware timestamps, versioned session artifacts, Slidev live preview server & PDF export, multi-media generation (image, video, voice, and music), Model Context Protocol (MCP) server support, native ADK Skills support, a git-tracked second-brain Markdown wiki with graph visualization, configured multi-agent teams, and a plan/verify workflow (`update_plan_steps` + `record_verify_attempt` + an independent `verifier` agent) — all wirable from configuration.

---

## Table of Contents

- [Building a Self-Organizing Agent Swarm with Google ADK](#building-a-self-organizing-agent-swarm-with-google-adk)
  - [How to Build a Declarative, Self-Expanding Multi-Agent System That Spawns Its Own Specialists at Runtime](#how-to-build-a-declarative-self-expanding-multi-agent-system-that-spawns-its-own-specialists-at-runtime)
  - [Table of Contents](#table-of-contents)
  - [The Problem: Why One Agent Isn't Enough](#the-problem-why-one-agent-isnt-enough)
  - [Architecture at a Glance](#architecture-at-a-glance)
  - [Core Design Decisions](#core-design-decisions)
    - [1. YAML-First, Code-Second](#1-yaml-first-code-second)
    - [2. Shared Tool Catalog with Late Binding](#2-shared-tool-catalog-with-late-binding)
    - [3. The Coordinator is an Agent, Not a Router](#3-the-coordinator-is-an-agent-not-a-router)
    - [4. Persistence by Default](#4-persistence-by-default)
  - [The Configuration Layer: `swarm/config/swarm_config.yaml`](#the-configuration-layer-swarmconfigswarm_configyaml)
  - [The Registry: Brain of the Swarm](#the-registry-brain-of-the-swarm)
    - [Tool Catalog Management](#tool-catalog-management)
    - [Config Loading \& Agent Construction](#config-loading--agent-construction)
    - [YAML Persistence](#yaml-persistence)
  - [Tool System Deep Dive](#tool-system-deep-dive)
    - [Factory Pattern for Registry-Bound Tools](#factory-pattern-for-registry-bound-tools)
    - [Real-Time Intelligence Tools](#real-time-intelligence-tools)
  - [Dynamic Agent Spawning \& Persistence](#dynamic-agent-spawning--persistence)
  - [Delegation Patterns: Two Ways to Route Work](#delegation-patterns-two-ways-to-route-work)
    - [Pattern 1: `delegate_to_agent` (Programmatic Dispatch)](#pattern-1-delegate_to_agent-programmatic-dispatch)
    - [Pattern 2: ADK Native Sub-Agent Transfer](#pattern-2-adk-native-sub-agent-transfer)
  - [Session Artifacts: Versioned Deliverables](#session-artifacts-versioned-deliverables)
  - [Agent Skills: Progressive Capability Discovery](#agent-skills-progressive-capability-discovery)
  - [ADK Integration: CLI, Web UI \& API Server](#adk-integration-cli-web-ui--api-server)
  - [Testing Strategy](#testing-strategy)
    - [Configuration \& Hierarchy Tests](#configuration--hierarchy-tests)
    - [Persistence Round-Trip Tests](#persistence-round-trip-tests)
    - [Ephemeral Agent Tests](#ephemeral-agent-tests)
    - [Artifact Integration Tests](#artifact-integration-tests)
    - [External API Mocking \& FastAPI Server Tests](#external-api-mocking--fastapi-server-tests)
  - [Putting It All Together: A Real Session Walkthrough](#putting-it-all-together-a-real-session-walkthrough)
  - [Lessons Learned \& Future Directions](#lessons-learned--future-directions)
    - [What Worked Well](#what-worked-well)
    - [Current Limitations](#current-limitations)
    - [Future Directions](#future-directions)
  - [Technical Stack Summary](#technical-stack-summary)
  - [Getting Started](#getting-started)

---

## The Problem: Why One Agent Isn't Enough

Modern LLM-based agents excel at focused tasks — summarization, code review, creative writing — but struggle when you need them to juggle fundamentally different domains in a single conversation. A monolithic agent with a giant system prompt quickly suffers from instruction dilution: the more responsibilities you pack into one prompt, the worse each individual capability performs.

The classic solution is **multi-agent orchestration**: a coordinator that understands the high-level goal and dispatches sub-tasks to specialist agents, each with a sharp, focused instruction set. But most multi-agent frameworks require you to hard-code every specialist up front. What happens when the coordinator encounters a task type nobody anticipated?

That's the gap **ADK Swarm** fills. The coordinator can **spawn new specialist agents at runtime**, wire them with tools from a shared catalog, and — critically — **persist them back to the configuration file** so they're available in every future session. The swarm doesn't just execute; it *evolves*.

---

## Architecture at a Glance

```mermaid
flowchart TD
    User(["User / CLI / Web UI / FastAPI"]) <--> Coordinator["Root Coordinator Agent"]

    subgraph "Swarm Core"
        Registry[("SwarmRegistry")]
        ConfigFile[("swarm/config/swarm_config.yaml")]
        Registry <-->|"Read / Write Persistence"| ConfigFile
    end

    Coordinator <-->|"Look up & delegate"| Registry

    subgraph "Specialist Agents"
        Researcher["researcher"]
        CodeReviewer["code_reviewer"]
        SecurityAuditor["security_auditor"]
        Generalist["generalist"]
        Librarian["librarian"]
        DynamicAgents["Dynamically Spawned..."]
    end

    Coordinator -->|"delegate_to_agent"| Researcher
    Coordinator -->|"delegate_to_agent"| CodeReviewer
    Coordinator -->|"delegate_to_agent"| SecurityAuditor
    Coordinator -->|"ADK sub-agent transfer"| Generalist
    Coordinator -->|"spawn_agent"| DynamicAgents

    subgraph "Tool Catalog"
        T1["serper_search / google_search"]
        T2["get_weather_forecast"]
        T3["get_current_datetime"]
        T4["save / load / list artifacts"]
        T5["spawn_agent / list_swarm_agents / teams"]
        T6["skills (SkillToolset)"]
        T7["wiki_read / wiki_write / wiki_delete / wiki_search / wiki_lint"]
    end

    Researcher --> T1 & T4
    SecurityAuditor --> T1
    Coordinator --> T2 & T3 & T5
    Generalist --> T6
    Librarian --> T7
```

The architecture separates three concerns cleanly:

| Layer | Responsibility | Implementation |
| ------- | --------------- | ---------------- |
| **Configuration** | Declarative agent definitions | `swarm/config/swarm_config.yaml` (YAML) |
| **Registry** | Agent lifecycle, tool binding, persistence | `SwarmRegistry` (`swarm/registry.py`) |
| **Tools** | Capabilities agents can invoke | `swarm/tools/` (`orchestration`, `artifacts`, `media`, `slidev`, `search`, `environment`, `wiki`) |

---

## Core Design Decisions

### 1. YAML-First, Code-Second

Agents are defined declaratively in YAML — name, role, instruction, model, and tool assignments. The Python code never hard-codes agent definitions. This means:

- **Non-engineers** can add agents by editing a YAML file.
- **Version control** diffs show exactly what changed in the swarm composition.
- **Dynamic agents** persisted at runtime produce YAML entries identical to hand-written ones.

### 2. Shared Tool Catalog with Late Binding

Tools are registered by name in a central catalog *before* agents are loaded. When an agent definition references `tools: [serper_search, save_file_as_artifact, mcp_fetch]`, the registry resolves those strings to actual Python callables, Agent Skills (`SkillToolset`), or MCP tools (`McpToolset`) at load time. This decouples tool implementation and external server transport details from agent definition and allows the same tool to be shared across many agents. Standard MCP servers configured in `swarm/config/mcp.json` are automatically mapped into the catalog under `mcp_<server_name>`.

### 3. The Coordinator is an Agent, Not a Router

The coordinator is itself a full LLM agent (not a programmatic router). It has its own system prompt, can reason about which specialist to invoke, and can decide to spawn a new one if none fits. This makes the routing decision flexible and context-aware rather than keyword-matched.

### 4. Persistence by Default

When `spawn_agent` is called with `persist=True` (the default), the new agent is written back to `swarm/config/swarm_config.yaml`. This is a deliberate choice: the system learns from its own operational needs. Ephemeral agents (`persist=False`) are supported for one-off, throwaway tasks.

---

## The Configuration Layer: `swarm/config/swarm_config.yaml`

The configuration file ([swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml), overridable via `SWARM_CONFIG_PATH`) is the single source of truth for the swarm's composition. Out of the box, it defines **28 agents** (the root `coordinator`, an independent `verifier`, and 26 specialists) across orchestration, research, engineering & ops, children's content, solopreneur business, creative media, multi-media generation, and knowledge curation — using `gemini-3.5-flash` as `swarm.default_model` with tiered Gemini models (`gemini-4-carbon`, `gemini-4-neon`, `gemini-3.5-flash`, `gemini-3.5-flash-lite`) matched to each specialist's role. It also defines 5 agent teams (four `supervisor` teams and one `sequential` pipeline):

```yaml
version: '1.0'
swarm:
  name: adk_swarm
  default_model: gemini-3.5-flash
  fallback_models:
    - gemini-3.5-flash
    - gemini-3.8-flash
  auto_fallback: true
  shared_state:
    task_board: []
    active_workers: []

agents:
  - name: coordinator
    role: Swarm Orchestrator and Dispatcher
    is_root: true
    model: gemini-3.5-flash
    instruction: |
      You are the Coordinator of an ADK Agent Swarm.
      ...
      Multi-step Workflow:
      1. Save `plan.md` (`save_file_as_artifact`) and initialize `update_plan_steps`.
      2. Delegate subtasks; require each agent to save `walkthroughs/<agent_name>.md`.
      3. Update `update_plan_steps`, then delegate to `verifier` and call `record_verify_attempt`.
      4. On failure with `can_retry=True`, delegate targeted fixes and re-verify (max 3 attempts).
      5. Save the final `walkthrough.md` with observed verification results.
    tools:
      - spawn_agent
      - list_swarm_agents
      - create_team
      - list_teams
      - set_agent_model
      - delegate_to_agent
      - update_plan_steps
      - record_verify_attempt
      - save_file_as_artifact
      - load_file_as_artifact
      - list_session_artifacts
      - get_weather_forecast
      - get_current_datetime
      - wiki_read
      - wiki_search
      - wiki_list
      - wiki_backlinks

  - name: verifier
    role: Independent Plan & Walkthrough Verifier
    model: gemini-3.5-flash
    instruction: |
      You are an independent verifier for the ADK Agent Swarm.
      Load `plan.md` and `walkthroughs/*.md`, check whether every
      acceptance criterion is backed by concrete evidence, and
      return a concise PASS or FAIL status...
    tools:
      - load_file_as_artifact
      - list_session_artifacts
      - save_file_as_artifact

  - name: researcher
    role: General Technical Researcher
    model: gemini-3.5-flash
    instruction: |
      You are an expert researcher. Use `skills`, `serper_search`
      (1-3 focused queries), and `mcp_fetch` to find accurate,
      up-to-date web information...
    tools:
      - skills
      - serper_search
      - mcp_fetch
      - get_current_datetime
      - get_weather_forecast
      - save_file_as_artifact
      - load_file_artifact
      - list_session_artifacts
    disallow_transfer_to_parent: false
```

**Key schema fields:**

| Field | Type | Purpose |
| ------- | ------ | --------- |
| `name` | `string` | Unique agent identifier (used in spawn/delegate calls) |
| `role` | `string` | Maps to ADK `Agent.description` — visible to the coordinator for routing |
| `is_root` | `bool` | Marks the entry-point agent; all others become its `sub_agents` |
| `instruction` | `string` | System prompt defining agent behavior |
| `model` | `string` | Gemini model override (falls back to `swarm.default_model`) |
| `tools` | `list[str]` | Tool names resolved from the shared catalog |
| `disallow_transfer_to_parent` | `bool` | ADK transfer constraint — prevents agents from handing control back up |

---

## The Registry: Brain of the Swarm

The `SwarmRegistry` class ([swarm/registry.py](../../swarm/registry.py)) is the central nervous system. Its responsibilities:

### Tool Catalog Management

```python
class SwarmRegistry:
    def __init__(self, default_model: str = "gemini-3.5-flash"):
        self.agents: dict[str, Agent] = {}
        self.tool_catalog: dict[str, Any] = {}
        self.root_agent_name: str | None = None
        self.config_path: str | None = None

    def register_tool(self, name: str, tool_fn_or_obj: Any) -> None:
        self.tool_catalog[name] = tool_fn_or_obj
```

Tools are registered as named entries before config loading. This includes plain functions (`serper_search`, `get_weather_forecast`, `get_current_datetime`), orchestration & artifact callables, and composite toolsets (`SkillToolset`, `McpToolset`).

### Config Loading & Agent Construction

The `load_from_config` method parses YAML, constructs `google.adk.agents.Agent` instances, resolves tool references, and wires the sub-agent hierarchy:

```python
def load_from_config(self, config_path: str) -> Agent:
    with open(self.config_path, "r") as f:
        data = yaml.safe_load(f)

    for item in data.get("agents", []):
        resolved_tools = [
            self.tool_catalog[t]
            for t in item.get("tools", [])
            if t in self.tool_catalog
        ]
        agent = Agent(
            name=item["name"],
            model=item.get("model", self.default_model),
            instruction=item.get("instruction", "").strip(),
            description=item.get("role"),
            tools=resolved_tools,
        )
        self.agents[item["name"]] = agent

    # Wire non-root agents as sub_agents of root
    if root_agent:
        root_agent.sub_agents = [
            a for name, a in self.agents.items()
            if name != self.root_agent_name
        ]
```

This automatic sub-agent wiring means every specialist is immediately available to the coordinator for ADK's native transfer mechanism.

### YAML Persistence

When a runtime-spawned agent needs to survive restarts, the registry appends its definition to the YAML file:

```python
def _persist_agent_to_yaml(self, name, role, instruction, tool_names, model):
    with open(self.config_path, "r") as f:
        data = yaml.safe_load(f)

    # Deduplication guard
    for existing in data["agents"]:
        if existing.get("name") == name:
            return

    data["agents"].append({
        "name": name, "role": role, "model": model,
        "instruction": instruction, "tools": tool_names,
    })

    with open(self.config_path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)
```

The deduplication guard ensures idempotency — spawning the same agent name twice won't create duplicate YAML entries.

---

## Tool System Deep Dive

All tools are modularized under [swarm/tools/](../../swarm/tools/) (`orchestration.py`, `artifacts.py`, `media.py`, `slidev.py`, `search.py`, `environment.py`, and `wiki.py`) and follow a consistent pattern: they accept typed parameters, return structured dictionaries with a `status` field, and gracefully handle errors.

### Factory Pattern for Registry-Bound Tools

Tools that need access to the registry (`spawn_agent`, `list_swarm_agents`, `delegate_to_agent`, `create_team`, `list_teams`, `update_plan_steps`, `record_verify_attempt`) are created via `create_orchestration_tools(registry)` in [swarm/tools/orchestration.py](../../swarm/tools/orchestration.py) and re-exported with the artifact, environment, and wiki tools by `create_swarm_tools(registry)` in [swarm/tools/\_\_init\_\_.py](../../swarm/tools/__init__.py):

```python
def create_orchestration_tools(registry: SwarmRegistry) -> list[Callable]:
    def spawn_agent(name, role, instruction, tool_names=None,
                    persist=True, tool_context=None):
        agent = registry.spawn_runtime_agent(...)
        return {"status": "success", "agent": {...}}

    def list_swarm_agents(tool_context=None):
        return {"status": "success", "agents": registry.list_agents()}

    async def delegate_to_agent(agent_name, task_prompt, tool_context=None):
        agent = registry.get_agent(agent_name)
        # Inherit parent app/user/session & artifact_service, stream events,
        # and propagate artifact_delta back to the parent session
        return {"status": "success", "agent": agent_name, "output": output_text}

    def create_team(name, pattern, members, tool_context=None):
        # Persist a new supervisor/sequential team to YAML
        return {"status": "success", "team": {...}}

    def update_plan_steps(steps, tool_context=None):
        # Track plan.md step statuses (pending / in_progress / done)
        return {"status": "success", "steps": [...]}

    def record_verify_attempt(status, can_retry, issues, tool_context=None):
        # Record a verifier PASS/FAIL attempt and its retry budget
        return {"status": "success", "attempt": {...}}

    return [spawn_agent, list_swarm_agents, delegate_to_agent,
            create_team, list_teams, update_plan_steps, record_verify_attempt]
```

This closure-based factory avoids globals and makes testing straightforward — inject a mock registry and get mock tools.

### Real-Time Intelligence Tools

The swarm ships with three environment-awareness tools plus a Google Search wrapper:

**`google_search`** — An `AgentTool` wrapping a dedicated search sub-agent that uses ADK's built-in `google_search` tool. The Gemini API does not allow mixing the built-in `google_search` tool with custom function-calling tools on the same agent, so this wrapper exists for agents that must search without pulling in `SERPER_API_KEY`. In the default configuration it is registered in the catalog but unassigned — all search-capable agents (`generalist`, `researcher`, `security_auditor`, …) use `serper_search` instead. Instructions limit search to 1–3 focused queries per request.

**`serper_search`** — Production web search via the Serper API (google.serper.dev). Returns organic results, Knowledge Graph entries, and "People Also Ask" data:

```python
def serper_search(query: str, num_results: int = 5) -> dict:
    api_key = os.getenv("SERPER_API_KEY")
    payload = json.dumps({"q": query, "num": num_results})
    # POST to google.serper.dev/search
    # Returns: organic[], knowledge_graph, people_also_ask[]
```

**`get_weather_forecast`** — Live weather via wttr.in with current conditions and a 3-day forecast:

```python
def get_weather_forecast(location: str = "London") -> dict:
    url = f"https://wttr.in/{encoded_loc}?format=j1"
    # Returns: temperature, humidity, wind, 3-day forecast
```

**`get_current_datetime`** — Timezone-aware timestamps using Python's `zoneinfo` module with graceful UTC fallback for invalid timezones:

```python
def get_current_datetime(timezone: str = "UTC") -> dict:
    tz = zoneinfo.ZoneInfo(timezone)
    now = datetime.now(tz)
    return {"datetime_iso": now.isoformat(), "date": ..., "weekday": ...}
```

---

## Dynamic Agent Spawning & Persistence

This is the system's signature capability. When the coordinator encounters a task requiring a specialty not present in the swarm, it calls `spawn_agent`:

```
User: "We need a database architect to design our PostgreSQL schema."
Coordinator thinks: No db_architect in the roster. I'll spawn one.
Coordinator calls: spawn_agent(
    name="db_architect",
    role="PostgreSQL Database Architect",
    instruction="You design optimized, normalized database schemas...",
    tool_names=["save_file_as_artifact"],
    persist=True
)
```

What happens under the hood:

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant R as SwarmRegistry
    participant Y as swarm/config/swarm_config.yaml
    participant A as New Agent

    C->>R: spawn_runtime_agent(name, role, instruction, tools, persist=True)
    R->>R: Validate name uniqueness
    R->>R: Append DEFAULT_ARTIFACT_INSTRUCTION (if absent)
    R->>R: Resolve tool_names & auto-append artifact tools
    R->>A: Construct Agent(name, model, instruction, tools)
    R->>R: Register in self.agents
    R->>R: Append to root_agent.sub_agents
    R->>Y: _persist_agent_to_yaml()
    Y-->>R: YAML updated on disk
    R-->>C: Return Agent instance
```

The `spawn_runtime_agent` method also **auto-equips artifact tools** (`save_file_as_artifact`, `load_file_artifact`, `list_session_artifacts`) and appends `DEFAULT_ARTIFACT_INSTRUCTION` (unless `save_file_as_artifact` is already mentioned) on every new agent, ensuring all specialists know to persist deliverables without explicit configuration:

```python
DEFAULT_ARTIFACT_TOOLS = [
    "save_file_as_artifact",
    "load_file_artifact",
    "list_session_artifacts",
]

def spawn_runtime_agent(self, name, role, instruction, tool_names=None, persist=True):
    final_instruction = instruction.strip()
    if "save_file_as_artifact" not in final_instruction:
        final_instruction = f"{final_instruction}\n\n{DEFAULT_ARTIFACT_INSTRUCTION}"

    final_tools = list(tool_names) if tool_names else []
    for default_tool in DEFAULT_ARTIFACT_TOOLS:
        if default_tool in self.tool_catalog and default_tool not in final_tools:
            final_tools.append(default_tool)
    # ... construct, register, and persist both final_instruction and final_tools
```

---

## Delegation Patterns: Two Ways to Route Work

ADK Swarm supports two distinct delegation mechanisms:

### Pattern 1: `delegate_to_agent` (Programmatic Dispatch)

The coordinator explicitly calls the `delegate_to_agent` tool with a target agent name and a task prompt. Under the hood, this spins up an `InMemoryRunner`, **inherits the parent session's `app_name`, `user_id`, `session_id`, and `artifact_service`**, streams the worker's events, and propagates any `event.actions.artifact_delta` back to the parent `tool_context.actions`:

```python
async def delegate_to_agent(agent_name, task_prompt, tool_context=None):
    agent = registry.get_agent(agent_name)
    inv = getattr(tool_context, "_invocation_context", None) if tool_context else None
    app_name = getattr(inv, "app_name", None) or "swarm"
    user_id = getattr(inv, "user_id", None) or "swarm_coordinator"
    session_id = (
        inv.session.id
        if inv and getattr(inv, "session", None)
        else f"session_{agent_name}"
    )

    runner = InMemoryRunner(agent=agent, app_name=app_name)
    if inv and getattr(inv, "artifact_service", None):
        runner.artifact_service = inv.artifact_service

    await runner.session_service.create_session(
        app_name=app_name, user_id=user_id, session_id=session_id
    )

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=Content(role="user", parts=[Part(text=task_prompt)]),
    ):
        if tool_context and event.actions and event.actions.artifact_delta:
            tool_context.actions.artifact_delta.update(event.actions.artifact_delta)
        if event.content and event.content.parts:
            for part in event.content.parts:
                if getattr(part, "text", None):
                    response_chunks.append(part.text)

    return {"status": "success", "agent": agent_name, "output": "".join(response_chunks).strip()}
```

Inheriting the parent artifact context ensures that deliverables saved by a delegated worker land directly in the user's active session (no stray per-worker artifact folders) and are immediately visible to the coordinator and downstream specialists.

**When to use**: When the coordinator needs to process the specialist's output before returning to the user (filtering, aggregation, multi-step workflows).

### Pattern 2: ADK Native Sub-Agent Transfer

Because all specialist agents are wired as `sub_agents` of the coordinator, ADK's built-in transfer mechanism is also available. The coordinator can simply mention the agent and ADK handles the routing internally.

**When to use**: For simple pass-through where the user interacts directly with the specialist.

---

## Session Artifacts: Versioned Deliverables

Every agent in the swarm can produce **versioned artifacts** — files stored within the ADK session that survive across conversation turns:

```python
async def save_file_as_artifact(filename, content, mime_type="text/plain",
                                 tool_context=None):
    part = genai_types.Part(
        inline_data=genai_types.Blob(
            mime_type=mime_type,
            data=content.encode("utf-8"),
        )
    )
    version = await tool_context.save_artifact(filename=filename, artifact=part)
    return {"status": "success", "filename": filename, "version": version}
```

The artifact system supports:

| Operation | Tool | Description |
| ----------- | ------ | ------------- |
| **Create/Update** | `save_file_as_artifact` | Saves content with automatic version numbering |
| **Read** | `load_file_artifact` | Retrieves by filename, optionally at a specific version |
| **Index** | `list_session_artifacts` | Lists all artifact filenames in the session |

Artifacts are stored using ADK's `ArtifactService` — in-memory during unit tests (`InMemoryArtifactService`), or persisted on the local filesystem under `.adk/artifacts/` when running the FastAPI server (`main.py`, configurable via `ARTIFACT_SERVICE_URI`). Each save increments the version counter, creating a full history of revisions.

**Example workflow**: A coordinator delegates a research task. The researcher produces `quantum_2026.md` as an artifact. The coordinator then delegates an editing task to a code reviewer, who loads the artifact, reviews it, and saves `quantum_2026_reviewed.md`.

---

## Agent Skills: Progressive Capability Discovery

ADK Swarm integrates Google ADK's native **Skills** system for progressive capability disclosure. Skills are structured packages stored in the `swarm/skills/` directory:

```
swarm/skills/
├── market-research/
│   └── SKILL.md
└── slidev-presentation/
    ├── SKILL.md
    ├── references/
    │   └── slide-patterns.md
    └── assets/
        ├── style.css
        ├── global-bottom.vue
        └── package.json
```

The registry discovers and loads skills at startup:

```python
def load_skills_toolset(self, skills_dir="skills") -> SkillToolset | None:
    p = Path(skills_dir).resolve()
    has_skills = any(
        child.is_dir() and (child / "SKILL.md").exists()
        for child in p.iterdir()
    )
    if has_skills:
        skills = load_skills_from_dir(p)
        toolset = SkillToolset(skills=skills)
        self.register_tool("skills", toolset)
        return toolset
```

Once loaded, agents with the `skills` tool can:

- **`list_skills`** — Browse available skills by name and description.
- **`load_skill`** — Read the full skill instructions and apply them to the current task.
- **`load_skill_resource`** — Load a specific supporting file (`references/`, `assets/`, `scripts/`) on demand.

This creates a "just-in-time knowledge" pattern where agents don't need to have every capability pre-loaded — they discover and apply specialized workflows on demand.

---

## ADK Integration: CLI, Web UI & API Server

The swarm integrates seamlessly with every ADK runtime surface through the [swarm/](../../swarm/) package and the configured FastAPI server in [main.py](../../main.py):

```python
# swarm/__init__.py
from .agent import app, root_agent

# swarm/agent.py
PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = PACKAGE_DIR / "config" / "swarm_config.yaml"
DEFAULT_SKILLS_DIR = PACKAGE_DIR / "skills"
DEFAULT_MCP_CONFIG_PATH = PACKAGE_DIR / "config" / "mcp.json"

def _build() -> App:
    registry = SwarmRegistry()
    registry.register_tool("google_search", create_google_search_tool())
    registry.register_tool("serper_search", serper_search)
    registry.register_tool("get_weather_forecast", get_weather_forecast)
    registry.register_tool("get_current_datetime", get_current_datetime)
    registry.load_skills_toolset(DEFAULT_SKILLS_DIR)

    mcp_config_path = Path(os.environ.get("SWARM_MCP_CONFIG_PATH", str(DEFAULT_MCP_CONFIG_PATH)))
    registry.load_mcp_toolsets(mcp_config_path)

    for fn in create_swarm_tools(registry):
        registry.register_tool(fn.__name__, fn)

    config_path = Path(os.environ.get("SWARM_CONFIG_PATH", str(DEFAULT_CONFIG_PATH)))
    registry.load_from_config(str(config_path))

    return App(
        name="swarm",
        root_agent=registry.agents[registry.root_agent_name],
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=5,
            overlap_size=1,
        ),
    )

app = _build()
root_agent = app.root_agent
```

By exporting `app` and `root_agent` at the package level, the ADK CLI discovers the swarm automatically, while `main.py` wraps it with `get_fast_api_app` backed by SQLite sessions/memory (`.adk/sessions.db`, `.adk/memory.db`), filesystem artifacts (`.adk/artifacts/`), and configurable CORS:

| Command | Surface | Use Case |
| --------- | --------- | ---------- |
| `uv run adk web . --port 8000` | Browser DevUI | Visual playground with conversation history |
| `uv run adk run swarm` | Terminal REPL | Interactive CLI session |
| `uv run adk api_server swarm` | HTTP API | ADK CLI API server |
| `uv run python main.py` | FastAPI Server | Persistent SQLite sessions/memory, file artifacts, CORS & DevUI |

---

## Testing Strategy

The modular test suite under [tests/](../../tests/) (`conftest.py`, `test_registry.py`, `test_model_fallback.py`, `test_tools.py`, `test_search.py`, `test_media.py`, `test_mcp.py`, `test_teams.py`, `test_wiki.py`, `test_wiki_tools.py`, `test_dashboard.py`, `test_server.py`) validates the system at multiple levels:

### Configuration & Hierarchy Tests

```python
def test_load_from_config(sample_config):
    root_agent = registry.load_from_config(sample_config)
    assert root_agent.name == "coordinator"
    assert len(root_agent.sub_agents) == 1
    assert root_agent.sub_agents[0].name == "researcher"
```

### Persistence Round-Trip Tests

Verifies that dynamically spawned agents survive a full reload cycle:

```python
def test_spawn_runtime_agent_permanent_persistence(sample_config):
    registry.spawn_runtime_agent(
        name="crypto_analyst", role="Crypto Market Analyst",
        instruction="Analyze cryptographic tokens.", persist=True
    )

    # Reload from YAML
    fresh_registry = SwarmRegistry()
    fresh_registry.load_from_config(sample_config)
    assert "crypto_analyst" in fresh_registry.agents
```

### Ephemeral Agent Tests

Confirms that `persist=False` agents don't pollute the config:

```python
def test_spawn_runtime_agent_ephemeral(sample_config):
    registry.spawn_runtime_agent(name="ephemeral_agent", persist=False)
    with open(sample_config) as f:
        data = yaml.safe_load(f)
    assert "ephemeral_agent" not in [a["name"] for a in data["agents"]]
```

### Artifact Integration Tests

Full async tests in `tests/test_tools.py` cover both the save → list → load artifact lifecycle (`InMemoryArtifactService`) and delegated worker artifact scope inheritance (`PerAgentFileArtifactService`), verifying that workers save under the parent app/session and propagate `artifact_delta` without creating stray `swarm_task_*` directories:

```python
@pytest.mark.asyncio
async def test_artifact_tools():
    save_res = await save_tool(filename="report.txt", content="Hello", tool_context=ctx)
    assert save_res["status"] == "success"

    load_res = await load_tool(filename="report.txt", tool_context=ctx)
    assert load_res["content"] == "Hello"
```

### External API Mocking & FastAPI Server Tests

- `tests/test_tools.py` tests `serper_search` with both error cases (missing API key, empty query) and mocked success responses, `export_slidev_deck` validation and mocked PDF export, `start_slidev_server` / `stop_slidev_server` lifecycle and hot-reload reuse, plus weather and datetime tools (including invalid-timezone UTC fallback).
- `tests/test_media.py` tests `generate_image` (Imagen & Gemini), `generate_video` (Veo text-to-video & image-to-video polling), `generate_voice` (single- and multi-speaker WAV wrapping), `generate_music` (Lyria RealTime stereo WAV streaming), and the 5 media specialist agents in `swarm_config.yaml`.
- `tests/test_model_fallback.py` covers automatic `FallbackModel` resolution, transparent 429/500 in-flight failover, delegation recovery to `default_model`, and runtime `set_agent_model` execution with/without YAML persistence.
- `tests/test_teams.py` validates loading configured teams from YAML, runtime `create_team` across all patterns, YAML persistence, and validation errors.
- `tests/test_wiki.py` / `tests/test_wiki_tools.py` cover wiki write/read/list/log, search ranking with tag filters, backlinks, linting, and path-traversal blocking.
- `tests/test_search.py` validates the `google_search` `AgentTool` wrapper construction.
- `tests/test_dashboard.py` validates the dashboard HTML, `/api/swarm/summary` & `/api/swarm/roster` counts, packaged skill discovery, MCP endpoint secret redaction, and the `/api/wiki/graph` endpoint.
- `tests/test_mcp.py` validates MCP config loading (missing file, invalid JSON, stdio, SSE/HTTP, `disabled` servers), default/custom timeouts, agent tool resolution, and graceful session shutdown.
- `tests/test_server.py` validates FastAPI app discovery (`/list-apps`), session creation/deletion lifecycle, SQLite & filesystem storage URIs, `EventsCompactionConfig`, and CORS headers.

```python
def test_serper_search_mocked_success(monkeypatch):
    monkeypatch.setenv("SERPER_API_KEY", "test_key")
    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen)
    res = serper_search("Google ADK", num_results=3)
    assert res["organic"][0]["title"] == "Google ADK Docs"
```

Run the full suite:

```bash
uv run pytest -v
```

---

## Putting It All Together: A Real Session Walkthrough

Here's what a complete interaction looks like — combining pre-built specialists with dynamic runtime spawning:

```
User: "Create a children's ebook about a robot learning to paint.
       I need 5 short stories, edited, with a cover concept and formatted outline."

Coordinator:
  1. Checks roster → finds story_writer, childrens_editor, book_cover_designer
  2. Notices no ebook_formatter exists → calls spawn_agent(name="ebook_formatter", persist=True)
  3. Delegates to story_writer: "Write 5 short stories about a robot painter..."
  4. story_writer saves story_1.md through story_5.md as session artifacts
  5. Delegates to childrens_editor: "Review and polish these stories..."
  6. childrens_editor loads each artifact, edits, saves story_1_edited.md through story_5_edited.md
  7. Delegates to book_cover_designer: "Create a cover concept and render it..."
  8. book_cover_designer renders a concept image with `generate_image` and saves cover_concept.md as an artifact
  9. Delegates to ebook_formatter: "Compile the final ebook content outline..."
  10. ebook_formatter saves ebook_content_outline.md as an artifact
  11. Coordinator summarizes the full pipeline to the user
```

Every artifact is versioned and shared across the parent session, the newly spawned `ebook_formatter` is persisted to `swarm/config/swarm_config.yaml`, and the entire workflow is orchestrated by a single natural-language request.

---

## Lessons Learned & Future Directions

### What Worked Well

- **YAML-first design** dramatically lowered the barrier to swarm customization. Adding a new specialist is a 10-line YAML block.
- **Auto-persistence** of spawned agents creates an organic growth pattern — the swarm adapts to workload over time.
- **Closure-based tool factories** made testing painless by decoupling tool logic from framework internals.
- **ADK's native sub-agent wiring** eliminated the need for a custom routing layer.

### Current Limitations

- **Single-file persistence** — `swarm/config/swarm_config.yaml` can grow large if agents accumulate. A directory-based layout (one YAML per agent) would scale better.
- **No agent retirement** — Once persisted, there's no mechanism to deprecate or remove agents. A TTL or usage-based pruning system would help.
- **Synchronous YAML writes** — Under concurrent spawning, the YAML read-modify-write cycle could race. A locking mechanism or database-backed registry would be safer for production.

### Future Directions

1. **Inter-agent messaging** — Allow agents to communicate directly with each other without routing through the coordinator.
2. **Distributed session & artifact backends** — `main.py` already backs sessions and memory with local SQLite and artifacts with the local filesystem; scaling out to PostgreSQL/Cloud SQL and GCS/S3 is the next step for multi-node deployments.
3. **Agent capability negotiation** — Let the coordinator query agents about their capabilities before delegation, rather than relying solely on role descriptions.
4. **Tool marketplace** — A registry of community-contributed tools that agents can install on demand.
5. **Observability dashboard** — Trace delegation chains, artifact production, and agent utilization metrics.

---

## Technical Stack Summary

| Component | Technology | Version |
| ----------- | ----------- | --------- |
| Runtime | Python | ≥ 3.13 |
| Agent Framework | Google ADK | ≥ 2.15.0 |
| LLM | Tiered Gemini (`gemini-4-carbon`, `gemini-4-neon`, `gemini-3.5-flash`, `gemini-3.5-flash-lite`; fallback chain adds `gemini-3.8-flash`) | — |
| Multi-Media Gen | Google GenAI (Imagen 4, Veo 3, Gemini TTS, Lyria RealTime) | — |
| Slidev Presentations | `@slidev/cli` (live preview server) + Playwright Chromium (PDF export) | — |
| HTTP Server | FastAPI + Uvicorn (via `get_fast_api_app`) | — |
| Persistence | SQLite (sessions & memory) + Local Filesystem (artifacts) | — |
| Configuration | YAML (PyYAML) | ≥ 6.0.4 |
| Package Manager | uv | Latest |
| Validation | Pydantic | ≥ 2.14.4 |
| Testing | pytest + pytest-asyncio | ≥ 9.2.0 |
| Environment | python-dotenv | ≥ 1.0.0 |
| Web Search | Serper API | — |
| Weather | wttr.in | — |

---

## Getting Started

```bash
# Clone and install
git clone https://github.com/anoochit/adk-swarm.git
cd adk-swarm
uv sync

# Configure API keys
cp .env.example .env
# Edit .env with your GEMINI_API_KEY and SERPER_API_KEY

# Launch the visual playground
uv run adk web . --port 8000

# Or run the FastAPI server with SQLite + file artifact persistence
uv run python main.py

# Or run interactively in the terminal
uv run adk run swarm

# Run tests
uv run pytest -v
```

---

*ADK Swarm is open source under the MIT License. Built with [Google Agent Development Kit (ADK)](https://github.com/google/adk) and [Gemini](https://ai.google.dev/).*
