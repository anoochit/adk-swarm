---
title: 9Router
tags: [entity, proxy, llm-routing, tool]
updated_at: 2026-12-14
sources:
  - sources/9router_google_adk_integration.md
  - https://github.com/decolua/9router
---

# 9Router

**9Router** is an open-source local proxy service designed to sit between client applications or agent frameworks and multiple upstream Large Language Model (LLM) providers (such as Anthropic Claude, OpenAI GPT, and others).

- **Repository:** [decolua/9router](https://github.com/decolua/9router)
- **Default Endpoint:** `http://localhost:20128/v1`
- **Dashboard UI:** `http://localhost:20128/dashboard`

## Core Capabilities

1. **Unified OpenAI-Compatible API:** Exposes standard endpoints (such as `/v1/chat/completions`), allowing any OpenAI-compatible client or agent framework to interact with multiple providers.
2. **Prefix-Based Model Dispatch:** Routes requests based on model name prefixes (e.g., `kr/claude-sonnet-4.5` routes through an Anthropic upstream credential, while `oc/gpt-4o` routes through OpenAI).
3. **Automated Fallback Tiers:** Supports configurable fallback paths across models and upstream providers in case of rate limits, downtime, or quota depletion.
4. **Centralized Key & Quota Management:** Consolidates third-party API credentials in the local proxy service rather than dispersing them across client apps and agents.

## Integration with Agent Frameworks

9Router can be integrated into frameworks like [[entities/google_adk|Google Agent Development Kit (ADK)]] via [[entities/litellm|LiteLLM]] (`google.adk.models.lite_llm.LiteLlm`).

### Double-Prefix Requirement
When invoked via LiteLLM:
- Format: `openai/<routing-prefix>/<model>` (e.g., `openai/kr/claude-sonnet-4.5`).
- The leading `openai/` tells LiteLLM to use its OpenAI client and is stripped.
- The remainder (`kr/claude-sonnet-4.5`) reaches 9Router, which resolves the `kr/` routing prefix.

### Gotchas & Operational Considerations
- **Function Calling in Fallbacks:** When using tool calling with agents, all models in 9Router's configured fallback chain must support OpenAI-compatible function calling to prevent silent execution failures upon failover.
- **Base URL Suffix:** The client `api_base` must explicitly point to `http://localhost:20128/v1` (with the `/v1` suffix).

## Related Pages
- **Entities:** [[entities/google_adk]], [[entities/litellm]]
- **Concepts:** [[concepts/model_routing_proxies]]
- **Sources:** [[sources/9router_google_adk_integration]]
