---
title: LiteLLM
tags: [entity, library, proxy, llm-routing]
updated_at: 2026-12-14
sources:
  - wiki/sources/9router_google_adk_integration.md
---

# LiteLLM

**LiteLLM** is an open-source library and proxy that provides a standardized interface for calling 100+ LLM APIs using the OpenAI format. It translates parameters, handles response streaming, normalizes exceptions, and supports retries, caching, and fallbacks.

## Role in Google ADK

[[entities/google_adk|Google Agent Development Kit (ADK)]] ships with an official wrapper module:
```python
google.adk.models.lite_llm.LiteLlm
```

This class embeds LiteLLM into ADK's model architecture, allowing ADK agents (`LlmAgent`) to interact with non-Gemini providers and custom proxy services.

## Model Prefix Routing Mechanics

LiteLLM relies on explicit provider prefixes in the model string to determine which backend client to instantiate:
- **`openai/<model>`**: Activates the OpenAI-compatible HTTP driver. LiteLLM strips `openai/` and dispatches the remaining string as the `model` parameter to `api_base`.
- **Custom Proxies:** When chaining LiteLLM to proxies like [[entities/9router|9Router]], a double prefix is required (e.g., `openai/kr/claude-sonnet-4.5`). Omitting `openai/` causes LiteLLM to treat the proxy prefix as an unsupported native provider.

## Environment Configuration

LiteLLM automatically loads OpenAI environment variables:
- `OPENAI_API_BASE`: Endpoint base URL (e.g. `http://localhost:20128/v1`).
- `OPENAI_API_KEY`: Authentication key.

> **Path Gotcha:** LiteLLM appends routes like `/chat/completions` directly to `api_base`. Therefore, `api_base` must contain `/v1` (e.g., `http://localhost:20128/v1`) rather than the raw domain root.

## Related Pages
- **Entities:** [[entities/google_adk]], [[entities/9router]]
- **Concepts:** [[concepts/model_routing_proxies]]
- **Sources:** [[sources/9router_google_adk_integration]]
