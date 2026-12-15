---
title: Google Agent Development Kit (ADK)
tags: [entity, framework, google-adk, agents]
updated_at: 2026-12-14
sources:
  - sources/9router_google_adk_integration.md
---

# Google Agent Development Kit (ADK)

**Google ADK** (Agent Development Kit) is Google's agentic framework for developing, orchestrating, and evaluating multi-agent workflows. It provides abstractions for agents, tools, memory, multi-agent hierarchies, and web-based developer interfaces (`adk web`).

## Architecture & Model Integration

While Google ADK natively integrates with Google Gemini models, it also provides flexibility to integrate with external LLM backends via adapter classes:

- **`google.adk.agents.LlmAgent`**: Primary agent abstraction that coordinates prompts, instructions, tools, and model invocations.
- **`google.adk.models.lite_llm.LiteLlm`**: Built-in wrapper bridging Google ADK with [[entities/litellm|LiteLLM]]. This wrapper enables ADK agents to invoke non-Google upstream models and third-party endpoints.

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

## Related Pages
- **Entities:** [[entities/9router]], [[entities/litellm]]
- **Concepts:** [[concepts/model_routing_proxies]]
- **Sources:** [[sources/9router_google_adk_integration]]
