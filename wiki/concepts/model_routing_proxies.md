---
title: Model Routing & LLM Proxies in Agent Frameworks
tags: [concept, architecture, model-routing, proxy, reliability]
updated_at: 2026-12-14
sources:
  - wiki/sources/9router_google_adk_integration.md
---

# Model Routing & LLM Proxies in Agent Frameworks

**Model Routing & LLM Proxies** represent an architectural pattern where an intermediary proxy layer sits between AI agent frameworks and upstream model providers. This pattern abstracts provider-specific SDKs, unifies request/response schemas under common protocols (typically OpenAI-compatible endpoints), and decouples application code from model infrastructure.

---

## Architectural Pattern

```
Agent Framework (e.g., Google ADK, LangChain, CrewAI)
        │
        ▼  Unified Protocol (OpenAI format)
┌──────────────────────────────────────────────┐
│             LLM Routing Proxy                │
│    (e.g., 9Router, LiteLLM Proxy, Portkey)   │
│                                              │
│  • Routing & Prefix Dispatch                 │
│  • Automated Fallbacks & Retries             │
│  • Centralized Key & Quota Management        │
│  • Observability & Cost Tracking             │
└───────────────┬──────────────────────────────┘
                │
    ┌───────────┼───────────┐
    ▼           ▼           ▼
Claude 3.5    GPT-4o      Ollama / Local
(Anthropic)  (OpenAI)
```

---

## Key Benefits

1. **Vendor Decoupling:** Agent source code references logical routing tags or model proxies instead of hardcoded vendor endpoints and SDKs.
2. **Dynamic Fallbacks & High Availability:** Proxies can automatically failover across models and providers when experiencing rate limits (HTTP 429), timeouts, or service outages.
3. **Unified Observability & Cost Control:** Token usage, spend limits, latency metrics, and API keys are administered centrally rather than distributed across microservices or individual developer environments.
4. **Local & Hybrid Development:** Enables routing between local LLMs (e.g. Ollama, vLLM) and commercial APIs without changing agent definitions.

---

## Mechanics & Integration Conventions

### 1. The Double-Prefix Pattern
When connecting an agent framework adapter (such as [[entities/google_adk|Google ADK]]'s `LiteLlm`) to a proxy that itself routes based on prefixes (such as [[entities/9router|9Router]]):

- **First Prefix (`openai/`):** Consumed by the client translation layer ([[entities/litellm|LiteLLM]]) to select the OpenAI HTTP driver.
- **Second Prefix (`<routing-prefix>/`, e.g., `kr/`):** Forwarded to the proxy to select the upstream provider account or routing group.
- **Model Name:** The underlying model identifier forwarded to the upstream provider (e.g. `claude-sonnet-4.5`).

### 2. Path & Base URL Normalization
LiteLLM and many client libraries append `/chat/completions` directly to `api_base`. Therefore:
- Correct: `http://localhost:20128/v1` -> dispatches to `http://localhost:20128/v1/chat/completions`.
- Incorrect: `http://localhost:20128` -> dispatches to `http://localhost:20128/chat/completions` (causing HTTP 404).

### 3. Tool / Function Calling Parity in Fallbacks
In multi-agent systems, agents frequently rely on structured function calling (tools). When configuring fallback tiers across diverse models (e.g., from Claude to a smaller local or alternate model):
- Every model in the fallback tier **must support compatible tool-calling schemas**.
- If a fallback routes to a model lacking function-calling capabilities, tool invocations will fail silently or yield parse errors at runtime.

---

## Related Pages
- **Entities:** [[entities/9router]], [[entities/google_adk]], [[entities/litellm]]
- **Sources:** [[sources/9router_google_adk_integration]]
