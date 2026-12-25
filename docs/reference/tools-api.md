# Reference: Tools & `SwarmRegistry` API

## Tool Catalog

Most tools return a `dict[str, Any]` containing `"status"` (`"success"`, `"warning"`, or `"error"`). Exceptions: the wiki tools return plain strings / lists / dicts (see the *Second-Brain LLM Wiki Tools* table below) and `create_google_search_tool` returns an `AgentTool` object.

### Orchestration Tools ([swarm/tools/orchestration.py](../../swarm/tools/orchestration.py))

Created via `create_orchestration_tools(registry: SwarmRegistry)`.

#### `spawn_agent`

```python
def spawn_agent(
    name: str,
    role: str,
    instruction: str,
    tool_names: list[str] | None = None,
    persist: bool = True,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Creates and registers a new specialist agent via `registry.spawn_runtime_agent(...)`.
- Automatically equips `DEFAULT_ARTIFACT_TOOLS` and appends `DEFAULT_ARTIFACT_INSTRUCTION` (if `save_file_as_artifact` is not already in `instruction`).
- Appends `{"name", "role", "persisted"}` to `tool_context.session.state["swarm:workers"]` when `tool_context.session` is present.
- **Returns (success)**: `{"status": "success", "message": ..., "agent": {"name", "role", "tools"}}`
- **Returns (error)**: `{"status": "error", "message": ...}` (e.g., duplicate agent name).

#### `list_swarm_agents`

```python
def list_swarm_agents(tool_context: ToolContext | None = None) -> dict[str, Any]
```

- **Returns**: `{"status": "success", "agents": [{"name", "role", "model", "fallback_models", "tools", "is_root"}, ...]}`

#### `set_agent_model`

```python
def set_agent_model(
    agent_name: str,
    model: str,
    persist: bool = False,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Dynamically switches the LLM model assigned to `agent_name` at runtime without restarting the server.
- Supports optional fallback chains and automatically updates `swarm/config/swarm_config.yaml` when `persist=True`.
- **Returns (success)**: `{"status": "success", "message": ..., "details": {"agent", "model", "fallback_models", "persisted"}}`
- **Returns (error)**: `{"status": "error", "message": ...}` (e.g. agent not found).

#### `delegate_to_agent`

```python
async def delegate_to_agent(
    agent_name: str,
    task_prompt: str,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

Dispatches a subtask to an existing agent **or team** (`registry.agents` or `registry.teams`) via `InMemoryRunner`, inheriting `app_name`, `user_id`, `session_id`, and `artifact_service` from the parent invocation.

- Executes `task_prompt` on a registered agent using `InMemoryRunner`.
- Inherits `app_name`, `user_id`, `session_id`, and `artifact_service` from `tool_context._invocation_context` when available, and merges `event.actions.artifact_delta` into `tool_context.actions.artifact_delta`.
- **Runtime Error Recovery**: If execution on the primary model fails (and the model is not already `default_model`), it automatically switches `agent.model = registry.default_model` and retries the task once.
- **Returns (success)**: `{"status": "success", "agent": agent_name, "output": ...}` (includes `"model_fallback_recovered": true` and `"fallback_note"` if recovered via fallback).
- **Returns (error)**: `{"status": "error", "message": ...}` (if agent not found or all model attempts fail).

#### `create_team`

```python
def create_team(
    name: str,
    members: list[str],
    pattern: str = "supervisor",
    description: str = "",
    instruction: str = "",
    max_iterations: int = 3,
    persist: bool = True,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

Creates a new agent team (`supervisor`, `sequential`, `parallel`, or `loop`) at runtime and optionally persists it to `swarm_config.yaml`.
- **Returns (success)**: `{"status": "success", "message": ..., "team": {"name", "pattern", "members", "description"}}`
- **Returns (error)**: `{"status": "error", "message": ...}` (e.g. duplicate team name or unknown member).

#### `list_teams`

```python
def list_teams(tool_context: ToolContext | None = None) -> dict[str, Any]
```

Returns all configured and runtime-created agent teams with their patterns and members.

#### `update_plan_steps`

```python
def update_plan_steps(
    steps: list[dict[str, Any]],
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

Tracks progress of the coordinator's `plan.md` workflow. Each step is `{"title": str, "status": str, "owner": str?}` with `status` one of `"pending"`, `"in_progress"`, `"done"`, `"failed"`, `"skipped"`.
- Persists the validated step list to `tool_context.state["swarm:plan_steps"]` (consumed by the ops dashboard).
- **Returns (success)**: `{"status": "success", "steps": [{"title", "status", "owner"}, ...]}`
- **Returns (error)**: `{"status": "error", "message": ...}` (missing `title` or invalid `status`).

#### `record_verify_attempt`

```python
def record_verify_attempt(
    passed: bool,
    summary: str = "",
    max_attempts: int = 3,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

Records the outcome of an independent `verifier` review in the plan/verify workflow.
- Increments `swarm:verify_attempts` on failure and resets it to `0` when `passed=True`; stores `swarm:last_verify_summary`. Both keys are surfaced by the ops dashboard.
- `can_retry = (not passed) and (attempts < max_attempts)` tells the coordinator whether another fix/verify cycle is allowed.
- **Returns**: `{"status": "success", "passed": bool, "attempts": int, "max_attempts": int, "can_retry": bool, "summary": str}`

---

### Artifact Tools ([swarm/tools/artifacts.py](../../swarm/tools/artifacts.py))

#### `save_file_as_artifact`

```python
async def save_file_as_artifact(
    filename: str,
    content: str,
    mime_type: str = "text/plain",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Encodes `content` as UTF-8 bytes inside `genai_types.Part(inline_data=Blob(...))` and saves via `await tool_context.save_artifact(...)`.
- **Returns (success)**: `{"status": "success", "message": ..., "filename": filename, "version": version}`

#### `load_file_artifact`

```python
async def load_file_artifact(
    filename: str,
    version: int | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Loads latest version (or specific integer `version`) via `await tool_context.load_artifact(...)`.
- **Returns (success)**: `{"status": "success", "filename": filename, "content": content}`

#### `list_session_artifacts`

```python
async def list_session_artifacts(
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- **Returns (success)**: `{"status": "success", "artifacts": [filename, ...]}`

---

### Search & Environment Tools

#### `google_search` ([swarm/tools/search.py](../../swarm/tools/search.py))

```python
def create_google_search_tool(model: str = "gemini-3.8-flash") -> AgentTool
```

- Registered in `swarm/agent.py` as `google_search` — an `AgentTool` wrapping a dedicated search sub-agent that uses ADK's built-in `google_search` tool.
- The Gemini API does not allow mixing the built-in `google_search` tool with custom function-calling tools on the same agent, so multi-tool agents that must search without `SERPER_API_KEY` call it through this wrapper instead. In the default configuration it is registered in the catalog but unassigned — all search-capable agents use `serper_search`.
- Returns a concise, well-sourced natural-language summary (no API key required beyond `GEMINI_API_KEY`).

#### `serper_search` ([swarm/tools/search.py](../../swarm/tools/search.py))

```python
def serper_search(query: str, num_results: int = 5) -> dict[str, Any]
```

- Sends `POST https://google.serper.dev/search` using `SERPER_API_KEY` (`num_results` clamped to `1..20`, timeout `10s`).
- **Returns (success)**: `{"status": "success", "query": ..., "organic": [...], "knowledge_graph": {...}?, "people_also_ask": [...]?}`

#### `get_weather_forecast` ([swarm/tools/environment.py](../../swarm/tools/environment.py))

```python
def get_weather_forecast(location: str = "London") -> dict[str, Any]
```

- Fetches `https://wttr.in/{location}?format=j1` (timeout `8s`).
- **Returns (success)**: `{"status": "success", "location", "temperature_C", "temperature_F", "condition", "humidity", "wind_speed_kmh", "wind_dir", "forecast_3_days": [...]}`

#### `get_current_datetime` ([swarm/tools/environment.py](../../swarm/tools/environment.py))

```python
def get_current_datetime(timezone: str = "UTC") -> dict[str, Any]
```

- Uses Python `zoneinfo.ZoneInfo` + `tzdata`. Invalid timezones return `"status": "warning"` and fall back to `"UTC"`.
- **Returns**: `{"status": "success"|"warning", "timezone", "datetime_iso", "date", "time", "weekday", "unix_timestamp"}`

#### `skills` (`SkillToolset`)

- Auto-loaded by `SwarmRegistry.load_skills_toolset(DEFAULT_SKILLS_DIR)` from `swarm/skills/<name>/SKILL.md` (including optional `references/`, `assets/`, and `scripts/` subdirectories) and registered under `"skills"`. Exposes ADK's `list_skills`, `load_skill`, and `load_skill_resource` tools.

---

### Presentation Tools ([swarm/tools/slidev.py](../../swarm/tools/slidev.py))

#### `export_slidev_deck`

```python
async def export_slidev_deck(
    slides_artifact: str = "slides.md",
    output_filename: str | None = None,
    with_clicks: bool = False,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Loads `slides_artifact` (plus optional companion `style.css` and `global-bottom.vue` session artifacts, falling back to `swarm/skills/slidev-presentation/assets/`) into an isolated temporary build directory.
- Auto-bootstraps and caches `@slidev/cli`, `@slidev/theme-seriph`, and `playwright-chromium` once under `.adk/slidev_runtime/` (overridable via `SLIDEV_RUNTIME_DIR`).
- Runs `slidev export` (with `--with-clicks` if `with_clicks=True`) and saves the rendered PDF back as a versioned session artifact (`application/pdf`).
- **Returns (success)**: `{"status": "success", "message": ..., "filename": ..., "version": ..., "format": "pdf", "mime_type": "application/pdf", "size_bytes": ...}`
- **Returns (error)**: `{"status": "error", "message": ...}` (invalid filename, missing artifact, missing Node.js, or CLI failure).

#### `start_slidev_server`

```python
async def start_slidev_server(
    slides_artifact: str = "slides.md",
    port: int | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Stages `slides_artifact` (plus companion `style.css` and `global-bottom.vue` artifacts, falling back to `swarm/skills/slidev-presentation/assets/`) under `.adk/slidev_runtime/_servers/<session>/` and launches a live Slidev dev server on an available port starting at `3030` (`SLIDEV_DEFAULT_PORT`).
- Reuses an existing live server for the current session by overwriting the staged files in place for hot-reload when `port` is omitted or matches the running port.
- Supports optional `SLIDEV_SERVER_HOST` (default `127.0.0.1`) and `SLIDEV_PUBLIC_BASE_URL` environment variables.
- **Returns (success)**: `{"status": "success", "message": ..., "url": ..., "presenter_url": ..., "overview_url": ..., "port": ..., "slides_artifact": ..., "pid": ..., "reused": bool}`
- **Returns (error)**: `{"status": "error", "message": ...}` (invalid filename/port, missing artifact, port in use, missing Node.js, or startup timeout/failure).

#### `stop_slidev_server`

```python
async def stop_slidev_server(
    port: int | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Stops the running Slidev dev server for the current session (or matching `port` if specified).
- **Returns (success)**: `{"status": "success", "message": ..., "url": ..., "port": ...}`
- **Returns (warning)**: `{"status": "warning", "message": ...}` when no matching Slidev server is running.

---

### Multi-Media Generation Tools ([swarm/tools/media.py](../../swarm/tools/media.py))

All media tools authenticate with `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) via `google-genai` and save binary outputs directly as versioned ADK session artifacts.

#### `generate_image`

```python
async def generate_image(
    prompt: str,
    output_filename: str = "generated_image.png",
    aspect_ratio: str = "1:1",
    negative_prompt: str | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Uses Imagen (`imagen-4.0-generate-001` default, overridable via `MEDIA_IMAGE_MODEL`) or Gemini native image generation when a `gemini-*` model is specified.
- Validates `aspect_ratio` (`"1:1"`, `"3:4"`, `"4:3"`, `"9:16"`, `"16:9"`) and filename safety.
- **Returns (success)**: `{"status": "success", "message", "filename", "version", "mime_type", "size_bytes", "aspect_ratio", "model"}`

#### `generate_video`

```python
async def generate_video(
    prompt: str,
    output_filename: str = "generated_video.mp4",
    aspect_ratio: str = "16:9",
    duration_seconds: int = 8,
    reference_image_artifact: str | None = None,
    negative_prompt: str | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Uses Google Veo (`veo-3.0-generate-001` default, overridable via `MEDIA_VIDEO_MODEL`) for text-to-video or image-to-video (when `reference_image_artifact` is provided).
- `duration_seconds` is clamped to `4..8`; `aspect_ratio` must be `16:9` or `9:16`.
- Polls the long-running operation every 10s until completion (600s timeout), downloads the MP4 bytes, and saves as a session artifact (`video/mp4`).
- **Returns (success)**: `{"status": "success", "message", "filename", "version", "mime_type", "size_bytes", "aspect_ratio", "duration_seconds", "model"}`

#### `generate_voice`

```python
async def generate_voice(
    text: str,
    output_filename: str = "generated_voice.wav",
    voice_name: str = "Kore",
    speaker_voices: dict[str, str] | None = None,
    style_instructions: str | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Uses Gemini TTS (`gemini-2.5-flash-preview-tts` default, overridable via `MEDIA_VOICE_MODEL`) for single-speaker or multi-speaker dialogue synthesis.
- Wraps raw 24 kHz mono PCM output in a standard RIFF WAV container (`audio/wav`) and saves as a session artifact.
- **Returns (success)**: `{"status": "success", "message", "filename", "version", "mime_type", "size_bytes", "voice", "model"}`

#### `generate_music`

```python
async def generate_music(
    prompt: str,
    output_filename: str = "generated_music.wav",
    duration_seconds: int = 15,
    bpm: int | None = None,
    density: float | None = None,
    brightness: float | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]
```

- Uses Google Lyria RealTime (`models/lyria-realtime-exp` default, overridable via `MEDIA_MUSIC_MODEL`) over the `v1alpha` live music session.
- Captures `duration_seconds` (clamped `5..60`) of 48 kHz stereo PCM audio, wraps it as a standard WAV (`audio/wav`), and saves as a session artifact.
- **Returns (success)**: `{"status": "success", "message", "filename", "version", "mime_type", "size_bytes", "duration_seconds", "model"}`

---

### Model Context Protocol (MCP) Tools

Loaded dynamically from [swarm/config/mcp.json](../../swarm/config/mcp.json) via `google.adk.tools.McpToolset`:

- **Transports**:
  - `stdio`: Local subprocess via `StdioConnectionParams` and `StdioServerParameters`.
  - `sse`: Remote Server-Sent Events HTTP endpoints via `SseConnectionParams`.
  - `streamable_http`: Remote streaming HTTP endpoints via `StreamableHTTPConnectionParams`.
- **Tool Catalog Keys**: Each configured server `<server_name>` is registered in `tool_catalog` under `mcp_<server_name>` and `<server_name>`.
- **Agent Discovery**: In `registry.list_agents()`, MCP tools assigned to an agent appear under their catalog identifier (e.g. `"mcp_fetch"`).
- **Session Lifecycle**: When agent sessions end or during shutdown, `await registry.close_mcp_toolsets()` cleanly terminates all active MCP sessions.

---

## `SwarmRegistry` API ([swarm/registry.py](../../swarm/registry.py))

| Method / Constant | Signature | Description |
| --- | --- | --- |
| `DEFAULT_ARTIFACT_TOOLS` | `list[str]` | `["save_file_as_artifact", "load_file_artifact", "list_session_artifacts"]` |
| `DEFAULT_ARTIFACT_INSTRUCTION` | `str` | Instruction appended to spawned agents unless `save_file_as_artifact` is already mentioned. |
| `register_tool` | `(name: str, tool_fn_or_obj: Any) -> None` | Register a single callable or toolset in `tool_catalog`. |
| `register_tools` | `(tools_dict: dict[str, Any]) -> None` | Bulk-register tools into `tool_catalog`. |
| `load_skills_toolset` | `(skills_dir: str \| Path = "skills") -> SkillToolset \| None` | Discover `*/SKILL.md` skills and register them under `"skills"`. |
| `load_mcp_toolsets` | `(mcp_config_path: str \| Path = "config/mcp.json") -> dict[str, Any]` | Parse `mcpServers` JSON/YAML config, instantiate `McpToolset` objects, and register them into `tool_catalog`. |
| `close_mcp_toolsets` | `async () -> None` | Asynchronously close all active MCP toolset sessions. |
| `load_from_config` | `(config_path: str) -> Agent` | Parse YAML, construct `Agent` instances, wire `root_agent.sub_agents`, and return root agent. |
| `spawn_runtime_agent` | `(name, role, instruction, tool_names=None, model=None, fallback_models=None, persist=True) -> Agent` | Construct, register, link to `root_agent.sub_agents`, and optionally persist to YAML. |
| `create_runtime_team` | `(name, pattern="supervisor", members=None, description="", instruction="", model=None, max_iterations=3, persist=True) -> BaseAgent` | Create a team at runtime (YAML `teams:` counterpart of `create_team`), optionally persisting it. |
| `set_agent_model` | `(name: str, model: str, fallback_models=None, persist=False) -> dict[str, Any]` | Dynamically update an agent's model at runtime and optionally persist to YAML. |
| `get_agent` | `(name: str) -> Agent \| None` | Retrieve a registered agent by name. |
| `list_agents` | `() -> list[dict[str, Any]]` | Return roster metadata for all registered agents. |
| `list_teams` | `() -> list[dict[str, Any]]` | Return metadata (`name`, `pattern`, `members`, `description`) for all configured and runtime-created teams. |

---

## Second-Brain LLM Wiki Tools ([swarm/tools/wiki.py](../../swarm/tools/wiki.py))

| Tool Name | Signature | Description |
| --- | --- | --- |
| `wiki_read` | `(path: str) -> str` | Read a Markdown page from `wiki/` by relative path (e.g. `index.md`, `concepts/adk.md`). |
| `wiki_write` | `(path: str, content: str, summary: str = "Updated page") -> str` | Create or update a Markdown page in `wiki/` and append a timestamped entry to `wiki/log.md`. |
| `wiki_delete` | `(path: str, summary: str = "Removed page") -> str` | Delete a Markdown page from `wiki/` and append a timestamped entry to `wiki/log.md`. Refuses to delete wiki metadata pages (`index.md`, `log.md`, `SCHEMA.md`) or paths outside the wiki root; run `wiki_backlinks` first to find pages still linking here. |
| `wiki_list` | `(folder: str = "") -> list[str]` | List Markdown pages in `wiki/` or a specific subfolder. |
| `wiki_search` | `(query: str = "", tag: str = "", folder: str = "") -> list[dict[str, str]]` | Ranked search across `wiki/**/*.md` by keyword, frontmatter `tag`, and/or `folder`, returning matching paths, titles, tags, and snippets. |
| `wiki_backlinks` | `(path: str) -> list[str]` | Find all wiki pages that link to `path` via `[[wikilinks]]`. |
| `wiki_lint` | `() -> dict[str, list[str]]` | Audit `wiki/` for `missing_frontmatter`, `unindexed_pages` (missing from `index.md`), and `broken_wikilinks`. |
| `wiki_graph` | `() -> dict` | Build a node/link graph of all wiki pages from `[[wikilinks]]`. Returns `{"nodes": [{"id", "path", "title", "type", "tags", "updated_at"}], "edges": [{"source", "target"}], "broken": ["src -> [[link]]"]}`. **Not** an agent-assignable catalog tool — it is exposed only through `GET /api/wiki/graph` on the ops dashboard. |
