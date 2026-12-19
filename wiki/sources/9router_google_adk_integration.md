---
title: "Calling Models Through 9Router with Google ADK (Source Summary)"
tags: [source, google-adk, 9router, litellm, model-routing]
updated_at: 2026-12-16
sources:
  - 9router_google_adk_summary.md
  - https://blog.redlinesoft.net/posts/calling-models-through-9router-with-google-adk/
---

# Calling Models Through 9Router with Google ADK

Technical summary of the blog post published on December 14, 2026 at [RedlineSoft](https://blog.redlinesoft.net/posts/calling-models-through-9router-with-google-adk/).

## 1. Executive Summary

This post demonstrates how to connect [[entities/google_adk|Google Agent Development Kit (ADK)]] agents to [[entities/9router|9Router]], a local proxy providing an OpenAI-compatible endpoint in front of heterogeneous upstream LLMs. 

Because [[entities/google_adk|Google ADK]] lacks a generic, direct OpenAI-compatible endpoint model class, the integration leverages ADK's built-in `google.adk.models.lite_llm.LiteLlm` wrapper (powered by [[entities/litellm|LiteLLM]]). By applying a **double-prefix routing convention** (`openai/<routing-prefix>/<model>`), developers can point ADK agents to 9Router, enabling zero-code provider switching, resilient fallback tiers, and centralized API governance.

*Series Note:* This post covers chat routing. The second post in this series, [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]], extends 9Router integration to embeddings, image generation, speech synthesis, audio transcription, video generation, web search, and web fetch tools using ADK session artifacts.

---

## 2. Problem Statement & Motivation

- **No Native Generic Endpoint:** Google ADK is designed primarily around native Gemini/Google models and does not expose a general OpenAI-compatible endpoint adapter out of the box.
- **Provider Coupling:** Direct integration of multiple proprietary LLM SDKs inside agent definitions couples agent logic to vendor APIs and keys.
- **Goal:** Decouple agent definitions from LLM providers using [[concepts/model_routing_proxies|Model Routing & LLM Proxies]]. Upstream models, failover rules, and credentials can then be configured dynamically in 9Router's dashboard without altering agent code.

---

## 3. Architecture & Mechanics

```
┌────────────────────────────────────────────────────────┐
│                   Google ADK Agent                     │
│  (LlmAgent / Multi-agent hierarchy / Tools / adk web)   │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│              google.adk.models.lite_llm                │
│                       LiteLlm                          │
│                                                        │
│  • Reads prefix "openai/" -> selects OpenAI-compatible  │
│    client driver                                       │
│  • Strips "openai/" and forwards target model verbatim │
│  • Resolves API base & key from args or env vars       │
└───────────────────────────┬────────────────────────────┘
                            │ HTTP POST (e.g., /chat/completions)
                            ▼
┌────────────────────────────────────────────────────────┐
│                 9Router Local Proxy                    │
│             (http://localhost:20128/v1)                │
│                                                        │
│  • Receives model string: "kr/claude-sonnet-4.5"       │
│  • Resolves routing prefix "kr/"                       │
│  • Manages credentials, fallback tiers, & rate limits  │
└───────────────┬────────────────────────┬───────────────┘
                │                        │
                ▼                        ▼
     ┌────────────────────┐   ┌────────────────────┐
     │ Upstream Provider  │   │ Fallback Provider  │
     │   (e.g., Claude)   │   │   (e.g., OpenAI)   │
     └────────────────────┘   └────────────────────┘
```

### Connection Mechanics:
1. **The Double Prefix (`openai/<routing-prefix>/<model>`):**
   - **`openai/` (LiteLLM layer):** LiteLLM uses this prefix to activate its OpenAI-compatible HTTP client driver, then strips it.
   - **`<routing-prefix>/<model>` (9Router layer, e.g. `kr/claude-sonnet-4.5`):** Forwarded verbatim by LiteLLM to 9Router. 9Router matches the prefix `kr/` to dispatch to the designated upstream provider.
2. **Base URL:** Must point to `http://localhost:20128/v1`.
3. **Authentication:** Uses API keys provisioned in the 9Router web console (`http://localhost:20128/dashboard`).

---

## 4. Implementation Reference

### Dependencies
```bash
pip install google-adk "litellm>=1.84"
```

### Pattern A: Direct Python Definition
```python
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

NINEROUTER_BASE_URL = "http://localhost:20128/v1"
NINEROUTER_API_KEY = "sk-your-9router-key"

model = LiteLlm(
    model="openai/kr/claude-sonnet-4.5",
    api_base=NINEROUTER_BASE_URL,
    api_key=NINEROUTER_API_KEY,
)

root_agent = LlmAgent(
    name="ninerouter_agent",
    model=model,
    instruction="You are a helpful assistant.",
)
```

### Pattern B: Environment Variables (Production Recommended)
In shell or `.env`:
```bash
OPENAI_API_BASE=http://localhost:20128/v1
OPENAI_API_KEY=sk-your-9router-key
```
In Python:
```python
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

model = LiteLlm(model="openai/kr/claude-sonnet-4.5")
root_agent = LlmAgent(
    name="ninerouter_agent",
    model=model,
    instruction="You are a helpful assistant.",
)
```

---

## 5. Critical Gotchas & Troubleshooting

1. **Omitted `openai/` Prefix:**
   - Omitting `openai/` causes LiteLLM to interpret 9Router's routing prefix (e.g., `kr`) as an unrecognized provider name, raising a configuration error.
2. **Missing Trailing `/v1` in `api_base`:**
   - Setting `http://localhost:20128` results in HTTP `404 Not Found` because LiteLLM directly appends `/chat/completions`. Must be `http://localhost:20128/v1`.
3. **Tool/Function Calling in Fallback Tiers:**
   - If an ADK agent uses tool calling and 9Router triggers fallback to a secondary model, that secondary model **must** support OpenAI-style function calling. Otherwise, agent tool calls silently fail.
4. **Remote and Container Deployments:**
   - The setup works identically in Docker or remote networks; only the hostname/IP in `api_base` / `OPENAI_API_BASE` needs adjustment.

---

## 6. Related Pages
- **Entities:** [[entities/google_adk]], [[entities/9router]], [[entities/litellm]]
- **Concepts:** [[concepts/model_routing_proxies]], [[concepts/google_adk_artifact_storage]]
- **Next in Series:** [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]]
