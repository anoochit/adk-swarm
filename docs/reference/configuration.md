# Reference: YAML Configuration & Built-In Roster

Default location: [swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml)  
Override via environment variable: `SWARM_CONFIG_PATH`

---

## Top-Level Schema

```yaml
version: '1.0'
swarm:
  name: adk_swarm
  default_model: gemini-3.5-flash
  fallback_models:
    - gemini-3.5-flash
    - gemini-3.5-flash-lite
  auto_fallback: true
  token_saver: true
  shared_state:
    task_board: []
    active_workers: []
agents:
  - name: coordinator
    ...
```

### `swarm` Section

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `name` | `string` | — | Human-readable swarm identifier stored in `SwarmRegistry.config_metadata`. |
| `default_model` | `string` | `gemini-3.5-flash` | Default Gemini model assigned to agents that omit `model` or during error recovery. |
| `fallback_models` | `list[string]` | `[default_model]` | Global list of fallback models tried sequentially upon retriable errors (HTTP 429, 500, 502, 503, 504). |
| `auto_fallback` | `bool` | `true` | If `true`, automatically assigns `FallbackModel` to every agent whose primary model differs from `default_model`. |
| `token_saver` | `bool` | `false` | If `true`, defaults `thinking_budget` to `0` for agents without an explicit budget and tightens `EventsCompactionConfig` `compaction_interval` to `3`. |
| `shared_state` | `object` | `{}` | Optional metadata dictionary stored in `SwarmRegistry.config_metadata`. |

### `agents[]` Item Schema

| Field | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `name` | `string` | Yes | — | Unique lowercase identifier (used in `delegate_to_agent`, `get_agent`, and ADK transfers). |
| `role` | `string` | No | `"Agent <name>"` | Maps to ADK `Agent.description`, visible to the coordinator for routing. |
| `is_root` | `bool` | No | `false` | Marks the entry-point agent (`root_agent`). All other agents become its `sub_agents`. |
| `model` | `string` | No | `swarm.default_model` | Gemini model ID for this agent. |
| `fallback_models` | `list[string]` | No | `swarm.fallback_models` *(if auto_fallback)* | Optional per-agent list of fallback models tried sequentially when the primary model fails. |
| `thinking_budget` | `int` | No | `0` *(if `token_saver: true`)* | Optional Gemini thinking token budget (`0` disables thinking for faster routing/verification). |
| `instruction` | `string` | No | `""` | System prompt governing the agent's behavior. |
| `tools` | `list[string]` | No | `[]` | Tool names resolved from `SwarmRegistry.tool_catalog` (Python tools, `skills`, or MCP servers such as `mcp_fetch`). Unknown names are skipped. |
| `disallow_transfer_to_parent` | `bool` | No | `false` | ADK constraint preventing transfer back to parent agent. |
| `disallow_transfer_to_peers` | `bool` | No | `false` | ADK constraint preventing transfer to sibling agents. |

---

## Built-In Roster (28 Agents)

All 28 agents in the default `swarm_config.yaml` (the root `coordinator` plus 27 specialists) include the session artifact tools (`save_artifact`, `load_artifact`, `list_artifacts` — the `librarian` only loads/lists, and the `consolidator` is wiki-focused and does not use them) and are assigned a Gemini model matched to their task complexity:

