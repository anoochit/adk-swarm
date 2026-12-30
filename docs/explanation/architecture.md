# Explanation: Swarm Architecture & Design Decisions

This document explains *why* **ADK Agent Swarm** is structured the way it is, how its runtime components interact, and what trade-offs the design makes.

---

## System Topology

```mermaid
flowchart TD
    User([User / DevUI / API Client]) <--> FastAPI[FastAPI Server / ADK CLI]
    FastAPI <--> App["ADK App ('swarm' + EventsCompactionConfig)"]
    App <--> Coordinator[Root Coordinator Agent]

    subgraph Swarm Core
        Registry[(SwarmRegistry)]
        Config[(swarm/config/swarm_config.yaml)]
        Skills[(swarm/skills/*/SKILL.md)]
        MCP[(swarm/config/mcp.json)]
        Registry <-->|Read / Append| Config
        Skills -->|SkillToolset| Registry
        MCP -->|McpToolset| Registry
    end

    Coordinator <-->|Orchestration Tools| Registry
    Coordinator -->|delegate_to_agent / sub_agents| Specialists[27 Specialist Agents]

    subgraph Persistence
        Sessions[(SQLite / PostgreSQL Sessions)]
        Memory[(SQLite Memory)]
        Artifacts[(File / GCS Artifacts)]
        Wiki[(Second-Brain LLM Wiki: wiki/)]
    end

    FastAPI --> Sessions
    FastAPI --> Memory
    FastAPI --> Artifacts
    Specialists -.->|Inherited artifact_service & artifact_delta| Artifacts
    Coordinator -.->|recall: wiki_read / wiki_search / wiki_list / wiki_backlinks| Wiki
    Specialists -.->|librarian: wiki_write / wiki_delete / wiki_lint| Wiki
```

---

## Core Design Principles

### 1. Declarative YAML-First Composition

All agents live in `swarm/config/swarm_config.yaml` rather than hard-coded Python classes. This keeps agent prompts, models, and tool assignments diffable in Git, editable by non-engineers, and symmetric with runtime-spawned agents (which append identical YAML blocks back to the same file).

### 2. Late-Bound Shared Tool Catalog

`swarm/agent.py` registers every tool callable, `SkillToolset`, and `McpToolset` into `SwarmRegistry.tool_catalog` *before* loading YAML. Agents reference tools purely by string name (e.g., `serper_search`, `skills`, `mcp_fetch`). Decoupling tool code and transport connections from agent declarations lets many specialists share the same tools and makes unit testing trivial by injecting mock registries or monkeypatched functions.

### 3. Model Context Protocol (MCP) Standard Ecosystem Tooling

To avoid rewriting connectors for every database, SaaS platform, or filesystem interface, ADK Agent Swarm implements native MCP integration:
- **Universal Schema (`mcpServers`)**: Server configurations in `swarm/config/mcp.json` match the standard format used by Claude Desktop, Cursor, and VS Code, enabling immediate portability of server definitions.
- **Decoupled Architecture**: Transport parameters (binary commands, stdio arguments, HTTP URLs, auth headers) live strictly in `mcp.json`, while agent personas and their tool allowances remain cleanly expressed in `swarm_config.yaml`.
- **Fault-Tolerant Boot**: If a configured MCP server is unreachable or disabled at boot time, `SwarmRegistry` logs a warning and proceeds with initialization, ensuring offline external services do not take down the entire swarm.
- **Secure Process Execution**: Local `stdio` subprocess execution is gated by ADK's configuration guard; `SwarmRegistry.load_mcp_toolsets()` authorizes it explicitly (`_set_allow_config_stdio_servers(True)`) for the trusted `mcp.json` file, while other ADK entry points can still control it via `ADK_ALLOW_CONFIG_STDIO_MCP_SERVERS`.

### 4. Coordinator as an LLM Agent (Not a Hard-Coded Router)

The root `coordinator` is a full ADK `Agent` with orchestration tools (`spawn_agent`, `list_swarm_agents`, `delegate_to_agent`, `create_team`, `list_teams`, `set_agent_model`, `update_plan_steps`, `record_verify_attempt`), plus recall tools (`wiki_read`, `wiki_search`, `wiki_list`, `wiki_backlinks`) and the session artifact tools. Instead of static keyword routing, it reasons about the user's goal, inspects the roster, chains multiple specialists, or spawns a brand-new specialist when none fits. For multi-step deliverables it follows a plan/verify loop: save `plan.md`, track steps with `update_plan_steps`, collect per-agent `walkthroughs/*.md`, and have the independent `verifier` agent score the evidence — `record_verify_attempt` decides whether another fix/verify cycle is allowed (max 3 attempts) before the final `walkthrough.md` is written.

### 5. Dual Delegation Patterns & Artifact Scope Inheritance

ADK Agent Swarm supports two ways to route work:

