# Tutorial: Getting Started with ADK Agent Swarm

In this tutorial, you will set up **ADK Agent Swarm** locally, run your first multi-agent session, dynamically spawn a new specialist agent, and explore key real-world use cases (business planning, live Slidev presentations, multi-media asset generation, deep code reviews, live market research, MCP-powered web fetching, and plan-tracked work with independent verification) while inspecting persisted YAML configurations and versioned session artifacts.

## Prerequisites

- Python `>= 3.13`
- [uv](https://docs.astral.sh/uv/) installed
- A Google AI Studio API key (`GEMINI_API_KEY`)
- *(Optional)* A [Serper](https://serper.dev/) API key (`SERPER_API_KEY`) for live web search

---

## Step 1: Clone and Install Dependencies

```bash
git clone https://github.com/anoochit/adk-swarm.git
cd adk-swarm
uv sync
```

Verify your environment by running the test suite:

```bash
uv run pytest -v
```

You should see all tests in `tests/test_registry.py`, `tests/test_model_fallback.py`, `tests/test_tools.py`, `tests/test_search.py`, `tests/test_teams.py`, `tests/test_wiki.py`, `tests/test_wiki_tools.py`, `tests/test_media.py`, `tests/test_mcp.py`, `tests/test_dashboard.py`, and `tests/test_server.py` pass.

---

## Step 2: Configure Environment Variables

Copy the example environment file and add your keys:

```bash
cp .env.example .env
```

Open `.env` and set at least `GEMINI_API_KEY`:

```env
GEMINI_API_KEY=your-gemini-api-key-here
SERPER_API_KEY=your-serper-api-key-here
```

---

## Step 3: Launch the Swarm

Start the configured FastAPI server (which includes the ADK DevUI, SQLite session/memory storage, and filesystem artifacts):

```bash
uv run python main.py
```

Open [http://localhost:8000](http://localhost:8000) in your browser and select the **`swarm`** app.

*(Prefer the terminal? Run `uv run adk run swarm` instead.)*

---

## Step 4: Inspect the Built-In Workforce

In the chat box, ask the root `coordinator`:

> *"What specialists are currently available in the swarm?"*

The coordinator invokes `list_swarm_agents` and returns the roster of **28 pre-built agents** loaded from `swarm/config/swarm_config.yaml` (including `verifier`, `researcher`, `code_reviewer`, `security_auditor`, `python_developer`, `web_developer`, `story_writer`, `cmo_growth_hacker`, `slide_designer`, `media_producer`, `image_generator`, `video_generator`, `voice_artist`, `music_composer`, `librarian`, `consolidator`, and more).

---

## Step 5: Delegate a Task and Produce an Artifact

Ask the coordinator to delegate a task that creates a deliverable:

> *"Have the researcher write a concise comparison of SQLite vs PostgreSQL for small AI agent backends, and save it as `db_comparison.md`."*

What happens behind the scenes:

1. `coordinator` calls `delegate_to_agent(agent_name="researcher", task_prompt="...")`.
2. The delegated `researcher` runs inside the parent session's artifact scope and calls `save_file_as_artifact(filename="db_comparison.md", content="...", mime_type="text/markdown")`.
3. `delegate_to_agent` propagates the `artifact_delta` back to the parent session so `db_comparison.md` is immediately visible in the DevUI **Artifacts** panel and persisted under `.adk/artifacts/`.

---

## Step 6: Dynamically Spawn a New Specialist

Now ask for a specialty that is not in the default roster:

> *"We need a PostgreSQL database architect named `db_architect` to design a multi-tenant SaaS schema. Please spawn this specialist and have them save the schema as `saas_schema.sql`."*

What happens:

1. `coordinator` calls `spawn_agent(name="db_architect", role="...", instruction="...", persist=True)`.
2. `SwarmRegistry` automatically equips `db_architect` with the three session artifact tools (`save_file_as_artifact`, `load_file_artifact`, `list_session_artifacts`), appends `DEFAULT_ARTIFACT_INSTRUCTION`, links it to `coordinator.sub_agents`, and writes the new agent entry to `swarm/config/swarm_config.yaml`.
3. `coordinator` delegates the schema design task to `db_architect`, which saves `saas_schema.sql` as a versioned session artifact.

Open `swarm/config/swarm_config.yaml` and scroll to the bottom — you will see `db_architect` persisted there, ready for all future restarts.

---

## Step 7: Multi-Specialist Business Strategy (Solopreneur Ops)

You can coordinate cross-functional business planning by tasking specialists across growth marketing, financial modeling, and legal compliance in a single session:

> *"Coordinator, draft a 30-day go-to-market plan for our new B2B AI developer tool, calculate subscription pricing tiers with unit economics, and outline key compliance checks for European customer data."*

What happens behind the scenes:

1. `coordinator` delegates the marketing and acquisition strategy to `cmo_growth_hacker`, who develops positioning, acquisition loops, and content pillars, saving `gtm_launch_plan.md`.
2. `coordinator` delegates the monetization model to `cfo_operations`, who projects server COGS, gross margins, and tiered pricing structures, saving `pricing_model.md`.
3. `coordinator` delegates regulatory review to `legal_advisor`, which summarizes GDPR data processing obligations, cookie consent requirements, and privacy checklist items into `compliance_brief.md`.
4. All three deliverables are registered in the active session's artifact catalog, allowing you or subsequent agents to cross-reference them.

---

## Step 8: Author, Live-Preview, and Export a Slidev Presentation

The swarm includes dedicated presentation tooling that pairs the `slidev-presentation` skill with a real-time hot-reloading dev server and PDF exporter:

> *"Coordinator, have the slide designer create an 8-slide technical deck about 'Zero-Trust Architecture for Kubernetes' with a Mermaid architecture diagram, start the preview server, and export the deck as a PDF."*

What happens:

1. `coordinator` dispatches the request to `slide_designer`.
2. `slide_designer` loads the `slidev-presentation` skill (`swarm/skills/slidev-presentation/SKILL.md`), inspects layout patterns from `references/slide-patterns.md`, and drafts the presentation frontmatter and markdown slides, saving them as `slides.md`.
3. `slide_designer` calls `start_slidev_server(slides_artifact="slides.md")`. The tool installs Slidev assets into `.adk/slidev_runtime/` if necessary, binds a local HTTP server, and returns direct clickable URLs in chat:
   - **Slide Show**: `http://localhost:3030`
   - **Presenter Mode**: `http://localhost:3030/presenter`
   - **Overview Grid**: `http://localhost:3030/overview`
4. `slide_designer` calls `export_slidev_deck(slides_artifact="slides.md", output_filename="zero_trust_k8s.pdf")`. Playwright renders each slide headless and saves `zero_trust_k8s.pdf` as a session artifact (`application/pdf`).
5. When you are finished reviewing your slides, tell the coordinator: *"Stop the slide server"*, and `slide_designer` cleanly terminates the process via `stop_slidev_server()`.

---

## Step 9: Multi-Media Production Pipeline (Image, Video, Voice, Music)

The swarm comes pre-configured with Google GenAI media tools (`generate_image`, `generate_video`, `generate_voice`, `generate_music`) and a dedicated creative team — `media_production_team` (`media_producer`, `video_scriptwriter`, `image_generator`, `video_generator`, `voice_artist`, `music_composer`):

> *"Produce a complete 10-second product launch teaser for an artisanal AI coffee roaster: generate a cinematic hero image, animate it into a video clip, record an energetic voiceover, and compose an upbeat lo-fi backing track."*

What happens:

1. `coordinator` orchestrates the creative pipeline through `media_producer` (or invokes individual specialists directly).
2. `image_generator` calls `generate_image(prompt="Cinematic shot of modern minimalist smart coffee roaster with glowing amber heating elements...", aspect_ratio="16:9", output_filename="coffee_hero.png")` using Imagen.
3. `video_generator` calls `generate_video(prompt="Steam gently rising as premium beans tumble through glowing drum...", reference_image_artifact="coffee_hero.png", duration_seconds=8, output_filename="coffee_teaser.mp4")` using Google Veo.
4. `voice_artist` synthesizes speech via `generate_voice(text="Meet precision brewing. The artisanal roast perfected by intelligence.", voice_name="Kore", output_filename="voiceover.wav")` using Gemini TTS.
5. `music_composer` calls `generate_music(prompt="Warm acoustic lo-fi beat with gentle jazz piano and vinyl texture", duration_seconds=15, output_filename="soundtrack.wav")` using Lyria RealTime.
6. `media_producer` bundles all generated media assets into a `production_manifest.json` artifact for your production team.

---

## Step 10: Deep Technical Code Review and Security Audit

Engineering workflows benefit from tiered Gemini model routing, where complex analytical tasks run on high-capacity models (`gemini-4-carbon`):

> *"Coordinator, have the code reviewer and security auditor inspect our FastAPI authentication and session middleware for security vulnerabilities, and have the Docker engineer prepare a hardened production container configuration."*

What happens:

1. `code_reviewer` (powered by `gemini-4-carbon`) evaluates code structure, error handling paths, concurrency safety, and type soundness, outputting `code_review_report.md`.
2. `security_auditor` (powered by `gemini-4-carbon`) conducts threat modeling, scans for OWASP Top 10 vulnerabilities, verifies current CVEs and advisories via `serper_search`, evaluates secret exposure risks, and checks session fixation mitigations — ranking findings by severity with concrete reproduction steps and fixes, saving `security_audit.md`.
3. `docker_engineer` (powered by `gemini-3.5-flash`) drafts a minimal, multi-stage, non-root `Dockerfile` and hardened `docker-compose.yaml` with resource limits, saving `docker_hardening.md`.

---

## Step 11: Real-Time Market Research with Live Search & Skills

Agents can dynamically discover and follow structured methodologies packaged as Agent Skills while leveraging real-time search:

> *"Coordinator, have the researcher conduct a competitive SWOT analysis on current open-source multi-agent frameworks using live web search data, and save the report as 'frameworks_swot.md'."*

What happens:

1. `coordinator` delegates the task to `researcher`.
2. `researcher` discovers and loads the `market-research` skill (`swarm/skills/market-research/SKILL.md`) using its `skills` toolset (`list_skills`, `load_skill`).
3. Following the skill's methodology, `researcher` issues up to 3 focused `serper_search` queries to gather real-time data on framework releases, GitHub adoption, and ecosystem trends.
4. `researcher` synthesizes a structured SWOT matrix covering Strengths, Weaknesses, Opportunities, and Threats, and saves `frameworks_swot.md` as a session artifact.

---

## Step 12: Fetch Web Content with MCP Tools

The swarm ships with a Model Context Protocol server in `swarm/config/mcp.json`, and the `researcher` is pre-assigned the `mcp_fetch` tool:

> *"Coordinator, have the researcher fetch https://example.com/latest-release and summarize the key points as `release_notes_summary.md`."*

What happens:

1. `coordinator` delegates the task to `researcher`.
2. `researcher` calls `mcp_fetch` (a local `uvx mcp-server-fetch` stdio server) to retrieve and convert the page to Markdown.
3. The researcher summarizes the content and saves `release_notes_summary.md` as a session artifact.

Need more servers (filesystem, GitHub, databases, browsers)? See [Connect & Use MCP Tools](../how-to/use-mcp-tools.md).

---

## Step 13: Multi-Step Work with Plan Tracking & Independent Verification

For larger deliverables the coordinator follows the plan/verify workflow baked into its instructions:

> *"Research three deployment options for our agent backend, save a plan, and have the verifier sign off before you write the final walkthrough."*

What happens:

1. `coordinator` saves `plan.md` as an artifact and records its steps with `update_plan_steps(steps=[...])` (statuses: `pending`, `in_progress`, `done`).
2. Subtasks are delegated to specialists; each saves `walkthroughs/<agent_name>.md` as evidence.
3. `coordinator` updates the plan, then delegates to the independent `verifier`, which loads `plan.md` and the walkthroughs in parallel and returns a concise `PASS` or `FAIL` with any failing criteria.
4. The result is recorded with `record_verify_attempt(passed, summary, max_attempts)` - on a failed attempt (`passed=False`) with attempts remaining the coordinator delegates targeted fixes and re-verifies (max 3 attempts).
5. The final `walkthrough.md` is saved with the observed verification results.

You can also dispatch work to a whole configured team (see [Configured Agent Teams](../reference/configuration.md#configured-agent-teams)) — for example, *"Have `media_production_team` produce a teaser package"* — via `delegate_to_agent(team_name="media_production_team", ...)`, or ask the coordinator to mint a new team at runtime with `create_team`.

---

## Next Steps

- **Task guides**: Learn how to [switch models and configure fallbacks](../how-to/switch-models-and-fallbacks.md), [connect external MCP tools](../how-to/use-mcp-tools.md), [create a custom tool](../how-to/create-custom-tool.md), [author an Agent Skill](../how-to/add-agent-skill.md), or [deploy with Docker](../how-to/deploy-with-docker.md).
- **Reference**: Browse the full [configuration schema](../reference/configuration.md) and [tools API](../reference/tools-api.md).
- **Explanation**: Read [Swarm Architecture & Design Decisions](../explanation/architecture.md) to understand how everything fits together.
