# Second-Brain Wiki Schema

Conventions for all Markdown pages in `wiki/`.

## Directory Structure
- `entities/` — People, organizations, projects, tools, products
- `concepts/` — Ideas, patterns, architectures, methodologies
- `sources/` — Summaries of external articles, papers, session artifacts, runnable implementations, and ingested reports
- `syntheses/` — Cross-cutting reports, comparisons, decisions, and integrated reference architectures

## Page Types
### `entities/`
Stable referent pages for named things.

Required sections:
- `# Title`
- `## Overview`
- `## Related Pages`

Optional sections:
- `## Key Traits`
- `## Integrations`
- `## Notes`

### `concepts/`
Pattern, architecture, or method pages.

Required sections:
- `# Title`
- `## Summary`
- `## Mechanics` or `## Architecture`
- `## Related Pages`

### `sources/`
Source summary pages for external docs, artifacts, reports, guides, or runnable code.

Required sections:
- `# Title`
- short summary near top
- one or more body sections that capture source content
- `## Related Pages`

### `syntheses/`
Cross-source pages that combine multiple pages into one decision or architecture.

Required sections:
- `# Title`
- `## Executive Summary`
- `## Integrated View` or `## Analysis`
- `## Related Pages`

## Page Naming
- File names use lowercase `snake_case.md`.
- Use concise, stable names.
- Name by subject, not by date or revision.
- If page is about one named thing, use that thing: `google_adk.md`, `lancedb.md`.
- If page is about one pattern, use pattern words: `model_routing_proxies.md`.
- If page is about one source, use source topic: `lancedb_markdown_google_adk_guide.md`.
- If page is about combined architecture, use synthesis topic: `google_adk_production_architecture.md`.

## Log Rules
`wiki/log.md` is append-only maintenance log.
- Log every create, update, move, rename, deprecate, and delete.
- One bullet per action.
- Keep newest entries at bottom.
- Format: `- **YYYY-MM-DD HH:MM UTC** | `path` — action summary`
- Use exact page path or target path after move.
- Include cleanup actions too, including broken-link fixes and index updates.
- Do not rewrite history unless fixing obvious formatting breakage.

## Index Rules
`wiki/index.md` is master catalog.
- Keep every active page listed.
- Update immediately when pages are added, moved, renamed, or removed.
- Group by directory section: Entities, Concepts, Sources, Syntheses.
- Use wikilinks with display text and short description.
- Remove dead links fast.
- Prefer one line per page.

## Link Conventions
- Use wikilinks for internal links (e.g. `concepts/concept_name` wrapped in double brackets).
- Use display text when title is long (e.g. `entities/entity_name|Display Text` wrapped in double brackets).
- Link by path without `.md`.
- Keep links relative to `wiki/` root.
- Link related pages in `Related Pages` sections and in body where needed.
- Avoid raw bracket text for links in prose.

## Source Citation Format
- For source-summary pages, cite source file paths in frontmatter `sources:`.
- For narrative citations in body, use wikilinks to source pages.
- Keep source refs stable and path-based.
- When summarizing external content, mention source title once near top.
- For exact code or command text, preserve literal text.

## Artifact / Session Ref Format
- Use path-like refs for artifacts: `sources/name.md`, `concepts/name.md`, `entities/name.md`.
- For ingestion or generated artifacts, record source page path in `sources:`.
- If session or walkthrough artifact exists, keep it in `sources/` and reference by page path.
- If a page is a derived report from a session artifact, make that provenance explicit near top.
- Use plain path refs in log entries and frontmatter.

## When to Use `sources/` vs `syntheses/`
- Use `sources/` when page tracks one source artifact, one guide, one report, or one runnable implementation.
- Use `sources/` for summaries, extracts, implementation notes, and ingested artifacts.
- Use `syntheses/` when page merges multiple `sources/` and `concepts/` into one integrated view.
- Use `syntheses/` for decision matrices, comparative analysis, and reference architectures.
- If page can stand alone as one external source summary, keep it in `sources/`.
- If page answers “what does all this mean together?”, make it `syntheses/`.

## Frontmatter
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

Optional fields:
- `aliases:` alternative names or spellings
- `status:` draft, active, deprecated, removed
- `created_at:` first creation date
- `author:` human or system origin
- `summary:` short one-line description
- `type:` entity, concept, source, synthesis
- `related:` extra path refs when needed

## General Rules
- Use wikilinks to cross-link related pages.
- Keep `index.md` updated when adding new pages.
- Prefer terse, factual page titles.
- Keep frontmatter small.
- Keep content grounded in page type.
