---
title: "Complete Runnable Implementation: LanceDB Markdown RAG with Google ADK"
tags: [source, implementation, code, rag, lancedb, google-adk, markdown]
updated_at: 2026-12-15
sources:
  - wiki/sources/lancedb_adk_markdown_rag_implementation.md
  - lancedb_adk_markdown_rag.py
---

# Complete Runnable Implementation: LanceDB Markdown RAG with Google ADK

A self-contained, runnable Python implementation (`lancedb_adk_markdown_rag.py`) integrating [[entities/lancedb|LanceDB]] as an embedded hybrid vector engine with [[entities/google_adk|Google Agent Development Kit (ADK)]].

This implementation demonstrates the architectural pattern described in [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]] and serves as the reference code for the [[sources/lancedb_markdown_google_adk_guide|LanceDB Markdown Integration Guide for Google ADK]].

---

## 1. Overview & Architecture

The script implements an end-to-end technical documentation assistant that indexes Markdown files and answers user questions with strict grounding and file/section citations.

```
Markdown Files (.md)
   │
   ▼
[1. MarkdownProcessor]
   ├── YAML Frontmatter Extraction (python-frontmatter)
   ├── ATX Heading Breadcrumb Tracking (# -> ## -> ###)
   ├── Fenced Code Block Boundary Guarding
   └── Deterministic Chunk Hashing (SHA-256)
   │
   ▼
[2. LanceDB Schema & Storage]
   ├── LanceModel with Google Gemini Embeddings (text-embedding-004)
   ├── Idempotent Content-Hash Upserts (merge_insert)
   ├── Full-Text Search (Tantivy BM25 FTS Index)
   └── Hybrid Retrieval (ANN + BM25 via Reciprocal Rank Fusion / RRF)
   │
   ▼
[3. Google ADK Agent Tool Binding]
   ├── Typed Python Function (search_markdown_knowledge_base)
   ├── SQL Predicate Tag Filtering (array_contains)
   └── Strict Grounding Directives (LlmAgent)
   │
   ▼
[4. Execution & Maintenance]
   ├── InMemoryRunner Async Query Loop
   └── LanceDB Compaction & Snapshot Cleanup
```

---

## 2. Prerequisites & Setup

### 2.1 Installation

Install the required Python dependencies:

```bash
pip install google-adk lancedb python-frontmatter google-genai pyarrow
```

### 2.2 API Key Configuration

Set your Google Gemini API key (shared by both LanceDB's `google-gemini` embedder and Google ADK):

```bash
export GOOGLE_API_KEY="your-gemini-api-key"
```

*(Note: The script also accepts `GEMINI_API_KEY` and aliases it to `GOOGLE_API_KEY` automatically.)*

### 2.3 Running the Pipeline

```bash
python lancedb_adk_markdown_rag.py
```

---

## 3. Complete Source Code (`lancedb_adk_markdown_rag.py`)

```python
"""
Complete Runnable Example: LanceDB Markdown RAG with Google ADK
===============================================================

Demonstrates:
1. Frontmatter extraction & header-aware Markdown chunking (preserving code blocks & breadcrumbs)
2. Embedded LanceDB schema with Google Gemini embeddings (`text-embedding-004`)
3. Idempotent content-hash upserts (`merge_insert`) & hybrid search (ANN + FTS + RRF)
4. Typed Google ADK tool binding with SQL metadata tag filtering
5. Grounded `LlmAgent` executed via `InMemoryRunner`
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import frontmatter
import lancedb
from lancedb.embeddings import get_registry
from lancedb.pydantic import LanceModel, Vector
from lancedb.rerankers import RRFReranker

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types


# ---------------------------------------------------------------------------
# 1. Header-Aware Markdown Processor
# ---------------------------------------------------------------------------

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE_RE = re.compile(r"^(`{3,}|~{3,})")


@dataclass
class MarkdownChunk:
    chunk_id: str
    doc_id: str
    source_path: str
    title: str
    section_breadcrumb: str
    heading_level: int
    content: str
    tags: List[str]
    last_updated: float


