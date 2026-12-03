# Slidev Layout Patterns Reference

Use these copy-ready patterns with `assets/style.css` and `assets/global-bottom.vue`.

---

## 1. Headmatter + Cover Bookend (Slide 1)

```markdown
---
theme: seriph
colorSchema: light
title: Your Presentation Title
info: |
  ## Your Presentation Title
  Concise one-line description of the presentation.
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

<div class="bookend-eyebrow">Category or Organization</div>

# Main Presentation Title<br />Second Line

<p class="bookend-subtitle">
One crisp sentence framing the audience's core takeaway
</p>

<div class="bookend-bar"></div>

<!--
Opening speaker notes introducing the talk and what the audience will learn.
-->
```

---

## 2. Two-Column Comparison Split

```markdown
---

<div class="kicker">01 / Problem Statement</div>

# Current Approach vs. Proposed Solution

<div class="grid grid-cols-[1fr_1px_1fr] gap-8 items-stretch mt-5">
  <div v-click class="pdf-card flex flex-col justify-center gap-3.5">
    <h2 class="!m-0 !text-[1.12rem] text-accent-slate">Before</h2>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Pain Point 1:</strong> Short concrete explanation.
    </p>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Pain Point 2:</strong> Short concrete explanation.
    </p>
  </div>
  <div class="pdf-divider-v"></div>
  <div v-click class="pdf-card-blue flex flex-col justify-center gap-3.5">
    <h2 class="!m-0 !text-[1.12rem] text-accent-blue">After</h2>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Benefit 1:</strong> Short concrete explanation.
    </p>
    <p class="!m-0 !text-[0.88rem]">
      <strong>Benefit 2:</strong> Short concrete explanation.
    </p>
  </div>
</div>

<!--
Contrast the status quo against the proposed design.
-->
```

---

## 3. Four-Column Feature Cards

```markdown
---

<div class="kicker">02 / Core Principles</div>

# Four Key Design Pillars

<div class="grid grid-cols-4 gap-4 mt-7">
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <div class="step-num">01</div>
    <h3 class="!m-0">Pillar One</h3>
    <p class="!m-0 !text-[0.82rem]">Brief 5–8 word explanation.</p>
  </div>
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <div class="step-num step-num-teal">02</div>
    <h3 class="!m-0">Pillar Two</h3>
    <p class="!m-0 !text-[0.82rem]">Brief 5–8 word explanation.</p>
  </div>
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <div class="step-num">03</div>
    <h3 class="!m-0">Pillar Three</h3>
    <p class="!m-0 !text-[0.82rem]">Brief 5–8 word explanation.</p>
  </div>
  <div v-click class="pdf-card-white flex flex-col gap-2">
    <div class="step-num step-num-teal">04</div>
    <h3 class="!m-0">Pillar Four</h3>
    <p class="!m-0 !text-[0.82rem]">Brief 5–8 word explanation.</p>
  </div>
</div>

<!--
Walk through each pillar concisely.
-->
```

---

## 4. Architecture Split with Themed Mermaid Diagram

```markdown
---

<div class="kicker">03 / System Architecture</div>

# Layered System Overview

<div class="grid grid-cols-[0.9fr_1.15fr] gap-8 items-center mt-2">
  <div class="flex flex-col gap-5">
    <div v-click>
      <h3 class="!text-[1rem] !mb-1 text-accent-blue">1. Layer One</h3>
      <p class="!m-0 !text-[0.85rem]">Concise description with <code>inline_code</code>.</p>
    </div>
    <div v-click>
      <h3 class="!text-[1rem] !mb-1 text-accent-teal">2. Layer Two</h3>
      <p class="!m-0 !text-[0.85rem]">Concise description with <code>inline_code</code>.</p>
    </div>
    <div v-click>
      <h3 class="!text-[1rem] !mb-1 text-accent-blue">3. Layer Three</h3>
      <p class="!m-0 !text-[0.85rem]">Concise description with <code>inline_code</code>.</p>
    </div>
  </div>
  <div class="visual-frame">

```mermaid {scale: 0.58}
%%{init: {'theme': 'base', 'themeVariables': { 'background': 'transparent', 'primaryColor': '#eff6ff', 'primaryTextColor': '#0f172a', 'primaryBorderColor': '#2563eb', 'lineColor': '#64748b', 'secondaryColor': '#f0fdfa', 'tertiaryColor': '#ffffff', 'edgeLabelBackground': '#f8fafc', 'fontFamily': 'Inter, sans-serif' }}}%%
flowchart TB
    A(["Client"]) <--> B["Orchestrator"]
    B --> C["Service Layer"]
    C -.-> D[("Storage")]
