---
title: LanceDB
tags: [entity, database, vector-search, lancedb, embedded]
updated_at: 2026-12-15
sources:
  - wiki/sources/lancedb_markdown_google_adk_guide.md
  - wiki/sources/lancedb_adk_markdown_rag_implementation.md
---

# LanceDB

**LanceDB** is an open-source, serverless, developer-friendly vector database built on top of the **Lance** columnar data format and Apache Arrow. Written in Rust, LanceDB is designed for high-performance vector retrieval, multi-modal search, and embedded agentic workflows.

---

## 1. Core Architectural Characteristics

- **In-Process / Serverless Execution:** LanceDB can run embedded directly inside the agent host process (Python or Node.js) or mount remote object storage (Google Cloud Storage, Amazon S3, Azure Blob) without dedicated database servers, VPC peering, or external connection pooling overhead.
- **Zero-Copy Disk-to-Memory:** Utilizing Apache Arrow, queries bypass serialization/deserialization penalties, returning Arrow record batches or NumPy arrays directly into process memory.
- **Native Hybrid Search:** Unifies Approximate Nearest Neighbor (ANN) vector search with Tantivy-powered BM25 Full-Text Search (FTS) in a single query interface, supporting Reciprocal Rank Fusion (RRF).
- **Secondary Indexing:** Provides **IVF-PQ** (Inverted File with Product Quantization) and Cosine/L2/Dot vector indexing for large collections (thousands to millions of records), alongside scalar filtering indices.
- **Schema & Pydantic Integration:** First-class schema modeling via `lancedb.pydantic.LanceModel`, supporting automated embeddings via native registry integrations.
- **ACID Append-Only Storage:** Uses an append-only snapshot architecture supporting versioning, zero-downtime compaction (`compact_files`), snapshot pruning (`cleanup_old_versions`), and upserts via `merge_insert`.

---

## 2. Integration with Model Registries

LanceDB provides an automatic Embedding Function API (`lancedb.embeddings.get_registry()`). Developers can declare embedding fields directly on Pydantic schemas:

```python
import lancedb
from lancedb.pydantic import LanceModel, Vector
from lancedb.embeddings import get_registry

## Native Google Gemini embedding integration
gemini_embedder = (
    get_registry()
    .get("google-gemini")
    .create(name="text-embedding-004", dim=768)
)

class DocumentRecord(LanceModel):
    chunk_id: str
    content: str = gemini_embedder.SourceField()
    vector: Vector(768) = gemini_embedder.VectorField()
    tags: list[str]
```

When records are written, LanceDB computes embeddings automatically; during `.search("query")`, it embeds the query string transparently.

---

## 3. Role in Agent Architectures

In multi-agent systems such as [[entities/google_adk|Google Agent Development Kit (ADK)]], latency is critical because agents repeatedly invoke tools in reasoning loops. LanceDB minimizes query latency by avoiding external network round-trips:
- Serves as an embedded knowledge store for local documentation, runbooks, and codebase indexes.
- Encapsulated within ADK tool functions to provide semantic and keyword retrieval with strict source citations.
- A fully working, runnable reference implementation of this setup is documented in [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]].

---

## 4. Related Pages

- **Entities:** [[entities/google_adk|Google Agent Development Kit (ADK)]]
- **Concepts:** [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]]
- **Sources:** [[sources/lancedb_markdown_google_adk_guide|LanceDB Markdown Integration Guide for Google ADK]], [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]]