1. **Programmatic Dispatch (`delegate_to_agent`)**: Used when the coordinator needs to inspect, aggregate, or chain outputs across multiple specialists. Under the hood, `delegate_to_agent` creates an `InMemoryRunner` for the target specialist and **inherits the parent invocation's `app_name`, `user_id`, `session_id`, and `artifact_service`**. As events stream, any `event.actions.artifact_delta` emitted by the worker is merged into the parent `tool_context.actions.artifact_delta`. This guarantees that worker-created files land directly in the user's active session instead of orphaned `swarm_task_*` directories.
2. **ADK Native Sub-Agent Transfer**: Every non-root agent is attached to `root_agent.sub_agents`, enabling direct hand-off when the user should converse straight with a specialist.

### 6. Artifact-First Deliverables (Text & Binary Multi-Media)

Dynamically spawned agents can easily forget to persist outputs if the coordinator writes a terse prompt. `SwarmRegistry.spawn_runtime_agent()` prevents this structurally by:
- Automatically appending `DEFAULT_ARTIFACT_TOOLS` (`save_artifact`, `load_artifact`, `list_artifacts`).
- Automatically appending `DEFAULT_ARTIFACT_INSTRUCTION` unless the prompt already mentions `save_artifact`.

The same versioned `ArtifactService` also stores binary outputs produced by `swarm/tools/media.py` (`image/png`, `video/mp4`, `audio/wav` from Imagen, Veo, Gemini TTS, and Lyria RealTime) and `swarm/tools/slidev.py` (`application/pdf` via `export_slidev_deck`). In addition, `swarm/tools/slidev.py` stages session Slidev artifacts into per-session live preview servers (`start_slidev_server` / `stop_slidev_server`) with Vite HMR hot-reload so agents can return clickable preview URLs directly in chat. Because artifacts are session-scoped, specialists can chain binary outputs — for example, `media_producer` or `video_generator` can render a keyframe with `generate_image` and pass its filename directly to `generate_video(..., reference_image_artifact=...)`.

### 7. Context Compaction, Guardrails & Local-First Persistence

Long multi-agent conversations quickly inflate token usage. `swarm/agent.py` enables ADK's `EventsCompactionConfig(compaction_interval=5, overlap_size=1)` on the `App` (tightened to `compaction_interval=3` when `token_saver: true` is set in `swarm_config.yaml`) so older turns are summarized periodically while keeping a 1-turn overlap for continuity.

In addition, `swarm/context_guard.py` attaches `before_model_guard` and `on_model_error_guard` callbacks to every `Agent` created by `SwarmRegistry`:
- **`before_model_guard`** proactively trims oversized `LlmRequest` payloads (truncating large parts in older turns and dropping oldest middle turns when exceeding the 3.2M-character budget) while preserving the initial prompt and recent turns.
- **`on_model_error_guard`** catches `400 INVALID_ARGUMENT` token-limit errors (exceeding `1,048,576` tokens) and returns a graceful `LlmResponse` instead of crashing the swarm.

For storage, `main.py` defaults to zero-config local persistence (`.adk/sessions.db`, `.adk/memory.db`, `.adk/artifacts/`) via standard ADK service URIs (`SESSION_SERVICE_URI`, `MEMORY_SERVICE_URI`, `ARTIFACT_SERVICE_URI`), allowing seamless promotion to PostgreSQL (`postgresql+asyncpg://`) or GCS (`gs://`) in Docker or cloud deployments without code changes.

### 8. Multi-Tiered Runtime Model Resilience & Dynamic Switching

Real-world AI systems must survive model quota spikes, rate limits, and outages without crashing multi-agent coordination. ADK Agent Swarm implements a 3-tier resilience architecture:

1. **Tier 1 (In-Flight Transparent Failover)**: Specialists using high-tier models (e.g., `gemini-4-carbon`, `gemini-4-neon`) are wrapped in ADK's `FallbackModel`. If the primary model returns a retriable HTTP error (429 Rate Limit / Quota, 500, 502, 503 Service Unavailable, 504 Timeout), ADK transparently rolls back request state and fails over through `swarm.fallback_models` (`gemini-3.8-flash`, then `gemini-3.5-flash`) within the exact same turn.
2. **Tier 2 (Delegation Runtime Error Recovery)**: If an unhandled model exception escapes to `delegate_to_agent`, the delegator catches the error, switches the target agent's model to `default_model`, and retries the subtask once, returning the output with a clear fallback recovery notice.
3. **Tier 3 (Dynamic Runtime Model Switching)**: The coordinator and users can dynamically inspect and switch any agent's LLM model on the fly using `set_agent_model(name, model, persist)`. If `persist=True`, the change is permanently recorded in `swarm/config/swarm_config.yaml`.

---

## Known Trade-Offs & Limitations

- **Single-file YAML persistence**: Appending spawned agents to one `swarm_config.yaml` is simple and transparent, but concurrent spawns could race on read-modify-write. High-concurrency production deployments should disable `persist=True` or move agent definitions into a database-backed registry.
- **No automatic agent retirement**: Persisted agents remain in `swarm_config.yaml` until manually pruned.
- **Delegated sub-sessions**: `delegate_to_agent` shares the parent `artifact_service` and session identifiers, while running each subtask in a fresh `InMemoryRunner` session so worker context stays focused on the delegated prompt.

For a narrative walkthrough of how these ideas evolved, see the [long-form design article](article.md).