class MarkdownProcessor:
    """Parses Markdown with YAML frontmatter and ATX header breadcrumb tracking."""

    def __init__(self, max_chunk_chars: int = 1500) -> None:
        self.max_chunk_chars = max_chunk_chars

    def process_file(self, file_path: Path, root_dir: Path) -> List[MarkdownChunk]:
        post = frontmatter.load(file_path)
        rel_path = file_path.relative_to(root_dir).as_posix()
        doc_id = hashlib.sha256(rel_path.encode("utf-8")).hexdigest()[:16]

        title = str(post.metadata.get("title") or file_path.stem.replace("_", " ").title())
        raw_tags = post.metadata.get("tags", [])
        tags = [str(t).strip().lower() for t in raw_tags] if isinstance(raw_tags, list) else []
        last_updated = file_path.stat().st_mtime

        sections = self._split_by_headings(post.content, root_title=title)
        chunks: List[MarkdownChunk] = []

        for breadcrumb, level, body in sections:
            cleaned = body.strip()
            if not cleaned:
                continue

            for idx, sub_body in enumerate(self._split_oversized_section(cleaned)):
                payload = f"[{breadcrumb}]\n{sub_body}"
                chunk_hash = hashlib.sha256(
                    f"{doc_id}|{breadcrumb}|{idx}|{sub_body}".encode("utf-8")
                ).hexdigest()

                chunks.append(
                    MarkdownChunk(
                        chunk_id=chunk_hash,
                        doc_id=doc_id,
                        source_path=rel_path,
                        title=title,
                        section_breadcrumb=breadcrumb,
                        heading_level=level,
                        content=payload,
                        tags=tags,
                        last_updated=last_updated,
                    )
                )
        return chunks

    def _split_by_headings(self, text: str, root_title: str) -> List[tuple[str, int, str]]:
        """Splits Markdown by ATX headings while ignoring '#' inside fenced code blocks."""
        lines = text.splitlines()
        heading_stack: List[tuple[int, str]] = []
        sections: List[tuple[str, int, str]] = []
        buffer: List[str] = []

        current_breadcrumb = root_title
        current_level = 0
        in_fence = False
        fence_marker = ""

        def flush() -> None:
            if buffer:
                sections.append((current_breadcrumb, current_level, "\n".join(buffer)))
                buffer.clear()

        for line in lines:
            fence_match = FENCE_RE.match(line.strip())
            if fence_match:
                marker = fence_match.group(1)[0]
                if not in_fence:
                    in_fence = True
                    fence_marker = marker
                elif marker == fence_marker:
                    in_fence = False
                    fence_marker = ""
                buffer.append(line)
                continue

            if not in_fence:
                heading_match = HEADING_RE.match(line)
                if heading_match:
                    flush()
                    level = len(heading_match.group(1))
                    heading_text = heading_match.group(2).strip()

                    while heading_stack and heading_stack[-1][0] >= level:
                        heading_stack.pop()
                    heading_stack.append((level, heading_text))

                    current_breadcrumb = " > ".join(h for _, h in heading_stack)
                    current_level = level
                    continue

            buffer.append(line)

        flush()
        return sections

    def _split_oversized_section(self, text: str) -> List[str]:
        """Splits large sections on blank-line boundaries without breaking fenced code blocks."""
        if len(text) <= self.max_chunk_chars:
            return [text]

        blocks: List[str] = []
        current: List[str] = []
        in_fence = False
        fence_marker = ""

        for line in text.splitlines():
            fence_match = FENCE_RE.match(line.strip())
            if fence_match:
                marker = fence_match.group(1)[0]
                if not in_fence:
                    in_fence = True
                    fence_marker = marker
                elif marker == fence_marker:
                    in_fence = False
                    fence_marker = ""
                current.append(line)
            elif not in_fence and not line.strip():
                if current:
                    blocks.append("\n".join(current))
                    current = []
            else:
                current.append(line)

        if current:
            blocks.append("\n".join(current))

        packed: List[str] = []
        acc: List[str] = []
        acc_len = 0

        for block in blocks:
            if acc and acc_len + len(block) + 2 > self.max_chunk_chars:
                packed.append("\n\n".join(acc))
                acc = [block]
                acc_len = len(block)
            else:
                acc.append(block)
                acc_len += len(block) + 2

        if acc:
            packed.append("\n\n".join(acc))

        return packed


