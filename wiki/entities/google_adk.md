---
title: Google Agent Development Kit (ADK)
tags: [entity, framework, google-adk, agents]
updated_at: 2026-12-19
sources:
  - wiki/sources/9router_google_adk_integration.md
  - wiki/sources/lancedb_markdown_google_adk_guide.md
  - wiki/sources/google_adk_fileservice_report.md
  - wiki/sources/lancedb_adk_markdown_rag_implementation.md
  - wiki/sources/adk-media-tools-9router-endpoints.md
  - wiki/sources/generate_images_with_9router.md
---

# Google Agent Development Kit (ADK)

**Google ADK** (Agent Development Kit) is Google's agentic framework for developing, orchestrating, and evaluating multi-agent workflows. It provides abstractions for agents, tools, memory, multi-agent hierarchies, binary artifact storage, and web-based developer interfaces (`adk web`).

## Architecture & Core Modules

While Google ADK natively integrates with Google Gemini models, it also provides flexibility to integrate with external LLM backends and pluggable storage backends:

- **`google.adk.agents.LlmAgent`**: Primary agent abstraction that coordinates prompts, instructions, tools, and model invocations.
- **`google.adk.models.lite_llm.LiteLlm`**: Built-in wrapper bridging Google ADK with [[entities/litellm|LiteLLM]]. This wrapper enables ADK agents to invoke non-Google upstream models and third-party endpoints.
- **`google.adk.runners.InMemoryRunner` / `Runner`**: Development and execution runner for dispatching prompts, orchestrating sessions, and wiring up artifact services (`InMemoryArtifactService`, `FileArtifactService`, `GcsArtifactService`).
- **`google.adk.sessions.SessionService`**: Session state management layer across multi-turn interactions.
- **`google.adk.artifacts.BaseArtifactService`**: Storage service abstraction for binary files, charts, media, and multi-modal tool outputs.
- **`google.adk.tools.load_artifacts_tool.LoadArtifactsTool`**: Tool enabling models to retrieve stored binary or textual artifacts back into prompt context.

## Artifact & File Storage Subsystem

Google ADK cleanly separates conversational context state (`SessionState`) from heavy file and binary storage (`BaseArtifactService`). This design avoids polluting LLM context windows with binary payloads or long text blobs:

- **Storage Backends:**
  - `FileArtifactService` (`google.adk.artifacts.file_artifact_service`): Hierarchical local disk storage.
  - `InMemoryArtifactService`: Volatile in-memory store for unit testing.
  - `GcsArtifactService`: Enterprise Google Cloud Storage backend supporting pre-signed URLs.
- **Namespaces & Scoping:**
  - *Session-Scoped:* Default scoping bound to `(app_name, user_id, session_id)`.
  - *User-Scoped (`user:` Prefix):* Prefixing filenames with `user:` (e.g. `user:settings.json`) automatically persists files across sessions for `(app_name, user_id)`.
- **Append-Only Versioning:** Artifact writes automatically auto-increment versions (`1`, `2`, `3`...). Queries default to retrieving the latest version while retaining access to historical revisions.
- **Tool Context Integration:** Agents and tools interact with storage asynchronously via `ToolContext` (`await tool_context.save_artifact(...)` and `await tool_context.load_artifact(...)`).

See [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]] for details and code examples, [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]] for multi-modal generation and transcription tools, and [[sources/generate_images_with_9router|Generating Images with 9Router]] for text-to-image quick starts.

## Retrieval-Augmented Generation (RAG) & Tools

Google ADK promotes a clean Pythonic tool interface: any typed Python function with detailed docstrings can be registered as an agent tool. In RAG implementations, this pattern enables agents to query internal knowledge repositories directly:

- **Embedded Vector Retrieval:** Integrating embedded vector stores such as [[entities/lancedb|LanceDB]] eliminates external database network hops and keeps agent tool latency minimal during iterative reasoning loops.
- **Hierarchical Markdown Ingestion:** Using breadcrumb-aware chunkers preserves section taxonomy (`doc.md > Heading > Subheading`) in retrieved payloads.
- **Grounding & Citation Directives:** Combining tool definitions with strict system instructions enforces source verification, file citations, and prevents model hallucinations.

See [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]] for detailed implementation architecture and patterns, and [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]] for a runnable single-file script (`lancedb_adk_markdown_rag.py`).

## Third-Party & Custom Proxy Routing

Because Google ADK does not ship with a dedicated generic OpenAI endpoint adapter, developers use the `LiteLlm` wrapper to interface with local or remote [[concepts/model_routing_proxies|Model Routing & LLM Proxies]]:

- **Double-Prefix Pattern**: Requires prefixing model names with `openai/` so LiteLLM activates its OpenAI-compatible driver.
- **Proxy Compatibility**: Seamlessly routes calls to proxies such as [[entities/9router|9Router]] via standard `api_base` and `api_key` parameters or `OPENAI_API_BASE` / `OPENAI_API_KEY` environment variables.

### Example Instantiation

```python
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

## Point ADK to an OpenAI-compatible proxy (e.g., 9Router)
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
4. **Context Protection via Artifacts:** Pass heavy media, plots, and datasets between agent tools as artifact references instead of encoding Base64 blobs into prompt context turns.

## Related Pages
- **Entities:** [[entities/9router|9Router]], [[entities/lancedb|LanceDB]], [[entities/litellm|LiteLLM]]
- **Concepts:** [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]], [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]], [[concepts/model_routing_proxies|Model Routing & LLM Proxies in Agent Frameworks]]
- **Syntheses:** [[syntheses/google_adk_production_architecture|Production Agent Architecture with Google ADK: Model Routing, In-Process Vector RAG, and Artifact Storage]]
- **Sources:** [[sources/google_adk_fileservice_report|Google ADK FileService & Artifact Storage Technical Report]], [[sources/9router_google_adk_integration|Calling Models Through 9Router with Google ADK]], [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]], [[sources/generate_images_with_9router|Generating Images with 9Router]], [[sources/lancedb_markdown_google_adk_guide|LanceDB Markdown Integration Guide for Google ADK]], [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]]
