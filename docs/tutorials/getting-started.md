# Tutorial: Getting Started with ADK Agent Swarm

In this tutorial, you will set up **ADK Agent Swarm** locally, run your first multi-agent session, dynamically spawn a new specialist agent, and inspect both the persisted YAML configuration and the versioned session artifacts produced by the swarm.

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

You should see all tests in `tests/test_registry.py`, `tests/test_tools.py`, `tests/test_media.py`, and `tests/test_server.py` pass.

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

The coordinator invokes `list_swarm_agents` and returns the roster of **22 pre-built agents** loaded from `swarm/config/swarm_config.yaml` (including `researcher`, `code_reviewer`, `security_auditor`, `story_writer`, `cmo_growth_hacker`, `slide_designer`, `media_producer`, `image_generator`, `video_generator`, `voice_artist`, `music_composer`, and more).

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

## Next Steps

- **Task guides**: Learn how to [create a custom tool](../how-to/create-custom-tool.md), [author an Agent Skill](../how-to/add-agent-skill.md), or [deploy with Docker](../how-to/deploy-with-docker.md).
- **Reference**: Browse the full [configuration schema](../reference/configuration.md) and [tools API](../reference/tools-api.md).
- **Explanation**: Read [Swarm Architecture & Design Decisions](../explanation/architecture.md) to understand how everything fits together.
