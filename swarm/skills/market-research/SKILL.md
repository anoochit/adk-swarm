---
name: market-research
description: Conduct structured competitive and market intelligence analysis with market sizing, competitor mapping, customer pain points, and actionable SWOT synthesis. Use when asked to analyze an industry, emerging technology, competitor landscape, market opportunity, or go-to-market positioning.
---

# Market Research Skill

Use this skill when asked to analyze an industry, emerging technology, competitor landscape, market sizing, or business opportunity.

## Process Workflow

1. **Scope & Time Context**:
   - Call `get_current_datetime` to anchor the current year and evaluate data recency.
   - Clarify or state the target geography, segment, and time horizon before gathering data.

2. **Information Gathering**:
   - Run targeted `serper_search` (or domain-specific) queries covering:
     - Market size, growth rate (CAGR), and macro/regulatory drivers.
     - Leading incumbents, fast-growing challengers, pricing models, and recent funding/M&A.
     - Customer reviews, forum discussions, and adoption friction points.
   - Prefer primary or authoritative sources (industry reports, company filings, official docs) and record publication dates.

3. **Market Synthesis**:
   - **Market Overview**: Summarize TAM/SAM/SOM (when available), CAGR, and key growth drivers vs. headwinds.
   - **Competitor Landscape**: Present a comparison table (Player, Positioning, Target Segment, Pricing/Model, Key Differentiators) covering incumbents and disruptive entrants.
   - **Customer Demand & Pain Points**: Highlight unmet needs, switching costs, and common complaints.

4. **SWOT & Strategic Takeaways**:
   - **Strengths**: Inherent advantages, moat, distribution, or technological edge.
   - **Weaknesses**: Capability gaps, cost structure, or adoption barriers.
   - **Opportunities**: Underserved segments, regulatory tailwinds, or tech shifts.
   - **Threats**: Commoditization, incumbent retaliation, or macro headwinds.
   - **Recommendations**: Conclude with 3–5 concrete, evidence-backed strategic takeaways or positioning angles.

5. **Deliverable Generation**:
   - Save the finalized report as a structured markdown file using `save_artifact` (e.g., `market-research-<topic>.md`).
   - Include a **Sources** section with links and dates.

## Quality Standards
- Ground every metric, market share, or CAGR in observed sources; never fabricate numbers.
- Explicitly distinguish verified facts from estimates or inferences, and note any data gaps.
