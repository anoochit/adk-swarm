# How-To: Add a Specialist Agent

You can add a new specialist agent either **declaratively** in YAML (best for version-controlled teams) or **dynamically at runtime** through the coordinator.

---

## Option 1: Declarative YAML Definition

1. Open [swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml) (or the custom file pointed to by `SWARM_CONFIG_PATH`).
2. Append a new entry under `agents:`:

```yaml
- name: data_analyst
  role: Quantitative Data Analyst & Visualization Specialist
  model: gemini-3.8-flash          # Optional; defaults to swarm.default_model
  instruction: |
    You are a senior data analyst. Analyze datasets, compute summary statistics,
    and recommend clear chart types.

    Always persist your final outputs, deliverables, and reports as versioned
    session artifacts using `save_file_as_artifact`.
  tools:
    - serper_search
    - get_current_datetime
    - save_file_as_artifact
    - load_file_artifact
    - list_session_artifacts
  disallow_transfer_to_parent: false
```

3. Restart the server or ADK CLI. `SwarmRegistry.load_from_config()` automatically resolves each tool name against the tool catalog and attaches the new agent to `coordinator.sub_agents`.

> **Tip**: See [Tools & Registry API Reference](../reference/tools-api.md) for all valid tool names you can list under `tools:`.

---

## Option 2: Dynamic Runtime Spawning

Ask the `coordinator` in any active session to spawn a specialist:

> *"Spawn a specialist named `data_analyst` to analyze SaaS churn metrics and save reports as markdown artifacts."*

The coordinator calls `spawn_agent(...)` which delegates to `SwarmRegistry.spawn_runtime_agent()`:

- **`persist=True` (default)**: Registers the agent in memory, links it to `coordinator.sub_agents`, and appends it to `swarm/config/swarm_config.yaml` (guarded against duplicates).
- **`persist=False` (ephemeral)**: Registers the agent for the current process lifetime only without modifying `swarm_config.yaml`.

Every dynamically spawned agent automatically receives:
- `save_file_as_artifact`, `load_file_artifact`, and `list_session_artifacts` (if registered in the tool catalog).
- `DEFAULT_ARTIFACT_INSTRUCTION` appended to its system prompt (unless `save_file_as_artifact` is already mentioned).

---

## Verifying the New Agent

Run a quick check via Python or `list_swarm_agents`:

```bash
uv run python -c "from swarm import root_agent; print([a.name for a in root_agent.sub_agents])"
```
