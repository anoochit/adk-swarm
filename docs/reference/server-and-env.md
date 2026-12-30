# Reference: Server, CLI & Environment Variables

## Runtime Entry Points

| Command | Module | Description |
| --- | --- | --- |
| `uv run python main.py` | [main.py](../../main.py) | FastAPI server via `get_fast_api_app` with SQLite sessions/memory, local file artifacts, CORS, and optional DevUI. |
| `uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload` | [main.py](../../main.py) | FastAPI server with auto-reload for local development. |
| `uv run adk web . --port 8000` | [swarm/agent.py](../../swarm/agent.py) | ADK CLI visual DevUI playground. |
| `uv run adk run swarm` | [swarm/agent.py](../../swarm/agent.py) | Interactive terminal REPL. |
| `uv run adk api_server swarm` | [swarm/agent.py](../../swarm/agent.py) | ADK CLI HTTP API server. |
| `docker compose up -d --build` | [docker-compose.yaml](../../docker-compose.yaml) | Containerized universal deployment (optional profiles: `postgres`, `proxy`, `observability`, `full`). |

---

## App Configuration ([swarm/agent.py](../../swarm/agent.py))

`swarm/agent.py` exports `app` (`google.adk.apps.App`) and `root_agent` (`coordinator`), re-exported by [swarm/\_\_init\_\_.py](../../swarm/__init__.py):

- **App name**: `"swarm"`
- **Events compaction**: `EventsCompactionConfig(compaction_interval=5, overlap_size=1)` (`compaction_interval=3` when `token_saver: true` in `swarm_config.yaml`)
- **Default config path**: `swarm/config/swarm_config.yaml` (overridable via `SWARM_CONFIG_PATH`)
- **Default MCP config path**: `swarm/config/mcp.json` (overridable via `SWARM_MCP_CONFIG_PATH`)
- **Default skills directory**: `swarm/skills/`

---

## Environment Variables

| Variable | Default | Used By | Description |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | *(required)* | Google GenAI / ADK / `swarm/tools/media.py` | API key for Gemini models and multi-media tools. |
| `GOOGLE_API_KEY` | *(optional)* | `swarm/tools/media.py` | Alternative Google API key read directly by the media tools when `GEMINI_API_KEY` is unset. |
| `SERPER_API_KEY` | *(optional)* | `swarm/tools/search.py` | API key for `serper_search` (`google.serper.dev`). |
| `MEDIA_IMAGE_MODEL` | `imagen-4.0-generate-001` | `swarm/tools/media.py` | Default model override for `generate_image` (Imagen or `gemini-*` image models). |
| `MEDIA_VIDEO_MODEL` | `veo-3.0-generate-001` | `swarm/tools/media.py` | Default Veo model override for `generate_video`. |
| `MEDIA_VOICE_MODEL` | `gemini-2.5-flash-preview-tts` | `swarm/tools/media.py` | Default Gemini TTS model override for `generate_voice`. |
| `MEDIA_MUSIC_MODEL` | `models/lyria-realtime-exp` | `swarm/tools/media.py` | Default Lyria RealTime model override for `generate_music`. |
| `SWARM_CONFIG_PATH` | `swarm/config/swarm_config.yaml` | `swarm/agent.py` | Path to the YAML swarm configuration file. |
| `SWARM_MCP_CONFIG_PATH` | `swarm/config/mcp.json` | `swarm/agent.py` / `swarm/registry.py` | Path to the MCP servers JSON configuration file. |
| `ADK_ALLOW_CONFIG_STDIO_MCP_SERVERS` | *(not read by this repo)* | `google.adk` | ADK guard for declaring local `stdio` subprocess MCP servers from config files. The swarm enables it programmatically (`SwarmRegistry.load_mcp_toolsets()` calls `_set_allow_config_stdio_servers(True)`), so set this only for other ADK entry points that load `mcp.json` themselves. |
| `SLIDEV_RUNTIME_DIR` | `<root>/.adk/slidev_runtime` | `swarm/tools/slidev.py` | Cached Node.js runtime directory for Slidev PDF export and live preview server staging. |
| `SLIDEV_DEFAULT_PORT` | `3030` | `swarm/tools/slidev.py` | Starting TCP port searched by `start_slidev_server` when `port` is omitted. |
| `SLIDEV_SERVER_HOST` | `127.0.0.1` | `swarm/tools/slidev.py` | Bind interface for `start_slidev_server` (passes `--remote` to Slidev for non-loopback hosts such as `0.0.0.0`). |
| `SLIDEV_PUBLIC_BASE_URL` | *(optional)* | `swarm/tools/slidev.py` | Public base URL override returned by `start_slidev_server` (e.g. behind a reverse proxy or container). |
| `SESSION_SERVICE_URI` | `sqlite:///<root>/.adk/sessions.db` | `main.py` | ADK session service backend URI. |
| `MEMORY_SERVICE_URI` | `sqlite:///<root>/.adk/memory.db` | `main.py` | ADK memory service backend URI. |
| `ARTIFACT_SERVICE_URI` | `file:///<root>/.adk/artifacts` | `main.py` | ADK artifact service backend URI. |
| `ALLOWED_ORIGINS` | `localhost` ports + `*` | `main.py` | Comma-separated CORS allowed origins. |
| `SWARM_API_KEY` | *(optional)* | `main.py` | When set, enforces `Authorization: Bearer <key>` or `X-API-Key: <key>` authentication on `/api/*`, `/run`, and `/run_sse` routes (non-`OPTIONS` requests). |
| `SERVE_WEB_INTERFACE` | `true` | `main.py` | Serve ADK DevUI when `"1"`, `"true"`, or `"yes"`. |
| `ENABLE_DASHBOARD` | `true` | `main.py` | Serve `/dashboard` and its `/api/swarm/*` & `/api/wiki/graph` routes when `"1"`, `"true"`, or `"yes"`. |
| `HOST` | `0.0.0.0` | `main.py` / Docker | Bind interface for Uvicorn. |
| `PORT` | `8000` | `main.py` / Docker | Bind port for Uvicorn. |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `adk` / `adk` / `adk_swarm` | `docker-compose.yaml` | Credentials for optional `--profile postgres` service. |
| `DOMAIN` | `localhost` | `Caddyfile` / Compose | Public domain for Caddy automatic HTTPS (`--profile proxy`). |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://jaeger:4318` | Compose | OTLP HTTP endpoint for OpenTelemetry traces (`--profile observability`). |

