# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `token_saver` configuration flag in `swarm/registry.py`, `swarm/agent.py`, and `swarm/config/swarm_config.yaml` (defaults `thinking_budget` to `0` for agents without an explicit budget and tightens `EventsCompactionConfig` `compaction_interval` from `5` to `3`)
- `PATCH /apps/{app_name}/users/{user_id}/sessions/{session_id}/state` endpoint in `main.py` to merge state keys into an existing ADK session via `EventActions.state_delta`
- Per-agent `thinking_budget` configuration in `swarm/registry.py` and `swarm/config/swarm_config.yaml` (set to `0` on `coordinator` and `verifier` for faster routing and verification)
- `delegate_parallel` orchestration tool in `swarm/tools/orchestration.py` to fan out independent subtasks concurrently via `asyncio.gather`
- Context size guardrails (`before_model_guard` and `on_model_error_guard`) in `swarm/context_guard.py`, wired into all `SwarmRegistry` agents to proactively trim oversized `LlmRequest` payloads and gracefully handle `400 INVALID_ARGUMENT` token-limit errors

### Changed
- Updated `swarm/config/swarm_config.yaml` with `token_saver: true`, `fallback_models` (`gemini-3.5-flash`, `gemini-3.5-flash-lite`), and `gemini-3.5-flash` on specialist agents
- Removed unnecessary workspace tool permissions (`workspace_list`, `workspace_read`, `workspace_search`, `workspace_write`, `workspace_delete`) from agent configurations in `swarm/config/swarm_config.yaml`

### Fixed
- Concurrency-safe model fallback in `delegate_to_agent` (`swarm/tools/orchestration.py`) using `agent.model_copy(update={"model": registry.default_model})` instead of mutating `agent.model` in place
- Initialized `SkillToolset` with `UnsafeLocalCodeExecutor` in `swarm/registry.py` so skill script execution is enabled without missing `code_executor` warnings

## [v0.2.5] - 2026-12-30

### Added
- Document export support for `.docx`, `.pdf`, and `.xlsx` formats with structured JSON payloads
- Enhanced `document-export` and `market-research` skill workflows with detailed instructions and schema compliance

## [v0.2.4] - 2026-12-30

### Added
- Generative UI tools (`render_kpi_cards`, `render_chart`) in `swarm/tools/ui.py` for rendering KPI summary cards and interactive charts (`bar`, `line`, `area`, `pie`) in the chat UI
- `document-export` skill (`swarm/skills/document-export/SKILL.md`) for generating and exporting downloadable PDF, DOCX, XLSX, CSV, and HTML files

### Changed
- Updated `coordinator` instructions in `swarm/config/swarm_config.yaml` with fenced `kpi` and `chart` JSON visualization rules
- Trimmed unused `workspace_*` tools from `coordinator` and `get_weather_forecast` from `generalist` and `researcher` in `swarm/config/swarm_config.yaml`

## [v0.2.3] - 2026-12-29

### Added
- `ENABLE_DASHBOARD` environment variable (default `true`) in `main.py`, `.env.example`, `docker-compose.yaml`, and `docs/reference/server-and-env.md` to enable/disable `/dashboard` and its telemetry API routes

## [v0.2.2] - 2026-12-28

