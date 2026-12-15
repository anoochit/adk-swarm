# Second-Brain Wiki Schema

Conventions for all Markdown pages in `wiki/`.

## Directory Structure
- `entities/` — People, organizations, projects, tools, products
- `concepts/` — Ideas, patterns, architectures, methodologies
- `sources/` — Summaries of external articles, papers, or session artifacts
- `syntheses/` — Cross-cutting reports, comparisons, and decisions

## Page Format
Every page should start with lightweight YAML frontmatter:

```yaml
---
title: Page Title
tags: [tag1, tag2]
updated_at: YYYY-MM-DD
sources:
  - optional-source-or-artifact-ref
---
```

Use wikilinks (e.g. `[[concepts/model_routing_proxies]]` or `[[entities/google_adk|Google ADK]]`) to cross-link related pages.
Keep `index.md` updated when adding new pages.
