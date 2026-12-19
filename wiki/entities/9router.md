---
title: 9Router
tags: [entity, proxy, llm-routing, tool, media-endpoints]
updated_at: 2026-12-19
sources:
  - wiki/sources/9router_google_adk_integration.md
  - wiki/sources/adk-media-tools-9router-endpoints.md
  - wiki/sources/generate_images_with_9router.md
  - https://github.com/decolua/9router
---

# 9Router

**9Router** is an open-source local proxy service designed to sit between client applications or agent frameworks and multiple upstream Large Language Model (LLM) and multi-modal media providers (such as Anthropic Claude, OpenAI GPT, Google Gemini, xAI, ElevenLabs, Edge TTS, and web providers).

- **Repository:** [decolua/9router](https://github.com/decolua/9router)
- **Default Endpoint:** `http://localhost:20128/v1`
- **Dashboard UI:** `http://localhost:20128/dashboard`

## Core Capabilities

1. **Unified OpenAI-Compatible API:** Exposes standard endpoints (such as `/v1/chat/completions`), allowing any OpenAI-compatible client or agent framework to interact with multiple providers.
2. **Multi-Route Media Families:** Beyond chat completions, 9Router provides OpenAI-shaped routes for:
   - **Embeddings:** `POST /v1/embeddings` (catalog at `/v1/models/embedding`)
   - **Text → Image:** `POST /v1/images/generations` (catalog at `/v1/models/image`) (see [[sources/generate_images_with_9router|Generating Images with 9Router]])
   - **Text → Speech (TTS):** `POST /v1/audio/speech` (catalog at `/v1/models/tts`, voices at `GET /v1/audio/voices`)
   - **Speech → Text (STT):** `POST /v1/audio/transcriptions` (catalog at `/v1/models/stt`)
   - **Async Video Jobs:** `POST /v1/videos/generations` and polling at `GET /v1/videos/{request_id}`
   - **Web Search:** `POST /v1/search` (combos such as `search-combo`)
   - **URL → Markdown Fetch:** `POST /v1/web/fetch` (combos such as `fetch-combo`)
3. **Prefix-Based Model Dispatch:** Routes requests based on model name prefixes (e.g., `kr/claude-sonnet-4.5` routes through an Anthropic upstream credential, while `oc/gpt-4o` routes through OpenAI).
4. **Automated Fallback Tiers:** Supports configurable fallback paths across models and upstream providers in case of rate limits, downtime, or quota depletion (e.g. `search-combo`, `fetch-combo`).
5. **Centralized Key & Quota Management:** Consolidates third-party API credentials in the local proxy service rather than dispersing them across client apps and agents.
6. **Model Discovery & Parameter Introspection:** Provides `/v1/models/<kind>` and `/v1/models/info?id=<model>` for inspecting model dimensions, quality enums, and supported parameters.

## Integration with Agent Frameworks

9Router can be integrated into frameworks like [[entities/google_adk|Google Agent Development Kit (ADK)]] via [[entities/litellm|LiteLLM]] (`google.adk.models.lite_llm.LiteLlm`) for chat, and via standard async HTTP functions (`httpx.AsyncClient`) wrapped as ADK tools for media routes.

### Double-Prefix Requirement (Chat)
When invoked via LiteLLM:
- Format: `openai/<routing-prefix>/<model>` (e.g., `openai/kr/claude-sonnet-4.5`).
- The leading `openai/` tells LiteLLM to use its OpenAI client and is stripped.
- The remainder (`kr/claude-sonnet-4.5`) reaches 9Router, which resolves the `kr/` routing prefix.

### Media Tool Integration with Google ADK
For media routes, ADK agents define Python `async` functions with `ToolContext` injection. Binary outputs (images, MP3 audio) are written directly to ADK's `InMemoryArtifactService`, `FileArtifactService`, or `GcsArtifactService` using `tool_context.save_artifact()`. See [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]] for complete code and patterns, and [[sources/generate_images_with_9router|Generating Images with 9Router]] for focused step-by-step cURL, Python, and ADK integration quick starts.

### Gotchas & Operational Considerations
- **Function Calling in Fallbacks:** When using tool calling with agents, all models in 9Router's configured fallback chain must support OpenAI-compatible function calling to prevent silent execution failures upon failover.
- **Base URL Suffix:** The client `api_base` must explicitly point to `http://localhost:20128/v1` (with the `/v1` suffix).
- **Video Polling Headers:** Async video generation requires polling with the upstream `x-connection-id` captured from the create response header `x-9router-connection-id`.

## Related Pages
- **Entities:** [[entities/google_adk]], [[entities/litellm]]
- **Concepts:** [[concepts/model_routing_proxies]], [[concepts/google_adk_artifact_storage]]
- **Sources:** [[sources/9router_google_adk_integration]], [[sources/adk-media-tools-9router-endpoints]], [[sources/generate_images_with_9router]]