# ---------------------------------------------------------------------------
# 2. LanceDB Schema, Ingestion & Hybrid Retriever
# ---------------------------------------------------------------------------

gemini_embedder = get_registry().get("google-gemini").create(name="models/text-embedding-004")


class MarkdownDocumentModel(LanceModel):
    chunk_id: str
    doc_id: str
    source_path: str
    title: str
    section_breadcrumb: str
    heading_level: int
    content: str = gemini_embedder.SourceField()
    vector: Vector(gemini_embedder.ndims()) = gemini_embedder.VectorField()
    tags: List[str]
    last_updated: float


class LanceDBMarkdownRetriever:
    """Manages ingestion, hybrid search (ANN + FTS + RRF), and table maintenance."""

    def __init__(self, db_path: str, table_name: str = "markdown_docs") -> None:
        self.db = lancedb.connect(db_path)
        self.table_name = table_name
        self.table = self._get_or_create_table()

    def _get_or_create_table(self):
        if self.table_name in self.db.table_names():
            return self.db.open_table(self.table_name)
        return self.db.create_table(self.table_name, schema=MarkdownDocumentModel)

    def ingest_directory(self, docs_dir: Path, max_chunk_chars: int = 1500) -> int:
        processor = MarkdownProcessor(max_chunk_chars=max_chunk_chars)
        records: List[dict] = []

        for md_file in sorted(docs_dir.rglob("*.md")):
            for chunk in processor.process_file(md_file, root_dir=docs_dir):
                records.append(
                    {
                        "chunk_id": chunk.chunk_id,
                        "doc_id": chunk.doc_id,
                        "source_path": chunk.source_path,
                        "title": chunk.title,
                        "section_breadcrumb": chunk.section_breadcrumb,
                        "heading_level": chunk.heading_level,
                        "content": chunk.content,
                        "tags": chunk.tags,
                        "last_updated": chunk.last_updated,
                    }
                )

        if not records:
            return 0

        # Idempotent upsert keyed on chunk_id
        (
            self.table.merge_insert("chunk_id")
            .when_matched_update_all()
            .when_not_matched_insert_all()
            .execute(records)
        )

        # Build / refresh Full-Text Search (BM25) index for hybrid retrieval
        self.table.create_fts_index("content", replace=True)

        # Optional: For collections > 5,000 chunks, also build an IVF-PQ vector index:
        # self.table.create_index(metric="cosine", num_partitions=256, num_sub_vectors=96)

        return len(records)

    def search(self, query: str, tag: Optional[str] = None, limit: int = 4) -> str:
        """Executes hybrid vector + BM25 search with Reciprocal Rank Fusion (RRF)."""
        builder = (
            self.table.search(query, query_type="hybrid")
            .rerank(reranker=RRFReranker())
        )

        if tag:
            safe_tag = tag.strip().lower().replace("'", "''")
            builder = builder.where(f"array_contains(tags, '{safe_tag}')", prefilter=True)

        rows = builder.limit(limit).to_list()
        if not rows:
            return "No matching documentation sections found."

        formatted: List[str] = []
        for idx, row in enumerate(rows, start=1):
            score = row.get("_relevance_score", row.get("_score", 0.0))
            tags_str = ", ".join(row.get("tags", [])) or "none"
            formatted.append(
                f"### Result {idx} (Relevance: {score:.4f})\n"
                f"- **Source:** `{row['source_path']}`\n"
                f"- **Section:** `{row['section_breadcrumb']}`\n"
                f"- **Tags:** {tags_str}\n\n"
                f"{row['content']}"
            )
        return "\n\n---\n\n".join(formatted)

    def maintain(self) -> None:
        """Compacts small Parquet fragments and removes obsolete table versions."""
        self.table.compact_files()
        self.table.cleanup_old_versions()