| Agent | Category | Model | Role | Extra Tools Beyond Artifacts |
| --- | --- | --- | --- | --- |
| `coordinator` *(root)* | Orchestration | `gemini-3.5-flash` | Swarm Orchestrator and Dispatcher | `spawn_agent`, `list_swarm_agents`, `create_team`, `list_teams`, `set_agent_model`, `delegate_to_agent`, `update_plan_steps`, `record_verify_attempt`, `get_weather_forecast`, `get_current_datetime`, `wiki_read`, `wiki_search`, `wiki_list`, `wiki_backlinks` |
| `verifier` | Orchestration | `gemini-3.5-flash` | Independent Plan & Walkthrough Verifier | — |
| `generalist` | Orchestration | `gemini-3.5-flash` | Multi-disciplinary Problem Solver & Task Generalist | `skills`, `serper_search`, `get_current_datetime`, `get_weather_forecast` |
| `researcher` | Research | `gemini-3.5-flash` | General Technical Researcher | `skills`, `serper_search`, `mcp_fetch`, `get_current_datetime`, `get_weather_forecast`, `wiki_search`, `wiki_read`, `wiki_write` |
| `technical_writer` | Research & Docs | `gemini-3.5-flash` | Technical Writer & Documentation Specialist | `skills`, `wiki_search`, `wiki_read` |
| `python_developer` | Engineering & Ops | `gemini-3.5-flash` | Senior Python Software Engineer & Test Author | `skills` |
| `code_reviewer` | Engineering & Ops | `gemini-4-carbon` | Code Review & Quality Specialist | — |
| `security_auditor` | Engineering & Ops | `gemini-4-carbon` | Application Security Auditor | `serper_search` |
| `docker_engineer` | Engineering & Ops | `gemini-3.5-flash` | Docker & Containerization Engineer | — |
| `linux_admin` | Engineering & Ops | `gemini-3.5-flash` | Linux Systems Administrator | — |
| `web_developer` | Engineering & Ops | `gemini-3.5-flash` | Web Developer & Frontend/Full-Stack Engineer | — |
| `story_writer` | Children's Content | `gemini-3.5-flash` | Children's Story Author | — |
| `childrens_editor` | Children's Content | `gemini-3.5-flash-lite` | Children's Content Editor | — |
| `cmo_growth_hacker` | Solopreneur Business | `gemini-3.5-flash` | Chief Marketing Officer & Growth Hacker for Solopreneurs | `serper_search`, `get_current_datetime` |
| `cfo_operations` | Solopreneur Business | `gemini-4-carbon` | Chief Financial Officer & Operations Advisor for Solopreneurs | `serper_search`, `get_current_datetime` |
| `customer_success` | Solopreneur Business | `gemini-3.5-flash-lite` | Customer Success & Support Manager for Solopreneurs | — |
| `legal_advisor` | Solopreneur Business | `gemini-4-carbon` | Legal & Compliance Advisor for Solopreneurs | `serper_search`, `get_current_datetime` |
| `book_cover_designer` | Creative & Media | `gemini-3.5-flash` | Book Cover Designer and Creative Art Director | `generate_image` |
| `video_scriptwriter` | Creative & Media | `gemini-3.5-flash` | Video Scriptwriter | — |
| `video_editor` | Creative & Media | `gemini-3.5-flash-lite` | Video Editor and Storyboard Artist | — |
| `slide_designer` | Creative & Media | `gemini-4-neon` | Slidev Presentation Design Specialist | `skills`, `export_slidev_deck`, `start_slidev_server`, `stop_slidev_server` |
| `media_producer` | Multi-Media Generation | `gemini-4-neon` | Multi-Media Creative Producer & Director | `generate_image`, `generate_video`, `generate_voice`, `generate_music` |
| `image_generator` | Multi-Media Generation | `gemini-3.5-flash` | Visual & Image Generation Specialist | `generate_image` |
| `video_generator` | Multi-Media Generation | `gemini-3.5-flash` | AI Video Generation Specialist | `generate_video`, `generate_image` |
| `voice_artist` | Multi-Media Generation | `gemini-3.5-flash` | Voiceover & Speech Synthesis Specialist | `generate_voice` |
| `music_composer` | Multi-Media Generation | `gemini-3.5-flash` | AI Music & Soundscape Composer | `generate_music` |
| `librarian` | Knowledge Curation | `gemini-3.5-flash` | Second-Brain Wiki Curator & Knowledge Synthesizer | `mcp_fetch`, `wiki_read`, `wiki_write`, `wiki_delete`, `wiki_list`, `wiki_search`, `wiki_backlinks`, `wiki_lint` |
| `consolidator` | Knowledge Curation | `gemini-3.5-flash` | Second-Brain Wiki Consolidator & Knowledge Synthesizer | `wiki_read`, `wiki_write`, `wiki_delete`, `wiki_list`, `wiki_search`, `wiki_backlinks` |

> **Note:** The `librarian` manages existing wiki files with `load_artifact` / `list_artifacts` rather than creating new ones with `save_artifact`.
>
> **Plan / verify workflow:** The `coordinator` drives multi-step tasks by saving `plan.md`, tracking progress with `update_plan_steps`, delegating subtasks that each save `walkthroughs/<agent_name>.md`, and then calling `record_verify_attempt` after the independent `verifier` returns a `PASS`/`FAIL` — retrying targeted fixes (max 3 attempts) before writing the final `walkthrough.md`.

---

## Configured Agent Teams

`swarm_config.yaml` supports a top-level `teams:` list for grouping specialists into `supervisor`, `sequential`, `parallel`, or `loop` teams:

