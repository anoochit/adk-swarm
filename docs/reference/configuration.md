# Reference: YAML Configuration & Built-In Roster

Default location: [swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml)  
Override via environment variable: `SWARM_CONFIG_PATH`

---

## Top-Level Schema

```yaml
version: '1.0'
swarm:
  name: adk_agent_swarm
  default_model: gemini-3.5-flash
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
| `default_model` | `string` | `gemini-2.5-flash` *(registry fallback)* / `gemini-3.5-flash` *(YAML)* | Default Gemini model assigned to agents that omit `model`. |
| `shared_state` | `object` | `{}` | Optional metadata dictionary stored in `SwarmRegistry.config_metadata`. |

### `agents[]` Item Schema

| Field | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `name` | `string` | Yes | — | Unique lowercase identifier (used in `delegate_to_agent`, `get_agent`, and ADK transfers). |
| `role` | `string` | No | `"Agent <name>"` | Maps to ADK `Agent.description`, visible to the coordinator for routing. |
| `is_root` | `bool` | No | `false` | Marks the entry-point agent (`root_agent`). All other agents become its `sub_agents`. |
| `model` | `string` | No | `swarm.default_model` | Gemini model ID for this agent. |
| `instruction` | `string` | No | `""` | System prompt governing the agent's behavior. |
| `tools` | `list[string]` | No | `[]` | Tool names resolved from `SwarmRegistry.tool_catalog`. Unknown names are skipped. |
| `disallow_transfer_to_parent` | `bool` | No | `false` | ADK constraint preventing transfer back to parent agent. |
| `disallow_transfer_to_peers` | `bool` | No | `false` | ADK constraint preventing transfer to sibling agents. |

---

## Built-In Specialist Roster (17 Agents)

All 17 agents in the default `swarm_config.yaml` use `gemini-3.5-flash` and include the three session artifact tools (`save_file_as_artifact`, `load_file_artifact`, `list_session_artifacts`).

| Agent | Category | Role | Extra Tools Beyond Artifacts |
| --- | --- | --- | --- |
| `coordinator` *(root)* | Orchestration | Swarm Orchestrator and Dispatcher | `spawn_agent`, `list_swarm_agents`, `delegate_to_agent`, `get_weather_forecast`, `get_current_datetime` |
| `generalist` | Orchestration | Multi-disciplinary Problem Solver & Task Generalist | `skills`, `serper_search`, `get_current_datetime`, `get_weather_forecast` |
| `researcher` | Research | General Technical Researcher | `skills`, `serper_search`, `get_current_datetime`, `get_weather_forecast` |
| `code_reviewer` | Engineering & Ops | Code Review & Quality Specialist | — |
| `security_auditor` | Engineering & Ops | Application Security Auditor | — |
| `docker_engineer` | Engineering & Ops | Docker containerization, image building, and deployment | — |
| `linux_admin` | Engineering & Ops | Linux server administration, networking, security & tuning | — |
| `story_writer` | Children's Content | Children's Story Author | — |
| `childrens_editor` | Children's Content | Children's Content Editor | — |
| `cmo_growth_hacker` | Solopreneur Business | Chief Marketing Officer & Growth Hacker for Solopreneurs | `serper_search`, `get_current_datetime` |
| `cfo_operations` | Solopreneur Business | Chief Financial Officer & Operations Advisor for Solopreneurs | `serper_search`, `get_current_datetime` |
| `customer_success` | Solopreneur Business | Customer Success & Support Manager for Solopreneurs | — |
| `legal_advisor` | Solopreneur Business | Legal & Compliance Advisor for Solopreneurs | `serper_search`, `get_current_datetime` |
| `book_cover_designer` | Creative & Media | Book Cover Designer and Creative Art Director | — |
| `video_scriptwriter` | Creative & Media | Short-Form Video Scriptwriter | — |
| `video_editor` | Creative & Media | Video Editor and Storyboard Artist | — |
| `slide_designer` | Creative & Media | HTML and PDF Slide Design Specialist | — |
