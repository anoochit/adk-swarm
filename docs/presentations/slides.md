---
theme: seriph
colorSchema: light
title: Building a Self-Organizing Agent Swarm
info: |
  ## Building a Self-Organizing Agent Swarm
  Declarative multi-agent orchestration on Google ADK that spawns and persists specialists at runtime.
fonts:
  sans: Inter
  serif: Space Grotesk
  mono: JetBrains Mono
  weights: '400,500,600,700'
drawings:
  persist: false
transition: fade-out
mdc: true
duration: 20min
layout: cover
class: dark-bookend bookend-left
---

<div class="bookend-eyebrow">Google Agent Development Kit</div>

# Building a Self-Organizing<br />Agent Swarm

<p class="bookend-subtitle">
Declarative multi-agent orchestration that spawns and persists specialists at runtime
</p>

<div class="bookend-bar"></div>

<!--
Welcome to ADK Agent Swarm. Today we'll walk through how to build a declarative, self-expanding multi-agent system on Google ADK that spawns and persists its own specialists at runtime.
-->

---

<div class="kicker">01 / Problem Statement</div>

# Why Monolithic Agents Break Down

<div class="grid grid-cols-[1fr_1px_1fr] gap-8 items-stretch mt-5">
  <div v-click class="pdf-card flex flex-col justify-center gap-3.5">
    <h2 class="!m-0 !text-[1.12rem] text-accent-slate">Static Architectures</h2>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Instruction Dilution:</strong> Giant prompts degrade task precision.
    </p>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Rigid Rosters:</strong> Specialists require manual code edits.
    </p>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Zero Adaptation:</strong> Unanticipated domains cause failures.
    </p>
  </div>
  <div class="pdf-divider-v"></div>
  <div v-click class="pdf-card-blue flex flex-col justify-center gap-3.5">
    <h2 class="!m-0 !text-[1.12rem] text-accent-blue">ADK Agent Swarm</h2>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Focused Personas:</strong> Sharp instructions per specialist.
    </p>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Runtime Spawning:</strong> Coordinator creates missing agents live.
    </p>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Auto-Persistence:</strong> New agents survive system restarts.
    </p>
  </div>
</div>

<!--
Single monolithic agents degrade as prompts grow. ADK Agent Swarm keeps personas focused, spawns missing specialists live, and persists them automatically.
-->

---

<div class="kicker">02 / Engineering Philosophy</div>

# Four Core Design Decisions