### Security
- Added optional `SWARM_API_KEY` authentication middleware (`Authorization: Bearer` / `X-API-Key`) for `/api/*`, `/run`, and `/run_sse` in `main.py`
- Removed wildcard `"*"` from `DEFAULT_ALLOWED_ORIGINS` in `main.py`
- Changed `spawn_agent` in `swarm/tools/orchestration.py` to default `persist=False`
- Added security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`) in `Caddyfile`
- Bound `adk-swarm` and `jaeger` ports to `127.0.0.1` and required `POSTGRES_PASSWORD` in `docker-compose.yaml`

## [v0.2.1] - 2026-12-27

### Changed
- Updated `swarm/config/swarm_config.yaml` with `token_saver: true`, `fallback_models` (`gemini-3.5-flash`, `gemini-3.5-flash-lite`), and `gemini-3.5-flash` on specialist agents

### Fixed
- Clarified saving behavior for session artifacts in `swarm_config.yaml`

## [v0.2.0] - 2026-12-26

### Added
- Workspace filesystem tools for ADK Agent Swarm

### Changed
- Updated agent roles and models in `swarm_config.yaml`
- Reformatted coordinator instruction in `swarm_config.yaml` as a YAML literal block scalar
- Normalized trailing newline in `wiki/index.md`

### Changed
- Updated `swarm/config/swarm_config.yaml` with `token_saver: true`, `fallback_models` (`gemini-3.5-flash`, `gemini-3.5-flash-lite`), and `gemini-3.5-flash` on specialist agents

### Fixed
- Adjusted width and text alignment for summary elements in the dashboard

## [v0.1.2] - 2026-12-26

### Changed
- Updated agent count and wiki operations in architecture and article documentation

### Changed
- Updated `swarm/config/swarm_config.yaml` with `token_saver: true`, `fallback_models` (`gemini-3.5-flash`, `gemini-3.5-flash-lite`), and `gemini-3.5-flash` on specialist agents

### Fixed
- Improved base64 decoding by normalizing the input string

## [v0.1.1] - 2026-12-25

### Added
- Voice dictation (Web Speech API) for the dashboard chat input
- Version bumped to `0.1.1` (release prep)
- `wiki_delete` tool for removing wiki pages (refuses metadata pages and paths outside wiki root), with tests
- Parent-agent assignment for sub-agents in `SwarmRegistry`; orchestration runner handles nested agents
- Docker deployment instructions for persisting the second-brain wiki
- Getting started tutorial now covers plan-tracked work with independent verification

### Changed
- Agent instructions in `swarm_config.yaml` tightened for clarity
- Dependency upgrades: authlib 1.10.0, fastapi 0.168.4, mcp/mcp-types 2.4.1, pygments 2.21.1
- Librarian agent instructions cover page deletion workflow (`wiki_backlinks` → unlink → `wiki_delete` → log)
- `wiki_write` now logs changes via shared `_append_log` helper
- `swarm_config.yaml` model fallback reworked; starlette bumped in `uv.lock`
- Dashboard `index.html` layout and styling enhanced
- Default agent skills expanded to include `technical_writer` and `python_developer`
- Default model references updated from `gemini-3.8-flash` to `gemini-3.5-flash` across documentation
- Clarified error recovery mechanisms for model delegation and fallback
- Revised built-in agent and team configurations in the roster
- Updated tools API and environment variable documentation
- Updated docs navigation and file layout to match current docs structure
- Tightened second-brain wiki schema, index, and log rules
- Normalized wiki page frontmatter refs, link conventions, and source citation format
- Wiki source references prefixed with `wiki/` for consistency
- **`researcher`**: added `wiki_search` first + `wiki_write` to ingest directly to `sources/`
- **`technical_writer`**: added `wiki_search` before writing docs
- `researcher` now checks `wiki_search` first and writes findings directly to `sources/` via `wiki_write`
- `technical_writer` now checks `wiki_search` for existing coverage before writing docs

### Changed
- Updated `swarm/config/swarm_config.yaml` with `token_saver: true`, `fallback_models` (`gemini-3.5-flash`, `gemini-3.5-flash-lite`), and `gemini-3.5-flash` on specialist agents

### Fixed
- `wiki/log.md` reset to clean header-only state
- `wiki/` directory re-enabled in `.gitignore` to keep wiki content out of the repo

## [v0.0.3] - 2026-12-19

### Added
- Guide for generating images with 9Router, with related documentation updates
- `mcp_fetch` tool added to agent configuration for enhanced data retrieval
- Comprehensive wiki audit report and an archive section in the wiki structure
- New orchestration tools for plan updates and verification attempts

### Changed
- Refined librarian instructions for the second-brain wiki (ingestion and directory structure clarity)
- Updated references to 9Router media tools across documentation

### Removed
- Deprecated weather report pages (decommissioned and archived)

## [v0.0.2] - 2026-12-19

Baseline before artifact-driven workflow. Large release covering MCP integration,
multi-tier model resilience, multimedia generation, team orchestration, and the
second-brain wiki.

### Added
- **MCP support**: Model Context Protocol toolset integration with configuration loading, session handling (with cold-start timeout tuning), an MCP tools guide, and an `mcp_fetch` tool
- **Model resilience**: Multi-tiered model resilience with dynamic/runtime model switching and fallbacks
- **Multimedia generation**: Tools and agents for image, video, voice, and music generation (via 9Router media endpoints), growing the specialist roster from 17 to 22 agents
- **Team orchestration**: Agent team management and orchestration tools, including `create_team` and `list_teams` in the Tools API
- **Second-brain wiki**: LLM wiki with CRUD tools, backlinks and linting, a wiki graph endpoint with dashboard tests, a Google search tool, and gitignored `wiki/` directory
- **LanceDB**: Complete runnable LanceDB Markdown RAG implementation with Google ADK, plus integration guide
- **Slidev**: Server management tools for live previews and stopping servers, with updated export functionality
- **Docs**: Getting started tutorial with multi-specialist business strategy and media production pipeline examples, FileService & Artifact Storage architecture, configuration and presentation updates

### Changed
- Coordinator model updated to `gemini-4-neon` in `swarm_config.yaml`
- Event rendering logic improved to handle additional event data

### Changed
- Updated `swarm/config/swarm_config.yaml` with `token_saver: true`, `fallback_models` (`gemini-3.5-flash`, `gemini-3.5-flash-lite`), and `gemini-3.5-flash` on specialist agents

### Fixed
- Unused variables removed from `renderOverview` in `index.html`
- Missing explanations for delegated tasks and agent spawning in the getting started tutorial
- Test suite count updated in presentation documentation

## [v0.0.1] - 2026-11-25

### Added
- Initial presentation markdown for ADK Agent Swarm documentation

[Unreleased]: https://github.com/anoochit/adk-swarm/compare/v0.2.5...HEAD
[v0.2.5]: https://github.com/anoochit/adk-swarm/compare/v0.2.4...v0.2.5
[v0.2.4]: https://github.com/anoochit/adk-swarm/compare/v0.2.3...v0.2.4
[v0.2.3]: https://github.com/anoochit/adk-swarm/compare/v0.2.2...v0.2.3
[v0.2.2]: https://github.com/anoochit/adk-swarm/compare/v0.2.1...v0.2.2
[v0.2.1]: https://github.com/anoochit/adk-swarm/compare/v0.2.0...v0.2.1
[v0.2.0]: https://github.com/anoochit/adk-swarm/compare/v0.1.2...v0.2.0
[v0.1.2]: https://github.com/anoochit/adk-swarm/compare/v0.1.1...v0.1.2
[v0.1.1]: https://github.com/anoochit/adk-swarm/compare/v0.0.3...v0.1.1
[v0.0.3]: https://github.com/anoochit/adk-swarm/compare/v0.0.2...v0.0.3
[v0.0.2]: https://github.com/anoochit/adk-swarm/compare/v0.0.1...v0.0.2
[v0.0.1]: https://github.com/anoochit/adk-swarm/releases/tag/v0.0.1