# ---------------------------------------------------------------------------
# 3. Google ADK Agent Factory
# ---------------------------------------------------------------------------

def build_rag_agent(retriever: LanceDBMarkdownRetriever, model: str = "gemini-2.5-flash") -> LlmAgent:
    """Wraps the LanceDB retriever as a typed ADK tool and attaches it to an LlmAgent."""

    def search_markdown_knowledge_base(
        query: str,
        tag: Optional[str] = None,
        limit: int = 4,
    ) -> str:
        """Searches technical Markdown documentation using hybrid vector and BM25 search.

        Args:
            query: Natural-language question or exact error code / keyword to search for.
            tag: Optional lowercase frontmatter tag to filter results (e.g. 'architecture', 'runbook').
            limit: Maximum number of documentation chunks to return (default 4).

        Returns:
            Formatted Markdown excerpts with source file paths, section breadcrumbs, and scores.
        """
        return retriever.search(query=query, tag=tag, limit=limit)

    instruction = """You are a strict, grounded Technical Documentation Assistant backed by a LanceDB Markdown knowledge base.

Follow these operational rules without exception:
1. Search Before Answering: Always call `search_markdown_knowledge_base` before answering any technical question.
2. Strict Grounding: Base your answer ONLY on the retrieved excerpts. If the knowledge base does not contain the answer, respond: "I could not find this information in the indexed Markdown documentation."
3. Mandatory Citations: Cite every factual claim using the exact source path and section breadcrumb (e.g., `docs/architecture.md` > `Platform Architecture > Storage Engine`).
4. Code Preservation: Preserve CLI commands, flags, error codes, and code snippets verbatim.
5. Iterative Refinement: If the first search returns weak or irrelevant matches, reformulate the query or retry without/with a tag filter."""

    return LlmAgent(
        name="markdown_rag_assistant",
        model=model,
        description="Answers technical questions grounded in Markdown documentation stored in LanceDB.",
        instruction=instruction,
        tools=[search_markdown_knowledge_base],
    )


# ---------------------------------------------------------------------------
# 4. Self-Contained Demo Pipeline
# ---------------------------------------------------------------------------

SAMPLE_DOCS = {
    "docs/architecture.md": """---
title: Platform Architecture
tags: [architecture, storage, lancedb]
---

# Platform Architecture

## Ingestion Subsystem

Documents are parsed using header-aware chunking so that YAML frontmatter and section breadcrumbs are preserved across splits.

### Storage Engine

Our retrieval layer uses embedded **LanceDB** backed by Apache Arrow and the Lance columnar format.
Zero-copy disk-to-memory reads eliminate external vector database network hops during agent tool calls.

- **Embedding Model:** `models/text-embedding-004` (768 dimensions)
- **Hybrid Retrieval:** ANN cosine similarity fused with BM25 Full-Text Search via Reciprocal Rank Fusion (RRF)
""",
    "docs/runbook.md": """---
title: Operations Runbook
tags: [runbook, troubleshooting, tls]
---

# Operations Runbook

## Common Error Codes

### ERR_TLS_104: Upstream Certificate Verification Failed

Occurs when the internal proxy cannot validate the TLS chain of an upstream model gateway.

**Resolution:**
1. Refresh the CA bundle on the worker host:
```bash
sudo update-ca-certificates --fresh
systemctl restart adk-worker.service
```
2. Verify connectivity against port `20128` using `curl -v https://gateway.internal:20128/health`.

## Routine Maintenance

Run weekly compaction against the LanceDB table using `table.compact_files()` followed by `table.cleanup_old_versions()` to reclaim disk space.
""",
}


async def run_query(runner: InMemoryRunner, user_id: str, session_id: str, prompt: str) -> None:
    print(f"\n{'=' * 72}\nUSER: {prompt}\n{'-' * 72}")
    content = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=content,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            answer = "".join(part.text for part in event.content.parts if part.text)
            print(f"AGENT:\n{answer}")