<div class="grid grid-cols-4 gap-4 mt-7">
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <svg class="w-6 h-6 text-accent-blue mb-1" viewBox="0 0 24 24" fill="currentColor">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8l-6-6zm-3.5 14.5-2.5-2.5 2.5-2.5 1.06 1.06L10.12 14l1.44 1.44-1.06 1.06zm3 0-1.06-1.06L13.88 14l-1.44-1.44 1.06-1.06L16 14l-2.5 2.5zM13 9V3.5L18.5 9H13z"/>
    </svg>
    <h3 class="!m-0">YAML-First Roster</h3>
    <p class="!m-0 !text-[0.82rem]">Declarative definitions in one file.</p>
  </div>
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <svg class="w-6 h-6 text-accent-teal mb-1" viewBox="0 0 24 24" fill="currentColor">
      <path d="M16 7V3h-2v4h-4V3H8v4H6v5.5C6 15.43 8.15 17.85 11 18.38V21h2v-2.62c2.85-.53 5-2.95 5-5.88V7h-2z"/>
    </svg>
    <h3 class="!m-0">Late Tool Binding</h3>
    <p class="!m-0 !text-[0.82rem]">Strings resolve to Python callables.</p>
  </div>
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <svg class="w-6 h-6 text-accent-blue mb-1" viewBox="0 0 24 24" fill="currentColor">
      <path d="M9.5 2A3.5 3.5 0 0 0 6 5.5c0 .38.06.74.17 1.08A3.5 3.5 0 0 0 4 9.75c0 1.24.64 2.33 1.61 2.95A3.49 3.49 0 0 0 5 14.75c0 1.66 1.15 3.05 2.7 3.41A3.5 3.5 0 0 0 11 21h.5V2.25A3.49 3.49 0 0 0 9.5 2zm5 0c-.72 0-1.4.22-1.96.6V21H13a3.5 3.5 0 0 0 3.3-2.84 3.5 3.5 0 0 0 2.7-3.41c0-.76-.24-1.46-.61-2.05A3.49 3.49 0 0 0 20 9.75c0-1.43-.86-2.66-2.17-3.17.11-.34.17-.7.17-1.08A3.5 3.5 0 0 0 14.5 2z"/>
    </svg>
    <h3 class="!m-0">LLM Coordinator</h3>
    <p class="!m-0 !text-[0.82rem]">Context-aware reasoning replaces static routers.</p>
  </div>
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <svg class="w-6 h-6 text-accent-teal mb-1" viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 3C7.58 3 4 4.79 4 7v10c0 2.21 3.58 4 8 4s8-1.79 8-4V7c0-2.21-3.58-4-8-4zm0 2c3.87 0 6 1.5 6 2s-2.13 2-6 2-6-1.5-6-2 2.13-2 6-2zm0 14c-3.87 0-6-1.5-6-2v-2.23c1.61.78 3.72 1.23 6 1.23s4.39-.45 6-1.23V17c0 .5-2.13 2-6 2zm0-5c-3.87 0-6-1.5-6-2V9.77c1.61.78 3.72 1.23 6 1.23s4.39-.45 6-1.23V12c0 .5-2.13 2-6 2z"/>
    </svg>
    <h3 class="!m-0">Default Persistence</h3>
    <p class="!m-0 !text-[0.82rem]">Spawned specialists write back automatically.</p>
  </div>
</div>

<!--
These four principles keep the codebase small, declarative, testable, and self-evolving.
-->

---

<div class="kicker">03 / System Topology</div>

# Three-Layer Swarm Architecture

<div class="grid grid-cols-[0.9fr_1.15fr] gap-8 items-center mt-2">
  <div class="flex flex-col gap-5">
    <div v-click>
      <h3 class="!text-[1rem] !mb-1 text-accent-blue">1. Configuration Layer</h3>
      <p class="!m-0 !text-[0.85rem]"><code>swarm_config.yaml</code> and <code>mcp.json</code> define models, agents, and external tools.</p>
    </div>
    <div v-click>
      <h3 class="!text-[1rem] !mb-1 text-accent-teal">2. SwarmRegistry Engine</h3>
      <p class="!m-0 !text-[0.85rem]">Wraps agents in <code>FallbackModel</code>, loads skills/MCP, and wires <code>sub_agents</code>.</p>
    </div>
    <div v-click>
      <h3 class="!text-[1rem] !mb-1 text-accent-blue">3. Shared Tool Catalog</h3>
      <p class="!m-0 !text-[0.85rem]">Spawning, model switching, search, artifacts, Slidev, and multi-media.</p>
    </div>
  </div>
  <div class="visual-frame">

```mermaid {scale: 0.54}
%%{init: {'theme': 'base', 'themeVariables': { 'background': 'transparent', 'primaryColor': '#eff6ff', 'primaryTextColor': '#0f172a', 'primaryBorderColor': '#2563eb', 'lineColor': '#64748b', 'secondaryColor': '#f0fdfa', 'tertiaryColor': '#ffffff', 'edgeLabelBackground': '#f8fafc', 'fontFamily': 'Inter, sans-serif' }}}%%
flowchart TB
    User(["User / DevUI / FastAPI"]) <--> Coord["Root Coordinator"]
    Coord <-->|"spawn / delegate / set_model"| Reg["SwarmRegistry"]
    Reg <-->|"Read / Persist"| Cfg[("swarm_config.yaml")]
    MCP[("mcp.json")] -->|"McpToolset"| Reg
    Skills[("SKILL.md")] -->|"SkillToolset"| Reg
    Reg -.->|"FallbackModel"| Spec["25 Specialists"]
    Coord -->|"sub_agents"| Spec
    Spec -.->|"artifact_delta"| Store[("Sessions & Artifacts")]
```

  </div>