```

  </div>
</div>

<!--
Explain how requests flow across the three architectural layers.
-->
```

---

## 5. Dark Code Card + Reference Table

```markdown
---

<div class="kicker">04 / Configuration</div>

# Schema &amp; Key Fields

<div class="grid grid-cols-[1.05fr_1fr] gap-8 items-center mt-4">
  <div>

```yaml
service:
  name: example-app
  replicas: 3
```

  </div>
  <div>

| Field | Purpose |
| --- | --- |
| `name` | Unique service identifier |
| `replicas` | Desired instance count |

  </div>
</div>

<!--
Highlight the minimal configuration required to get started.
-->
```

---

## 6. Five-Step Horizontal Lifecycle

```markdown
---

<div class="kicker kicker-teal">05 / Execution Flow</div>

# End-to-End Request Lifecycle

<div class="grid grid-cols-5 gap-3 items-stretch mt-7">
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num">01</div>
    <h3 class="!text-[0.9rem]">Trigger</h3>
    <p class="!m-0 !text-[0.78rem]">Incoming request received.</p>
  </div>
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num">02</div>
    <h3 class="!text-[0.9rem]">Validate</h3>
    <p class="!m-0 !text-[0.78rem]">Schema &amp; auth checked.</p>
  </div>
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num">03</div>
    <h3 class="!text-[0.9rem]">Process</h3>
    <p class="!m-0 !text-[0.78rem]">Core business logic runs.</p>
  </div>
  <div v-click class="pdf-card !p-3.5 flex flex-col">
    <div class="step-num step-num-teal">04</div>
    <h3 class="!text-[0.9rem]">Persist</h3>
    <p class="!m-0 !text-[0.78rem]">State saved durably.</p>
  </div>
  <div v-click class="pdf-card-blue !p-3.5 flex flex-col">
    <div class="step-num">05</div>
    <h3 class="!text-[0.9rem]">Respond</h3>
    <p class="!m-0 !text-[0.78rem]">Result streamed to caller.</p>
  </div>
</div>

<!--
Trace each step from trigger through final response.
-->
```

---

## 7. Grouped Pill Grid

```markdown
---

<div class="kicker kicker-teal">06 / Ecosystem</div>

# Supported Components

<div class="grid grid-cols-3 gap-3 mt-4">
  <div class="pdf-card !p-3.5">
    <div class="kicker !mb-2">Core</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill roster-pill-primary">primary ★</span>
      <span class="roster-pill">helper</span>
    </div>
  </div>
  <div class="pdf-card !p-3.5">
    <div class="kicker kicker-teal !mb-2">Integrations</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill">connector_a</span>
      <span class="roster-pill">connector_b</span>
    </div>
  </div>
  <div class="pdf-card-blue !p-3.5">
    <div class="kicker kicker-teal !mb-2">Extensions</div>
    <div class="flex flex-wrap gap-1.5">
      <span class="roster-pill">plugin_x</span>
      <span class="roster-pill">plugin_y</span>
    </div>
  </div>
</div>

<!--
Summarize the available modules at a glance.
-->
```

---

## 8. Closing Dark Bookend (Final Slide)

```markdown
---
layout: center
class: dark-bookend bookend-center
---

<div class="bookend-eyebrow">Key Stack &nbsp;•&nbsp; Version &nbsp;•&nbsp; Call to Action</div>

# Closing Headline That Sticks

<p class="bookend-subtitle">
Next steps, repository link, or roadmap takeaway
</p>

<div class="bookend-bar"></div>

<!--
Thank the audience and invite questions.
-->
```