async def main() -> None:
    if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
        raise EnvironmentError(
            "Please set GOOGLE_API_KEY (used by both LanceDB's google-gemini embedder and Google ADK)."
        )

    if not os.getenv("GOOGLE_API_KEY") and os.getenv("GEMINI_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

    tmp_dir = Path(tempfile.mkdtemp(prefix="lancedb_adk_rag_"))
    try:
        docs_dir = tmp_dir / "repo"
        db_dir = tmp_dir / "lancedb_store"

        # 1. Write sample Markdown repository
        for rel_path, body in SAMPLE_DOCS.items():
            target = docs_dir / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body.strip() + "\n", encoding="utf-8")

        # 2. Ingest into embedded LanceDB
        retriever = LanceDBMarkdownRetriever(db_path=str(db_dir))
        t0 = time.perf_counter()
        count = retriever.ingest_directory(docs_dir)
        print(f"Ingested {count} Markdown chunks into LanceDB in {time.perf_counter() - t0:.2f}s")

        # 3. Build Google ADK agent and InMemoryRunner
        agent = build_rag_agent(retriever=retriever)
        app_name = "lancedb_markdown_rag_demo"
        user_id = "demo_user"
        runner = InMemoryRunner(agent=agent, app_name=app_name)
        session = await runner.session_service.create_session(
            app_name=app_name,
            user_id=user_id,
        )

        # 4. Run semantic, exact-keyword, and ungrounded test queries
        await run_query(
            runner, user_id, session.id,
            "How does our storage engine work and what embedding model does it use?",
        )
        await run_query(
            runner, user_id, session.id,
            "How do I fix ERR_TLS_104? Give me the exact commands.",
        )
        await run_query(
            runner, user_id, session.id,
            "What is our Kubernetes autoscaling policy for Redis clusters?",
        )

        # 5. Demonstrate storage maintenance
        retriever.maintain()
        print("\nCompleted LanceDB compaction and version cleanup.")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 4. Production Adaptation Notes

When deploying this implementation into production environments, consider the following adaptations:

1. **Persistent Storage & Remote Object Stores:**
   - In the demo, `tempfile.mkdtemp` is used. For persistent deployments, replace `docs_dir` with your production documentation root (e.g., `Path("/opt/docs")`) and `db_dir` with a local disk path (e.g., `Path("./lancedb_data")`) or cloud object storage URI (e.g., `gs://my-adk-rag-bucket/lancedb` or `s3://my-adk-rag-bucket/lancedb`).
2. **Google ADK CLI Integration (`adk web` / `adk run`):**
   - For standard Google ADK project packaging, expose the agent as `root_agent` inside an agent package's `agent.py`:
     ```python
     # agent.py
     from pathlib import Path
     from .lancedb_adk_markdown_rag import LanceDBMarkdownRetriever, build_rag_agent

     retriever = LanceDBMarkdownRetriever(db_path="./lancedb_data")
     root_agent = build_rag_agent(retriever)
     ```
3. **Vector Indexing for Large Collections:**
   - For repositories with more than 5,000–10,000 chunks, build an Inverted File with Product Quantization (IVF-PQ) index after ingestion:
     ```python
     retriever.table.create_index(metric="cosine", num_partitions=256, num_sub_vectors=96)
     ```
4. **Third-Party Model Proxying (LiteLLM / 9Router):**
   - If using non-Gemini models via [[entities/litellm|LiteLLM]] or [[entities/9router|9Router]], wrap the model using `google.adk.models.lite_llm.LiteLlm` and pass it to `build_rag_agent(retriever, model=my_lite_llm_model)`. Note that LanceDB's `google-gemini` embedding registry still calls Gemini's embedding endpoint unless swapped with another LanceDB registry provider (e.g., HuggingFace, OpenAI, or Ollama).

---

## 5. Related Pages

- **Entities:** [[entities/lancedb|LanceDB]], [[entities/google_adk|Google Agent Development Kit (ADK)]]
- **Concepts:** [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]]
- **Sources:** [[sources/lancedb_markdown_google_adk_guide|LanceDB Markdown Integration Guide for Google ADK]]