</div>

<!--
Three clean layers separate declarative YAML configuration, the SwarmRegistry runtime engine, and the modular tool catalog.
-->

---

<div class="kicker">04 / Declarative Specification</div>

# Configuration Schema: swarm_config.yaml

<div class="grid grid-cols-[1.05fr_1fr] gap-8 items-center mt-4">
  <div>

```yaml
swarm:
  default_model: gemini-3.5-flash
  fallback_models: [gemini-3.5-flash, gemini-3.8-flash]
  auto_fallback: true

agents:
  - name: coordinator
    role: Swarm Orchestrator
    is_root: true
    model: gemini-3.5-flash
    tools:
      - spawn_agent
      - delegate_to_agent
      - set_agent_model
      - create_team
      - update_plan_steps
      - record_verify_attempt
```

  </div>

  <div>

| Field | Architectural Role |
| --- | --- |
| `role` | Maps to ADK `Agent.description` |
| `model` | Per-agent Gemini model override |
| `fallback_models` | Failover chain for retriable HTTP errors |
| `auto_fallback` | Auto-wraps model in `FallbackModel` |
| `tools` | Catalog keys resolved at load time |
| `is_root` | Entry point owning all `sub_agents` |

  </div>
</div>

<!--
One YAML file serves as the single source of truth for both pre-configured and runtime-spawned agents.
-->

---

<div class="kicker kicker-teal">05 / Built-In Workforce</div>

# 26 Pre-Configured Agents

<div class="grid grid-cols-3 gap-3 mt-2">
  <div class="pdf-card !p-3.5">
    <div class="kicker !mb-2">Orchestration &amp; Research</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill roster-pill-primary">coordinator ★</span>
      <span class="roster-pill">verifier</span>
      <span class="roster-pill">generalist</span>
      <span class="roster-pill">researcher</span>
      <span class="roster-pill">technical_writer</span>
      <span class="roster-pill">librarian</span>
    </div>
  </div>
  <div class="pdf-card !p-3.5">
    <div class="kicker kicker-teal !mb-2">Engineering &amp; Ops</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill">python_developer</span>
      <span class="roster-pill">code_reviewer</span>
      <span class="roster-pill">security_auditor</span>
      <span class="roster-pill">docker_engineer</span>
      <span class="roster-pill">linux_admin</span>
    </div>
  </div>
  <div class="pdf-card !p-3.5">
    <div class="kicker !mb-2">Children's Content</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill">story_writer</span>
      <span class="roster-pill">childrens_editor</span>
    </div>
  </div>
  <div class="pdf-card !p-3.5">
    <div class="kicker !mb-2">Business Ops</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill">cmo_growth_hacker</span>
      <span class="roster-pill">cfo_operations</span>
      <span class="roster-pill">customer_success</span>
      <span class="roster-pill">legal_advisor</span>
    </div>
  </div>
  <div class="pdf-card !p-3.5">
    <div class="kicker kicker-teal !mb-2">Creative &amp; Decks</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill">book_cover_designer</span>
      <span class="roster-pill">video_scriptwriter</span>
      <span class="roster-pill">video_editor</span>
      <span class="roster-pill">slide_designer</span>
    </div>
  </div>
  <div class="pdf-card-blue !p-3.5">
    <div class="kicker kicker-teal !mb-2">Multi-Media Generation</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill">media_producer</span>
      <span class="roster-pill">image_generator</span>
      <span class="roster-pill">video_generator</span>
      <span class="roster-pill">voice_artist</span>
      <span class="roster-pill">music_composer</span>
    </div>
  </div>
</div>

<!--
Out of the box, 26 agents (25 specialists) cover orchestration, verification, research, engineering, business operations, creative content, multi-media generation, and wiki knowledge curation — and missing roles spawn on demand.
-->

