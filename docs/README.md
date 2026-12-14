# ADK Agent Swarm Documentation

This documentation follows the [Diátaxis](https://diataxis.fr/) framework, separating learning, task execution, technical specifications, and conceptual understanding into four distinct sections.

| Quadrant | Purpose | Start Here |
| --- | --- | --- |
| **Tutorials** *(Learning-oriented)* | Step-by-step hands-on lessons for getting started. | [Getting Started with ADK Agent Swarm](tutorials/getting-started.md) |
| **How-To Guides** *(Task-oriented)* | Practical recipes for specific engineering & ops tasks. | [Add a Specialist Agent](how-to/add-specialist-agent.md) · [Switch Models & Fallbacks](how-to/switch-models-and-fallbacks.md) · [Create a Custom Tool](how-to/create-custom-tool.md) · [Use MCP Tools](how-to/use-mcp-tools.md) · [Add an Agent Skill](how-to/add-agent-skill.md) · [Deploy with Docker](how-to/deploy-with-docker.md) |
| **Reference** *(Information-oriented)* | Complete technical specs for config, tools, registry, server & env vars. | [YAML Configuration & Roster](reference/configuration.md) · [Tools & Registry API](reference/tools-api.md) · [Server, CLI & Environment Variables](reference/server-and-env.md) |
| **Explanation** *(Understanding-oriented)* | Architecture, design trade-offs, and deep dives. | [Swarm Architecture & Design Decisions](explanation/architecture.md) · [Design Article](explanation/article.md) |

---

## Directory Layout

```
docs/
├── README.md                              # Documentation hub (this file)
├── tutorials/
│   └── getting-started.md                 # End-to-end first session tutorial
├── how-to/
│   ├── add-specialist-agent.md            # Declarative YAML vs runtime spawning
│   ├── switch-models-and-fallbacks.md     # Runtime model switching & multi-tiered fallback failover
│   ├── create-custom-tool.md              # Building, registering & testing tools
│   ├── use-mcp-tools.md                   # Connecting & assigning Model Context Protocol tools
│   ├── add-agent-skill.md                 # Authoring SKILL.md packages
│   └── deploy-with-docker.md              # Docker, Compose profiles & universal deployment
├── reference/
│   ├── configuration.md                   # swarm_config.yaml schema, 23-agent roster & 4 supervisor teams
│   ├── tools-api.md                       # Tool signatures, return schemas & SwarmRegistry API
│   └── server-and-env.md                  # FastAPI server, ADK CLI, URIs & environment variables
├── explanation/
│   ├── architecture.md                    # System architecture, delegation & persistence model
│   └── article.md                         # Long-form design article
└── presentations/
    ├── slides.md                          # Slidev interactive presentation deck
    ├── style.css                          # Swiss-Technical Slidev stylesheet
    ├── global-bottom.vue                  # Minimal Slidev footer component
    ├── package.json                       # Slidev scripts (dev, build, export)
    └── presentation.pdf                   # Exported PDF presentation
```