---

## Supported ADK Service URI Schemes (`google-adk >= 2.15`)

| Service | Supported Schemes | Notes |
| --- | --- | --- |
| **Session** (`SESSION_SERVICE_URI`) | `sqlite`, `postgresql`, `mysql`, `memory`, `agentengine` | PostgreSQL (`postgresql+asyncpg://...`) uses `DatabaseSessionService` and requires the `postgres` extra (`sqlalchemy[asyncio]` + `asyncpg`). |
| **Memory** (`MEMORY_SERVICE_URI`) | `sqlite`, `memory`, `rag`, `agentengine` | SQLite (`sqlite:///...`) is the default portable persistent backend. |
| **Artifact** (`ARTIFACT_SERVICE_URI`) | `file`, `gs`, `memory` | Local filesystem (`file:///...`) is the default; GCS (`gs://bucket`) works in cloud deployments. |

---

## Key FastAPI Endpoints (`main.py`)

Exposed automatically by `google.adk.cli.fast_api.get_fast_api_app`:

| Method & Path | Purpose |
| --- | --- |
| `GET /list-apps` | Healthcheck & app discovery (returns `["swarm"]`). |
| `POST /apps/swarm/users/{user_id}/sessions` | Create a new user session. |
| `GET /apps/swarm/users/{user_id}/sessions/{session_id}` | Retrieve session state and events. |
| `DELETE /apps/swarm/users/{user_id}/sessions/{session_id}` | Delete a session. |
| `POST /run` / `POST /run_sse` | Execute an agent turn (standard JSON or Server-Sent Events stream). |
| `GET /` | ADK DevUI web interface (when `SERVE_WEB_INTERFACE=true`). |

Custom routes added by `main.py` (ops dashboard & telemetry, enabled when `ENABLE_DASHBOARD=true`):

| Method & Path | Purpose |
| --- | --- |
| `GET /dashboard` | Ops dashboard HTML (`dashboard/index.html`). |
| `GET /api/swarm/summary` | KPI summary: `swarm_name`, `version`, `default_model`, `fallback_models`, `auto_fallback`, `root_agent`, `agent_count`, `team_count`, `root_count`, `tool_count`, `mcp_server_count`, `config_path`. |
| `GET /api/swarm/roster` | Full roster: `root_agent`, `agents` (including instructions), `teams`, `tool_catalog`. |
| `GET /api/swarm/skills` | Packaged skills: `skills: [{name, description, heading, path}]`. |
| `GET /api/swarm/mcp` | MCP server config with auth-like header values replaced by `***REDACTED***`. |
| `GET /api/wiki/graph` | Wiki link graph from `wiki_graph()`: `nodes`, `edges`, and `broken` wikilinks (node `type` ∈ `entity`, `concept`, `source`, `synthesis`, `meta`). |

---

## Second-Brain Wiki Environment Variable

| Variable | Default | Description |
| --- | --- | --- |
| `SWARM_WIKI_DIR` | `<repo root>/wiki` | Overrides the root directory used by `wiki_read`, `wiki_write`, `wiki_delete`, `wiki_list`, `wiki_search`, `wiki_backlinks`, `wiki_lint`, and (via the dashboard endpoint) `wiki_graph`. |
