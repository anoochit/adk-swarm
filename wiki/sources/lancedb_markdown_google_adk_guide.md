---
title: "Production Guide: Integrating LanceDB with Markdown Documents in Google ADK"
tags: [source, guide, rag, lancedb, google-adk, markdown]
updated_at: 2026-12-15
sources:
  - https://blog.redlinesoft.net/posts/lancedb-markdown-google-adk-guide/
---

# Production Guide: Integrating LanceDB with Markdown Documents in Google ADK

Technical summary and breakdown of the guide `lancedb_markdown_google_adk_guide.md`, detailing the architectural blueprint, data ingestion pipeline, tool integration, and production deployment of a Markdown-based RAG agent using [[entities/google_adk|Google Agent Development Kit (ADK)]] and [[entities/lancedb|LanceDB]].

*(For the complete, standalone runnable code, see [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]].)*

---

## 1. Executive Summary & Overview

The guide establishes an end-to-end implementation for building a technical documentation assistant. Rather than relying on traditional external vector databases (Pinecone, Milvus, Qdrant) that introduce infrastructure complexity and network latency into agent loops, the architecture leverages LanceDB's in-process, zero-copy Apache Arrow database.

Key architectural benefits highlighted:
- **Serverless / In-Process Execution:** Database engine resides within the agent worker process or mounts direct object storage (GCS, S3, Azure Blob).
- **Zero-Copy Disk-to-Memory:** Apache Arrow format eliminates serialization bottlenecks.
- **Unified Hybrid Search:** Combines ANN vector search with Tantivy BM25 Full-Text Search.
- **Structural Integrity:** Retains document hierarchy, breadcrumbs, and YAML frontmatter.

---

## 2. Document Processing Pipeline (`markdown_processor.py`)

Technical repositories contain rich structural markers that flat token splitters destroy. The guide implements a `MarkdownProcessor` class featuring:
- **Frontmatter Extraction:** Uses `python-frontmatter` to extract document-level metadata (tags, author, version, title).
- **Header-Aware Chunking:** Parses ATX headings (`#` through `######`), maintaining a dynamic breadcrumb stack (e.g. `Architecture > Ingestion > Chunking`).
- **Contextual Prepending:** Section breadcrumbs are attached to each chunk payload so isolated retrieval preserves context.
- **Paragraph Subdivision:** Oversized sections exceeding `max_chunk_size` are split on paragraph boundaries without breaking code blocks.
- **Deterministic Chunk IDs:** Generates SHA-256 hashes based on document ID, breadcrumbs, and content snippets.

---

## 3. Database Schema & Indexing (`db_schema.py` & `ingest.py`)

LanceDB's Pydantic schema layer (`LanceModel`) defines table structure and automated vector generation:

- **Gemini Embeddings Registry:** Uses `lancedb.embeddings.get_registry().get("google-gemini")` configured for `text-embedding-004` (768 dimensions).
- **Model Definition:**
  ```python
  class MarkdownDocumentModel(LanceModel):
      chunk_id: str
      doc_id: str
      source_path: str
      title: str
      section_breadcrumb: str
      heading_level: int
      content: str = gemini_embedder.SourceField()
      vector: Vector(768) = gemini_embedder.VectorField()
      tags: List[str]
      last_updated: float
  ```
- **FTS BM25 Index:** Created via `table.create_fts_index("content", replace=True)`.
- **Vector Index (IVF-PQ):** Configured with cosine distance, 256 partitions, and 96 sub-vectors for collections exceeding 5,000–10,000 chunks.

---

## 4. Google ADK Tool Implementation (`tools.py`)

The retrieval interface wraps LanceDB within a standard Python function suitable for Google ADK tool binding:

- **`LanceDBMarkdownRetriever`:** Maintains the database connection, executes hybrid search queries (`query_type="hybrid"`), and filters metadata using SQL syntax (`where("array_contains(tags, '...')")`).
- **Formatted Citation Payloads:** Returns clean Markdown format with score, source file path, heading breadcrumbs, tags, and formatted code blocks.
- **`search_markdown_knowledge_base`:** Exposed function decorated with thorough docstrings and type annotations for ADK schema extraction and Gemini function calling.

---

## 5. Agent Setup & Grounding Instructions (`agent.py`)

The agent is instantiated using Google ADK's `LlmAgent`:

- **Model Selection:** `gemini-2.0-flash` or `gemini-2.5-pro`.
- **System Instruction Directives:**
  1. *Search Before Answering:* Compulsory tool invocation for all technical queries.
  2. *Strict Grounding:* Strict refusal to answer or fabricate when context is absent.
  3. *Mandatory Citations:* Inclusion of document paths and breadcrumbs (`docs/storage.md > "Storage Layer"`).
  4. *Code Preservation:* Literal retention of commands, flags, and syntax blocks.
  5. *Iterative Refinement:* Reformulating queries if initial scores are low.

---

## 6. Runnable Pipeline (`run_agent_pipeline.py`)

The guide provides a self-contained demonstration script that:
1. Generates temporary mock documentation (`architecture.md` and `runbook.md`).
2. Chunks and ingests documents into a local LanceDB table with FTS indexing.
3. Instantiates `DocSearchTool` and wraps it into an ADK `LlmAgent`.
4. Executes test queries using `google.adk.runners.InMemoryRunner` across architecture and operational runbook scenarios.
5. Performs clean tear-down of temporary test directories.

The complete, unabridged single-file implementation matching this pipeline is documented at [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]].

---

## 7. Production Optimizations & Best Practices

1. **Reranking:** Direct support for Reciprocal Rank Fusion (RRF) via `table.search().rerank(normalize="score")`, with optional Gemini Flash cross-encoder reranking.
2. **Incremental Updates:** Uses `table.merge_insert("chunk_id").when_matched_update_all().when_not_matched_insert_all()` to update documents based on content hashes.
3. **Table Maintenance:** Routine calls to `table.compact_files()` and `table.cleanup_old_versions()` to maintain append-only Parquet storage efficiency.
4. **Session State:** Retaining previously retrieved chunk IDs in ADK's `SessionService` to avoid duplicate tool calls across multi-turn user sessions.

---

## 8. Related Pages

- **Entities:** [[entities/lancedb|LanceDB]], [[entities/google_adk|Google Agent Development Kit (ADK)]]
- **Concepts:** [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]]
- **Sources:** [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]]