| Team | Pattern | Members | Description |
| --- | --- | --- | --- |
| `engineering_review_team` | `supervisor` | `code_reviewer`, `security_auditor`, `docker_engineer`, `linux_admin` | Full-stack engineering review covering code quality, security, Docker, and Linux ops. |
| `research_and_strategy_team` | `supervisor` | `researcher`, `cmo_growth_hacker`, `cfo_operations`, `legal_advisor`, `technical_writer` | Market research, growth strategy, financial operations, legal review, and technical writing. |
| `media_production_team` | `supervisor` | `media_producer`, `video_scriptwriter`, `image_generator`, `video_generator`, `voice_artist`, `music_composer` | End-to-end multimedia production including scripts, images, video, voiceovers, and music. |
| `content_publishing_team` | `supervisor` | `story_writer`, `childrens_editor`, `book_cover_designer`, `slide_designer` | Writing, editing, cover art, and Slidev presentation creation. |
| `knowledge_curation_team` | `sequential` | `researcher`, `librarian`, `consolidator` | Sequential research, ingestion, and consolidation pipeline for the second-brain wiki. |

### `teams[]` Item Schema

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | Yes | Unique team identifier used in `delegate_to_agent(team_name, ...)`. |
| `pattern` | `string` | Yes | Orchestration pattern: `supervisor`, `sequential`, `parallel`, or `loop`. |
| `description` | `string` | No | Human-readable purpose shown by `list_teams`. |
| `members` | `list[string]` | Yes | Agent names (or runtime-spawned agent names) participating in the team. |

---

## Configured Commands

`swarm_config.yaml` supports a top-level `commands:` list for defining reusable slash-style task shortcuts that route prompts to a specific agent or team:

| Command | Agent / Team | Description |
| --- | --- | --- |
| `review` | `code_reviewer` | Run a code and security review on a target file, diff, or topic. |
| `research` | `researcher` | Research a topic and save structured findings to the wiki. |
| `sec` | `security_auditor` | Audit a file, endpoint, or feature for security vulnerabilities. |
| `code-review` | `engineering_review_team` | Run the `engineering_review_team` on a change or module. |
| `wiki` | `knowledge_curation_team` | Research a topic and ingest structured notes into the wiki. |
| `slides` | `slide_designer` | Create a Slidev presentation on a given topic. |
| `docs` | `technical_publishing_team` | Draft and proofread technical documentation. |

### `commands[]` Item Schema

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | Yes | Unique command name. |
| `description` | `string` | No | Human-readable summary of what the command does. |
| `agent` | `string` | Yes | Target agent or team name that executes the command. |
| `prompt` | `string` | Yes | Prompt template supporting `{args}` placeholder substitution. |

---

## MCP Server Configuration (`swarm/config/mcp.json`)

Default location: [swarm/config/mcp.json](../../swarm/config/mcp.json)  
Override via environment variable: `SWARM_MCP_CONFIG_PATH`

The configuration uses the standard `mcpServers` format:

```json
{
  "$schema": "https://json.schemastore.org/mcp-config.json",
  "mcpServers": {
    "<server_name>": {
      "command": "uvx",
      "args": ["mcp-server-fetch"],
      "timeout": 120.0
    },
    "<remote_server>": {
      "url": "https://example.com/mcp",
      "transport": "sse",
      "headers": {
        "Authorization": "Bearer token"
      }
    }
  }
}
```

### Server Configuration Schema

| Field | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `command` | `string` | Stdio only | — | Executable command or binary to run (e.g. `uvx`, `npx`, `python`). |
| `args` | `list[string]` | No | `[]` | Command-line arguments passed to `command`. |
| `env` | `dict[string, string]` | No | `null` | Environment variables for the subprocess. |
| `url` / `endpoint` | `string` | Remote only | — | HTTP endpoint for remote MCP server. |
| `transport` | `string` | No | `"sse"` | Transport protocol: `"sse"` (Server-Sent Events) or `"streamable_http"`. |
| `headers` | `dict[string, string]` | No | `null` | Custom HTTP headers (e.g. Authorization tokens). |
| `timeout` | `float` | No | `60.0` (`stdio`) / `30.0` (remote) | Connection and handshake timeout in seconds. |
| `disabled` | `bool` | No | `false` | When `true`, skips loading this server without removing its config. |
| `tool_filter` / `tools` | `list[string]` | No | `null` | Optional whitelist of tool names to import from the server. |
| `tool_name_prefix` | `string` | No | `null` | Optional prefix added to all tool names imported from this server. |
| `use_mcp_resources` | `bool` | No | `false` | When `true`, enables MCP resource inspection tools. |

### Tool Catalog Registration Rules
When loaded, each server is registered into `SwarmRegistry.tool_catalog` as:
1. `mcp_<server_name>` (primary explicit identifier, e.g. `mcp_fetch`)
2. `<server_name>` (convenience alias, e.g. `fetch`, unless conflicting with an existing tool)