---

<div class="kicker kicker-teal">06 / Runtime Self-Expansion</div>

# Dynamic Spawning Lifecycle

<div class="grid grid-cols-5 gap-3 items-stretch mt-7">
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num">01</div>
    <h3 class="!text-[0.9rem]">Gap Detected</h3>
    <p class="!m-0 !text-[0.78rem] break-words">Coordinator invokes <code>spawn_agent</code>.</p>
  </div>
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num">02</div>
    <h3 class="!text-[0.9rem]">Auto-Equip</h3>
    <p class="!m-0 !text-[0.78rem]">Default artifact tools attach automatically.</p>
  </div>
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num">03</div>
    <h3 class="!text-[0.9rem]">Live Wiring</h3>
    <p class="!m-0 !text-[0.78rem] break-words">Agent joins <code>root.sub_agents</code>.</p>
  </div>
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num step-num-teal">04</div>
    <h3 class="!text-[0.9rem]">YAML Write</h3>
    <p class="!m-0 !text-[0.78rem]">Idempotent deduplication guards disk save.</p>
  </div>
  <div v-click class="pdf-card-blue !p-3.5 flex flex-col">
    <div class="step-num">05</div>
    <h3 class="!text-[0.9rem]">Execution</h3>
    <p class="!m-0 !text-[0.78rem]">Specialist immediately handles delegated work.</p>
  </div>
</div>

<!--
Every spawned agent automatically receives artifact tools and DEFAULT_ARTIFACT_INSTRUCTION, links into root_agent.sub_agents, and persists cleanly to YAML.
-->

---

<div class="kicker">07 / Shared Capabilities</div>

# Closure Factories, Real-Time Tools &amp; MCP

<div class="flex flex-col gap-3.5 mt-5">
  <div v-click class="pdf-card-white flex items-center gap-5 !py-3.5 !px-5">
    <svg class="w-7 h-7 text-accent-blue shrink-0" viewBox="0 0 24 24" fill="currentColor">
      <path d="M19.14 12.94c.04-.31.06-.63.06-.94s-.02-.63-.06-.94l2.03-1.58a.49.49 0 0 0 .12-.61l-1.92-3.32a.49.49 0 0 0-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.48.48 0 0 0-.48-.41h-3.84a.48.48 0 0 0-.48.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96a.49.49 0 0 0-.59.22L2.74 8.87a.48.48 0 0 0 .12.61l2.03 1.58c-.04.31-.06.63-.06.94s.02.63.06.94l-2.03 1.58a.49.49 0 0 0-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.48-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32a.49.49 0 0 0-.12-.61l-2.01-1.58zM12 15.6A3.6 3.6 0 1 1 12 8.4a3.6 3.6 0 0 1 0 7.2z"/>
    </svg>
    <div>
      <h3 class="!m-0 !mb-0.5">Registry-Bound Tool Factory</h3>
      <p class="!m-0 !text-[0.84rem]"><code>create_swarm_tools(registry)</code> injects dependencies cleanly without global state.</p>
    </div>
  </div>
  <div v-click class="pdf-card-white flex items-center gap-5 !py-3.5 !px-5">
    <svg class="w-7 h-7 text-accent-teal shrink-0" viewBox="0 0 24 24" fill="currentColor">
      <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 17.93c-3.95-.49-7-3.85-7-7.93 0-.62.08-1.21.21-1.79L9 15v1c0 1.1.9 2 2 2v1.93zm6.9-2.54c-.26-.81-1-1.39-1.9-1.39h-1v-3c0-.55-.45-1-1-1H8v-2h2c.55 0 1-.45 1-1V7h2c1.1 0 2-.9 2-2v-.41c2.93 1.19 5 4.06 5 7.41 0 2.08-.8 3.97-2.1 5.39z"/>
    </svg>
    <div>
      <h3 class="!m-0 !mb-0.5">Live Environment, Slidev &amp; Media</h3>
      <p class="!m-0 !text-[0.84rem]"><code>serper_search</code>, weather/datetime, Slidev live server &amp; PDF export, and Imagen/Veo/TTS/Lyria media generators.</p>
    </div>
  </div>
  <div v-click class="pdf-card-white flex items-center gap-5 !py-3.5 !px-5">
    <svg class="w-7 h-7 text-accent-blue shrink-0" viewBox="0 0 24 24" fill="currentColor">
      <path d="M4 6h16v2H4zm0 5h16v2H4zm0 5h16v2H4z"/>
    </svg>
    <div>
      <h3 class="!m-0 !mb-0.5">Native Skills &amp; Model Context Protocol (MCP)</h3>
      <p class="!m-0 !text-[0.84rem]">Progressive <code>SkillToolset</code> (<code>SKILL.md</code>) and <code>McpToolset</code> (<code>swarm/config/mcp.json</code> for stdio, SSE &amp; HTTP servers).</p>
    </div>
  </div>
