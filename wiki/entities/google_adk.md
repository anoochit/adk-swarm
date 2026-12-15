---
title: Google Agent Development Kit (ADK)
tags: [entity, framework, google-adk, agents]
updated_at: 2026-12-15
sources:
  - sources/9router_google_adk_integration.md
  - sources/lancedb_markdown_google_adk_guide.md
---

# Google Agent Development Kit (ADK)

**Google ADK** (Agent Development Kit) is Google's agentic framework for developing, orchestrating, and evaluating multi-agent workflows. It provides abstractions for agents, tools, memory, multi-agent hierarchies, and web-based developer interfaces (`adk web`).

## Architecture & Model Integration

While Google ADK natively integrates with Google Gemini models, it also provides flexibility to integrate with external LLM backends via adapter classes:

- **`google.adk.agents.LlmAgent`**: Primary agent abstraction that coordinates prompts, instructions, tools, and model invocations.
- **`google.adk.models.lite_llm.LiteLlm`**: Built-in wrapper bridging Google ADK with [[entities/litellm|LiteLLM]]. This wrapper enables ADK agents to invoke non-Google upstream models and third-party endpoints.
- **`google.adk.runners.InMemoryRunner`**: Development and testing runner for dispatching prompts and debugging tool execution traces.
- **`google.adk.sessions.SessionService`**: Session state management layer across multi-turn interactions.

## Retrieval-Augmented Generation (RAG) & Tools

Google ADK promotes a clean Pythonic tool interface: any typed Python function with detailed docstrings can be registered as an agent tool. In RAG implementations, this pattern enables agents to query internal knowledge repositories directly:

- **Embedded Vector Retrieval:** Integrating embedded vector stores such as [[entities/lancedb|LanceDB]] eliminates external database network hops and keeps agent tool latency minimal during iterative reasoning loops.
- **Hierarchical Markdown Ingestion:** Using breadcrumb-aware chunkers preserves section taxonomy (`doc.md > Heading > Subheading`) in retrieved payloads.
- **Grounding & Citation Directives:** Combining tool definitions with strict system instructions enforces source verification, file citations, and prevents model hallucinations.

See [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]] for detailed implementation architecture and patterns.

## Third-Party & Custom Proxy Routing

Because Google ADK does not ship with a dedicated generic OpenAI endpoint adapter, developers use the `LiteLlm` wrapper to interface with local or remote [[concepts/model_routing_proxies|Model Routing & LLM Proxies]]:

- **Double-Prefix Pattern**: Requires prefixing model names with `openai/` so LiteLLM activates its OpenAI-compatible driver.
- **Proxy Compatibility**: Seamlessly routes calls to proxies such as [[entities/9router|9Router]] via standard `api_base` and `api_key` parameters or `OPENAI_API_BASE` / `OPENAI_API_KEY` environment variables.

### Example Instantiation

```python
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

# Point ADK to an OpenAI-compatible proxy (e.g., 9Router)
model = LiteLlm(
    model="openai/kr/claude-sonnet-4.5",
    api_base="http://localhost:20128/v1",
    api_key="sk-your-proxy-key"
)

agent = LlmAgent(
    name="research_agent",
    model=model,
    instruction="Perform research and return concise findings."
)
```

## Best Practices & Gotchas

1. **Explicit API Versioning:** When pointing `LiteLlm` to custom proxies, ensure `api_base` includes the version path (e.g., `/v1`), as LiteLLM appends routes like `/chat/completions` directly.
2. **Tool / Function Calling Support:** Ensure all models selected via external proxies or fallbacks support OpenAI-style tool/function calling schemas if using ADK tools.
3. **Low-Latency RAG Integration:** For local or documentation bases, prefer in-process embedded stores like [[entities/lancedb|LanceDB]] over high-latency external vector services.

## Related Pages
- **Entities:** [[entities/9router|9Router]], [[entities/lancedb|LanceDB]], [[entities/litellm|LiteLLM]]
- **Concepts:** [[concepts/model_routing_proxies|Model Routing & LLM Proxies in Agent Frameworks]], [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]]
- **Sources:** [[sources/9router_google_adk_integration|Calling Models Through 9Router with Google ADK]], [[sources/lancedb_markdown_google_adk_guide|LanceDB Markdown Integration Guide for Google ADK]]
