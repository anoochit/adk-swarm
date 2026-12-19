---
title: "Production Agent Architecture with Google ADK: Model Routing, In-Process Vector RAG, and Artifact Storage"
tags: [synthesis, google-adk, architecture, model-routing, lancedb, rag, artifact-storage]
updated_at: 2026-12-19
sources:
  - wiki/sources/9router_google_adk_integration.md
  - wiki/sources/google_adk_fileservice_report.md
  - wiki/sources/lancedb_markdown_google_adk_guide.md
  - wiki/sources/lancedb_adk_markdown_rag_implementation.md
---

# Production Agent Architecture with Google ADK: Model Routing, In-Process Vector RAG, and Artifact Storage

## 1. Executive Summary

Building enterprise-grade autonomous agents with [[entities/google_adk|Google Agent Development Kit (ADK)]] requires solving three distinct architectural challenges:
1. **Inference & Model Governance (Inference Plane):** Decoupling agent definitions from proprietary provider SDKs, enabling resilient multi-model routing and automated fallback tiers using [[entities/litellm|LiteLLM]] and [[entities/9router|9Router]].
2. **Contextual Knowledge Retrieval (Knowledge Plane):** Delivering sub-millisecond, grounded documentation retrieval without external vector database network hops using embedded [[entities/lancedb|LanceDB]] and header-aware Markdown parsing.
3. **Context Window Protection & Data Payload Management (State & Artifact Plane):** Preventing prompt token inflation by strictly separating conversational state (`SessionState`) from heavy binary and unstructured file payloads via [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]].

This synthesis unifies these patterns into a coherent reference architecture for production agent systems.

---

## 2. Integrated System Blueprint

