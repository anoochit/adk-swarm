# How-To: Add an Agent Skill

ADK Agent Swarm uses Google ADK's native `SkillToolset` for progressive capability disclosure. Skills live in [swarm/skills/](../../swarm/skills/) and are auto-discovered at startup.

---

## Step 1: Create a Skill Folder and `SKILL.md`

Create a subdirectory under `swarm/skills/` named after your skill (lowercase with hyphens) containing a `SKILL.md` file with YAML front matter (`name` and `description`):

```
swarm/skills/
├── market-research/            # shipped
│   └── SKILL.md
├── slidev-presentation/        # shipped
│   ├── SKILL.md
│   ├── references/
│   │   └── slide-patterns.md
│   └── assets/
│       ├── style.css
│       ├── global-bottom.vue
│       └── package.json
└── threat-modeling/            # ← new skill you create
    └── SKILL.md
```

*(You can optionally include `references/`, `assets/`, and `scripts/` subdirectories inside a skill folder — ADK's `SkillToolset` automatically exposes them via `load_skill_resource`, as demonstrated in `slidev-presentation`.)*

Example `swarm/skills/threat-modeling/SKILL.md`:

```markdown
---
name: threat-modeling
description: Perform structured STRIDE threat modeling for web services and APIs.
---

# Threat Modeling Skill

Use this skill when evaluating the security posture of a new service or architecture.

## Process Workflow

1. **System Decomposition**: Identify trust boundaries, data flows, entry points, and assets.
2. **STRIDE Analysis**: Evaluate Spoofing, Tampering, Repudiation, Information Disclosure,
   Denial of Service, and Elevation of Privilege per component.
3. **Prioritized Mitigations**: Rank findings by likelihood and impact with concrete remediations.
4. **Deliverable**: Save the report as `threat_model.md` using `save_artifact`.
```

---

## Step 2: Assign the `skills` Toolset to Agents

At startup, `swarm/agent.py` calls `registry.load_skills_toolset(DEFAULT_SKILLS_DIR)`, which scans `swarm/skills/` for subdirectories containing `SKILL.md` and registers a single `SkillToolset` (initialized with `UnsafeLocalCodeExecutor` for script execution) under the tool name `skills`.

Assign `skills` to any agent in [swarm/config/swarm_config.yaml](../../swarm/config/swarm_config.yaml):

```yaml
- name: security_auditor
  tools:
    - skills
    - save_artifact
    - load_artifact
    - list_artifacts
```

*(By default, `generalist`, `researcher`, `slide_designer`, `technical_writer`, and `python_developer` already have `skills` assigned.)*

---

## Step 3: Verify Skill Discovery

Run the registry skill test or verify discovery directly:

```bash
uv run pytest tests/test_registry.py -k skills -v
```

Once active, equipped agents see `list_skills`, `load_skill`, and `load_skill_resource` tools and load full instructions and assets only when a user request matches the skill's description.