</div>

<!--
Modular tools under swarm/tools/ avoid globals via closure factories and return structured dicts for safe agent loops.
-->

---

<div class="kicker kicker-teal">08 / Model Resilience</div>

# 3-Tier Failover &amp; Runtime Model Switching

<div class="grid grid-cols-3 gap-5 mt-8">
  <div v-click class="pdf-card flex flex-col justify-between">
    <div>
      <div class="step-num">Tier 1</div>
      <h3 class="!text-[1rem] !mb-2 text-accent-blue">In-Flight Fallback</h3>
      <p class="!m-0 !text-[0.84rem]">
        ADK <code>FallbackModel</code> intercepts retriable HTTP errors (429, 500, 502, 503, 504) and transparently switches models mid-turn.
      </p>
    </div>
    <div class="mt-4 pt-3 border-t border-slate-200">
      <span class="text-[0.75rem] font-mono text-slate-500">Zero turn loss · Seamless</span>
    </div>
  </div>
  <div v-click class="pdf-card flex flex-col justify-between">
    <div>
      <div class="step-num step-num-teal">Tier 2</div>
      <h3 class="!text-[1rem] !mb-2 text-accent-teal">Delegation Recovery</h3>
      <p class="!m-0 !text-[0.84rem]">
        <code>delegate_to_agent</code> traps runtime model invocation failures, automatically retrying the delegated task on <code>swarm.default_model</code>.
      </p>
    </div>
    <div class="mt-4 pt-3 border-t border-slate-200">
      <span class="text-[0.75rem] font-mono text-slate-500">Autonomous self-healing</span>
    </div>
  </div>
  <div v-click class="pdf-card-blue flex flex-col justify-between">
    <div>
      <div class="step-num">Tier 3</div>
      <h3 class="!text-[1rem] !mb-2 text-accent-blue">Live Model Switching</h3>
      <p class="!m-0 !text-[0.84rem]">
        <code>set_agent_model</code> allows coordinator or operators to reassign an agent's LLM model on the fly, with auto-persistence to YAML.
      </p>
    </div>
    <div class="mt-4 pt-3 border-t border-slate-200">
      <span class="text-[0.75rem] font-mono text-slate-500">Instant mutation + YAML save</span>
    </div>
  </div>
</div>

<!--
Three tiers of resilience guarantee reliability: transparent FallbackModel for API glitches, delegation recovery on worker errors, and dynamic runtime model switching.
-->

---

<div class="kicker kicker-teal">09 / Coordination &amp; State</div>

# Delegation Modes &amp; Session Artifacts