```
                          ┌───────────────────────────┐
                          │   Client / UI / Runner    │
                          │   (CLI / Web / Runner)    │
                          └─────────────┬─────────────┘
                                        │
                                        ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        Google Agent Development Kit (ADK) Runtime                      │
│                                                                                        │
│  ┌──────────────────────────────────────────────────────────────────────────────────┐  │
│  │                               LlmAgent Execution Loop                            │  │
│  │                                                                                  │  │
│  │   Thought ───► Action (Tool Invocation) ───► Observation ───► Final Response    │  │
│  └─────────┬──────────────────────┬──────────────────────────────────┬──────────────┘  │
│            │                      │                                  │                 │
│            ▼                      ▼                                  ▼                 │
│   ┌────────────────┐   ┌──────────────────────┐           ┌────────────────────┐       │
│   │ SessionService │   │   ADK ToolContext    │           │  ADK Tool Binding  │       │
│   │ (SessionState) │   │ (BaseArtifactService)│           │(Markdown Retriever)│       │
│   └────────┬───────┘   └──────────┬───────────┘           └─────────┬──────────┘       │
└────────────┼──────────────────────┼─────────────────────────────────┼──────────────────┘
             │                      │                                 │
             ▼                      ▼                                 ▼
   ┌──────────────────┐   ┌───────────────────┐             ┌────────────────────┐
   │ Conversation     │   │ Artifact Storage  │             │  LanceDB (Embedded)│
   │ Turn Memory &    │   │ • FileArtifactSvc │             │ • Apache Arrow     │
   │ State Variables  │   │ • GcsArtifactSvc  │             │ • IVF-PQ + BM25    │
   │ (In-Prompt JSON) │   │ (Out-of-Band Part)│             │ • Zero-Copy Memory │
   └──────────────────┘   └───────────────────┘             └────────────────────┘
                                    │
                                    ▼ (Model Inference via LiteLlm)
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                   Inference Plane (LiteLLM Adapter + 9Router Proxy)                    │
│                                                                                        │
│   google.adk.models.lite_llm.LiteLlm                                                   │
│   └── model: "openai/kr/claude-sonnet-4.5"                                             │
│       ├── Prefix 1: "openai/" ──► LiteLLM selects OpenAI driver                        │
│       └── Prefix 2: "kr/"     ──► Forwarded to 9Router for provider dispatch           │
│                                                                                        │
│   9Router Proxy (http://localhost:20128/v1)                                            │
│   ├── Primary Tier: Anthropic Claude 3.5 / 4.5 Sonnet                                  │
│   ├── Fallback Tier 1: OpenAI GPT-4o                                                   │
│   └── Fallback Tier 2: Local Ollama / vLLM Cluster                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Subsystem Comparison & Decision Matrix

To ensure system reliability and low latency, developers must deploy each data and execution primitive according to its design invariants:

| Architectural Plane | Technology Component | Primary Data Payload | Prompt Visibility | Lifecycle & Scope | Access Pattern |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Inference Plane** | [[entities/litellm]] + [[entities/9router]] | Formatted Chat Messages & Tool Definitions | Full Prompt Window | Ephemeral HTTP connection per turn | Synchronous / Streaming HTTP POST |
| **Knowledge Retrieval** | [[entities/lancedb]] Embedded Table | Vector Embeddings + Chunked Markdown Sections | Filtered Excerpts (Top-K) | Persistent database on local disk or cloud bucket | Asynchronous ADK Tool (`search_markdown_knowledge_base`) |
| **Session State** | `SessionService` (`SessionState`) | JSON primitives, flags, dialogue history | Injected into prompt turns | Bound to active session | Memory / SQL session store |
| **Artifact Storage** | `BaseArtifactService` (`FileArtifactService` / `GcsArtifactService`) | Binary blobs (PNG, CSV, PDF, media, raw logs) | Excluded from prompt; referenced by filename/URI | Session-scoped or User-scoped (`user:` prefix) | `ToolContext.save_artifact` / `load_artifact` |

---

## 4. Deep-Dive: Architectural Interactions & Invariants

### 4.1 Inference Decoupling via Double-Prefixing
Because Google ADK's native model engine is centered on Google Gemini, integrating non-Gemini models or local proxies requires [[concepts/model_routing_proxies|Model Routing & LLM Proxies]].
- **The Protocol:** ADK's `LiteLlm` class converts ADK internal messages into OpenAI-compatible payload structures.
- **Double-Prefix Invariant:** The model string must follow `openai/<routing-prefix>/<model_name>`. LiteLLM consumes and strips `openai/`, sending `<routing-prefix>/<model_name>` to 9Router. 9Router uses `<routing-prefix>/` to select the upstream credential account.
- **Tool Calling Parity:** Every model in 9Router's fallback chain must support OpenAI-compatible function calling schemas. A failover to a model without function calling causes silent tool execution failure.

### 4.2 In-Process Hybrid RAG over Technical Markdown
Iterative agent workflows execute multiple tool iterations per user query. Offloading vector search to remote database clusters adds network round-trips that multiply agent latency.
- **Embedded Zero-Copy:** [[entities/lancedb|LanceDB]] runs inside the worker process, querying local disk or remote object storage directly into Apache Arrow memory without serialization overhead.
- **Structural Chunking:** Technical documents are parsed with `MarkdownProcessor` to preserve ATX header breadcrumbs (e.g. `Architecture > Ingestion > LanceDB`). Breadcrumbs are prepended to chunk content, guaranteeing that retrieved snippets carry hierarchical context.
- **Hybrid Fusion (RRF):** Queries combine IVF-PQ vector search (via Gemini `text-embedding-004`) and BM25 Full-Text Search (via Tantivy) through Reciprocal Rank Fusion, resolving both semantic queries and exact token lookups (e.g. error codes like `ERR_TLS_104`).
- **Grounding Directives:** The `LlmAgent` is configured with strict instructions requiring tool search before answering, verbatim citation of source paths and breadcrumbs, and explicit refusal if context is missing.

### 4.3 Context Protection via Artifact Storage
Injecting generated artifacts (such as data analysis CSVs or Matplotlib charts) directly into prompt turns inflates token costs and degrades reasoning quality.
- **State vs. Artifact Segregation:** Structured data and conversation state reside in `SessionState`. Heavy outputs are encapsulated as `google.genai.types.Part` (`types.Blob`) and stored via `BaseArtifactService`.
- **ToolContext Asynchrony:** Tools write artifacts via `await tool_context.save_artifact(filename, part)` and return only metadata (filename, version, MIME type) to the LLM.
- **Append-Only Revisions:** Repeated saves to the same filename auto-increment versions (`1`, `2`, `3`...). `load_artifact` returns the latest version by default while preserving historical revisions.
- **Cross-Session Scoping:** Files prefixed with `user:` (e.g., `user:preferences.json`) persist across distinct session IDs for that user.

---

## 5. End-to-End Production Lifecycle & Maintenance

A resilient Google ADK deployment requires continuous operational hygiene:

1. **LanceDB Compaction & Cleanup:** Periodic execution of `table.compact_files()` and `table.cleanup_old_versions()` prevents Parquet file fragmentation and reclaims disk space.
2. **Deterministic Upserts:** Ingesting modified Markdown files uses content-hash checking (`SHA-256`) and LanceDB's `table.merge_insert("chunk_id")` to avoid redundant vector re-indexing.
3. **Endpoint Normalization:** Always specify `/v1` in `api_base` (e.g., `http://localhost:20128/v1`) to prevent 404 routing errors when LiteLLM appends `/chat/completions`.
4. **Storage Backend Migration:** Developing locally against `FileArtifactService` translates seamlessly to production cloud deployments by swapping to `GcsArtifactService` without modifying agent tool logic.

---

## 6. Related Pages

- **Entities:**
  - [[entities/google_adk|Google Agent Development Kit (ADK)]]
  - [[entities/9router|9Router]]
  - [[entities/lancedb|LanceDB]]
  - [[entities/litellm|LiteLLM]]
- **Concepts:**
  - [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]]
  - [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]]
  - [[concepts/model_routing_proxies|Model Routing & LLM Proxies in Agent Frameworks]]
- **Sources & Implementations:**
  - [[sources/9router_google_adk_integration|Calling Models Through 9Router with Google ADK (Source Summary)]]
  - [[sources/google_adk_fileservice_report|Google ADK FileService & Artifact Storage Technical Report]]
  - [[sources/lancedb_markdown_google_adk_guide|LanceDB Markdown Integration Guide for Google ADK]]
  - [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]]
