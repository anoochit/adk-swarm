---
name: slidev-presentation
description: Create polished, developer-focused presentation slide decks using Slidev (Markdown, Vue components, Mermaid diagrams, Shiki code blocks, and a Swiss-Technical CSS theme). Use whenever asked to create, design, or refine a presentation, pitch deck, tech talk, or Slidev slide deck.
---

# Slidev Presentation Skill

Use this skill whenever asked to design, author, or refine a presentation slide deck using **Slidev** (`@slidev/cli` with `@slidev/theme-seriph`).

## Available Skill Resources

Load these resources on demand with `load_skill_resource`:

- `references/slide-patterns.md` — Copy-ready Slidev markdown layouts (cover bookend, comparison split, 4-card grid, architecture + Mermaid diagram, code + table, 5-step process, pill grid, closing bookend).
- `assets/style.css` — Swiss-Technical light canvas (`#FFFFFF`) + Midnight Navy bookends (`#0F172A`) with Royal Blue (`#2563EB`) and Teal (`#0D9488`) accents.
- `assets/global-bottom.vue` — Minimal fixed footer showing the deck title and zero-padded slide counter (automatically hidden on cover and closing slides).
- `assets/package.json` — Standard Slidev project manifest (`dev`, `build`, `export` scripts).

## Presentation Workflow

1. **Outline the Narrative Arc**:
   - Plan 8–12 crisp slides (unless the user specifies another length):
     - Slide 1: Dark navy cover bookend (`layout: cover`, `class: dark-bookend bookend-left`)
     - Slides 2–N-1: Numbered content slides with monospace section kickers (`01 / Topic`, `02 / Topic`, ...)
     - Final Slide: Dark navy closing bookend (`layout: center`, `class: dark-bookend bookend-center`)
   - Vary slide layouts across consecutive slides (avoid repeating the same grid twice in a row).

2. **Load References & Starter Assets**:
   - Load `references/slide-patterns.md` to match the exact CSS classes, Mermaid theme init block, and HTML structure.
   - When producing a full standalone Slidev project, also load `assets/style.css`, `assets/global-bottom.vue`, and `assets/package.json`.

3. **Author `slides.md`**:
   - Start with Slidev headmatter:
     ```yaml
     ---
     theme: seriph
     colorSchema: light
     title: <Deck Title>
     info: |
       ## <Deck Title>
       <One-line deck summary>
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
     ```
   - Separate slides with `---`.
   - Use `v-click` for progressive reveals on cards, comparison panels, and workflow steps.
   - Wrap Mermaid diagrams inside `<div class="visual-frame">` with an explicit `{scale: ...}` (e.g., `` ```mermaid {scale: 0.56} ``) and the base theme init header from `references/slide-patterns.md` so diagrams never clip or overflow.
   - Add concise presenter notes as HTML comments (`<!-- ... -->`) at the bottom of every slide.

4. **Design & Overflow Guardrails**:
   - Keep text scannable: 1 clear takeaway per slide, concise card copy (1–2 lines per item), no wall-of-text paragraphs.
   - Keep code blocks concise (≤ 12–15 lines) and use Slidev line highlighting (e.g., `` ```ts {2-4|6} ``) instead of dumping full files.
   - Keep Mermaid diagrams focused (≤ 8–10 nodes) so `{scale: ...}` remains legible.
   - Escape `&` as `&amp;` inside raw HTML headings/blocks (`<div>`, `<h3>`, etc.).
   - Use `.kicker` (blue) and `.kicker.kicker-teal` (teal) to signal section transitions.
   - Use `.pdf-card` (neutral `#F8FAFC`), `.pdf-card-white` (elevated white), and `.pdf-card-blue` (highlighted `#EFF6FF`) consistently.

5. **Persist Deliverables, Live Preview & Export**:
   - Always save every generated source file using `save_artifact`:
     - `slides.md` (`mime_type="text/markdown"`)
     - `style.css` (`mime_type="text/css"`) — when creating a full deck
     - `global-bottom.vue` (`mime_type="text/plain"`) — customized with the deck's short uppercase footer label
     - `package.json` (`mime_type="application/json"`) — customized with a slugified package name
   - When the user asks to preview, serve, or run the Slidev server (and `start_slidev_server` is available):
     - Call `start_slidev_server(slides_artifact="slides.md")` and include the returned live URL (`url`), plus `presenter_url` and `overview_url`, directly in your chat response.
     - Call `stop_slidev_server()` when the user asks to stop or kill the Slidev server.
   - When the user asks for a rendered **PDF** output (and `export_slidev_deck` is available):
     - Call `export_slidev_deck(slides_artifact="slides.md")` to generate and save `slides.pdf` (`application/pdf`), or pass `with_clicks=True` to export every `v-click` step as its own page.
   - In your final response, summarize the slide outline, list all saved artifact filenames, include the live Slidev URL if started, and provide quick-start local commands (`npm install`, `npm run dev`, `npm run build`, `npm run export`).

## Pre-Delivery Checklist
- [ ] Valid Slidev headmatter and `---` slide separators throughout.
- [ ] Consecutive slides vary layouts and use `.kicker` / `.kicker-teal` section labels.
- [ ] `&` escaped as `&amp;` inside raw HTML blocks; code blocks and Mermaid diagrams fit without overflow.
- [ ] Presenter notes (`<!-- ... -->`) included at the bottom of every slide.
- [ ] All generated files saved via `save_artifact` with matching MIME types.