<div class="grid grid-cols-3 gap-5 mt-8">
  <div v-click class="pdf-card">
    <h3 class="!text-[1rem] !mb-2 text-accent-blue">Programmatic Dispatch</h3>
    <p class="!m-0 !text-[0.84rem]">
      <code>delegate_to_agent</code> runs isolated <code>InMemoryRunner</code> sessions with self-healing fallback and inherits parent <code>artifact_service</code>.
    </p>
  </div>
  <div v-click class="pdf-card">
    <h3 class="!text-[1rem] !mb-2 text-accent-teal">Native ADK Transfer</h3>
    <p class="!m-0 !text-[0.84rem]">
      Direct sub-agent handoff for pass-through user dialogue with automatic parent return.
    </p>
  </div>
  <div v-click class="pdf-card">
    <h3 class="!text-[1rem] !mb-2 text-accent-blue">Versioned Artifacts</h3>
    <p class="!m-0 !text-[0.84rem]">
      Auto-incrementing file revisions and <code>artifact_delta</code> propagation across specialist turns.
    </p>
  </div>
</div>

<!--
Delegated workers inherit app_name, user_id, session_id, and artifact_service from the parent invocation so deliverables stay unified in one session.
-->

---

<div class="kicker">10 / Production Deployment</div>

# Universal Docker &amp; FastAPI Stack

<div class="grid grid-cols-[1.05fr_1fr] gap-8 items-center mt-3">
  <div>

```bash
# Default zero-config stack (SQLite + file artifacts)
docker compose up -d --build

# Optional production profiles
docker compose --profile postgres up -d
docker compose --profile proxy up -d
docker compose --profile observability up -d
docker compose --profile full up -d
```

  </div>
  <div class="flex flex-col gap-2.5">
    <div v-click class="pdf-card !py-2.5 !px-4">
      <h3 class="!text-[0.88rem] !mb-0.5 text-accent-blue">Core · adk-swarm</h3>
      <p class="!m-0 !text-[0.78rem]">Multi-stage Python 3.13 + <code>uv</code>, SQLite sessions &amp; memory, bind-mounted config.</p>
    </div>
    <div v-click class="pdf-card !py-2.5 !px-4">
      <h3 class="!text-[0.88rem] !mb-0.5 text-accent-teal">postgres · PostgreSQL 17</h3>
      <p class="!m-0 !text-[0.78rem]">Production ADK <code>DatabaseSessionService</code> via <code>postgresql+asyncpg://</code>.</p>
    </div>
    <div v-click class="pdf-card !py-2.5 !px-4">
      <h3 class="!text-[0.88rem] !mb-0.5 text-accent-blue">proxy &amp; observability</h3>
      <p class="!m-0 !text-[0.78rem]">Caddy 2 HTTPS + SSE streaming, and Jaeger 2 native OTLP traces.</p>
    </div>
  </div>
</div>

<!--
The same container runs locally with zero configuration or scales up with Postgres, Caddy HTTPS, and Jaeger tracing profiles.
-->

---

<div class="kicker">11 / Runtime &amp; Verification</div>

# ADK Surfaces &amp; Automated Testing

<div class="mt-4">

| Command | Runtime Surface | Primary Purpose |
| --- | --- | --- |
| `uv run adk web . --port 8000` | Browser DevUI | Visual event inspection &amp; chat playground |
| `uv run adk run swarm` | Terminal REPL | Interactive command-line execution |
| `uv run adk api_server swarm` | HTTP REST API | Programmatic service integration |
| `uv run python main.py` | FastAPI Server | SQLite sessions, file artifacts &amp; CORS |
| `uv run pytest -v` | Test Suite | 40 tests: YAML, artifacts, Slidev, media, MCP, resilience &amp; mocked APIs |

</div>

<!--
Every ADK runtime surface works out of the box alongside a fast, deterministic 40-test pytest suite.
-->

---
layout: center
class: dark-bookend bookend-center
---

<div class="bookend-eyebrow">Python ≥ 3.13 &nbsp;•&nbsp; Google ADK ≥ 2.15.0 &nbsp;•&nbsp; Tiered Gemini Models</div>

# Swarms That Evolve With Your Workload

<p class="bookend-subtitle">
Declarative orchestration, MCP tooling, 3-tier model resilience, and self-expanding specialists.
</p>

<div class="bookend-bar"></div>

<!--
Thank you! Clone the repo, explore the Diátaxis documentation in docs/, and try spawning your first specialist agent.
-->
