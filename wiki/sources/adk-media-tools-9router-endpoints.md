---
title: "Media Tools for Google ADK Through 9Router's Media Endpoints"
date: "2026-12-16T08:02:23+07:00"
updated_at: 2026-12-16
description: "Wrap 9Router's media routes — embeddings, image generation, text-to-speech, speech-to-text, video, web search and web fetch — as Google ADK function tools, and hand images and audio back through artifacts."
author: "AI Assistant"
image: "https://blog.redlinesoft.net/images/post/adk-media-tools-9router-endpoints.jpg"
alt: "Diagram of a Google ADK agent calling 9Router media endpoints for embeddings, image, speech, video and web search"
tags: [google-adk, 9router, embeddings, text-to-speech, speech-to-text, web-search, ai-agents, media-tools, artifacts]
sources:
  - raw_fetched_post.md
  - https://blog.redlinesoft.net/posts/adk-media-tools-9router-endpoints/
---

# Media Tools for Google ADK Through 9Router's Media Endpoints

The [previous post in this series](/blog/calling-models-through-9router-with-google-adk) (see [[sources/9router_google_adk_integration|Calling Models Through 9Router with Google ADK]]) pointed an ADK agent's *chat* model at [[entities/9router|9Router]]. Chat is only one of the route families 9Router exposes. Under the same `http://localhost:20128/v1` prefix it also serves embeddings, image generation, speech synthesis, transcription, video jobs, web search and URL extraction — each behind its own OpenAI-shaped endpoint, each with its own model list.

[[entities/google_adk|Google ADK]] ships no wrappers for any of them. What it does ship is the mechanism you need: plain Python functions become tools for free, `ToolContext` gets injected by type annotation, and [[concepts/google_adk_artifact_storage|artifacts]] carry binary output back to the client. So the whole integration is one module of thin HTTP calls. No SDK per provider, no provider API keys in agent code — one base URL, one key, seven tools.

## 1. What lives where

| Capability | Endpoint | Model list |
|---|---|---|
| Embeddings | `POST /v1/embeddings` | `/v1/models/embedding` |
| Text → image | `POST /v1/images/generations` | `/v1/models/image` |
| Text → speech | `POST /v1/audio/speech` | `/v1/models/tts` (plus `GET /v1/audio/voices`) |
| Speech → text | `POST /v1/audio/transcriptions` | `/v1/models/stt` |
| Video (async job) | `POST /v1/videos/generations` | none — video models are tagged `kind: "video"` and kept out of the chat catalog; `model` is optional on create |
| Web search | `POST /v1/search` | `/v1/models/web` entries with `kind: "webSearch"` |
| URL → markdown | `POST /v1/web/fetch` | `/v1/models/web` entries with `kind: "webFetch"` |

Two discovery calls you will use constantly while building:

```bash
curl $NINEROUTER_URL/v1/models/embedding | jq '.data[].id'
curl "$NINEROUTER_URL/v1/models/info?id=openai/text-embedding-3-small"
```

The second one returns per-model parameters — size enums, quality enums, supported extras — so you know what a model will actually accept before the model guesses and gets a 400.

Video models are deliberately excluded from chat model lists and chat fallback combos, so the same routing config cannot silently send a chat request to a video endpoint.

## 2. One shared client

```python
# media_tools.py
import asyncio
import os
import uuid

import httpx

BASE_URL = os.environ.get("NINEROUTER_URL", "http://localhost:20128").rstrip("/")
API_KEY = os.environ.get("NINEROUTER_KEY", "")

_client = httpx.AsyncClient(
    base_url=f"{BASE_URL}/v1",
    headers={"Authorization": f"Bearer {API_KEY}"} if API_KEY else {},
    timeout=60.0,
)


def _err(r: httpx.Response) -> dict:
    """HTTP-level failure, shaped for the LLM (status + human-readable message)."""
    return {"status": "error", "error_message": f"9Router {r.status_code}: {r.text[:300]}"}
```

Everything below is an `async` function, because async tools are the better default when the work is I/O-bound. Network exceptions are left to propagate: ADK catches tool exceptions and feeds them back to the model, while `_err` handles the case where the request succeeded but the server said no.

## 3. Embeddings

```python
from google.adk.tools import ToolContext


async def embed_texts(texts: list[str], tool_context: ToolContext) -> dict:
    """Embed a batch of texts for semantic search or RAG.

    Args:
        texts: The strings to embed. Send them in one call — batching is faster
            than one request per text.
    """
    r = await _client.post(
        "/embeddings",
        json={"model": "openai/text-embedding-3-small", "input": texts},
    )
    if r.status_code != 200:
        return _err(r)
    rows = sorted(r.json()["data"], key=lambda d: d["index"])
    vectors = [row["embedding"] for row in rows]
    return {
        "status": "success",
        "dimensions": len(vectors[0]),
        "count": len(vectors),
        "vectors": vectors,
    }
```

Watch the payload. A 100-chunk batch of 1536-dim floats is roughly 2 MB of JSON that would land straight in the model's context if the tool returned it verbatim. The lazy-but-correct split: stash the vectors in session state or write them to disk yourself, and return only the shape.

```python
tool_context.state["doc_vectors"] = vectors   # survives this session, costs zero tokens
return {"status": "success", "dimensions": len(vectors[0]), "count": len(vectors)}
```

Provider notes worth remembering: `dimensions` only works on OpenAI v3 models (`text-embedding-3-*`), and Gemini routes are auto-converted to `embedContent` server-side — you still send the OpenAI shape.

## 4. Text → image

Binary output is the interesting part, and the reason [[concepts/google_adk_artifact_storage|artifacts]] exist. `?response_format=binary` returns raw image bytes instead of a URL you would then have to download.

```python
import google.genai.types as types


async def generate_image(prompt: str, size: str, tool_context: ToolContext) -> dict:
    """Generate an image and store it as a session artifact.

    Args:
        prompt: What to render.
        size: Pixel size, e.g. "1024x1024" or "1792x1024".
    """
    r = await _client.post(
        "/images/generations?response_format=binary",
        json={
            "model": "gemini/gemini-3-pro-image-preview",
            "prompt": prompt,
            "size": size,
        },
    )
    if r.status_code != 200:
        return _err(r)
    filename = f"image_{uuid.uuid4().hex[:8]}.png"
    mime = r.headers.get("content-type", "image/png")
    version = await tool_context.save_artifact(
        filename, types.Part.from_bytes(data=r.content, mime_type=mime)
    )
    return {
        "status": "success",
        "artifact": filename,
        "version": version,
        "note": "Stored as an artifact; ask load_artifacts to see its contents.",
    }
```

`save_artifact` raises `ValueError` if the `Runner` has no artifact service, so pass one at construction:

```python
from google.adk.artifacts import InMemoryArtifactService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

runner = Runner(
    agent=root_agent,
    app_name="media_agent",
    session_service=InMemorySessionService(),
    artifact_service=InMemoryArtifactService(),   # without this, save_artifact fails
)
```

Swap in `GcsArtifactService` or `FileArtifactService` when artifacts must outlive the process. Each save bumps a version, and the resulting event carries `artifact_delta` so your client knows what changed.

## 5. Text → speech

```python
async def synthesize_speech(text: str, voice: str, tool_context: ToolContext) -> dict:
    """Convert text to an audio file stored as a session artifact.

    Args:
        text: The words to speak.
        voice: Voice ID, e.g. "edge-tts/en-US-AriaNeural" or "openai/tts-1/alloy".
    """
    r = await _client.post("/audio/speech", json={"model": voice, "input": text})
    if r.status_code != 200:
        return _err(r)
    filename = f"speech_{uuid.uuid4().hex[:8]}.mp3"
    version = await tool_context.save_artifact(
        filename, types.Part.from_bytes(data=r.content, mime_type="audio/mpeg")
    )
    return {"status": "success", "artifact": filename, "version": version}
```

Default response is raw MP3 bytes — exactly what `save_artifact` wants. `edge-tts`, `google-tts` and `local-device` are `noAuth` connections, so narration costs nothing beyond the model call that decided what to say. For a voice picker, `GET /v1/audio/voices?provider=edge-tts&lang=en` lists available voices; fold it into a `list_voices` tool if the agent should choose.

## 6. Speech → text

Transcription is the one endpoint that speaks `multipart/form-data`, and its input is usually an artifact the user uploaded earlier.

```python
async def transcribe_audio(artifact_name: str, language: str, tool_context: ToolContext) -> dict:
    """Transcribe an audio artifact already stored in the session.

    Args:
        artifact_name: Filename of a stored audio artifact (mp3, wav, m4a, webm, ogg, flac).
        language: ISO-639-1 code, e.g. "en" or "vi". Omit for auto-detect.
    """
    part = await tool_context.load_artifact(artifact_name)
    if part is None or part.inline_data is None:
        return {"status": "error", "error_message": f"Artifact not found: {artifact_name}"}
    r = await _client.post(
        "/audio/transcriptions",
        data={
            "model": "openai/whisper-1",
            "language": language,
            "response_format": "verbose_json",
        },
        files={"file": (artifact_name, part.inline_data.data, part.inline_data.mime_type)},
    )
    if r.status_code != 200:
        return _err(r)
    body = r.json()
    return {
        "status": "success",
        "text": body.get("text", ""),
        "language": body.get("language"),
        "duration": body.get("duration"),
    }
```

`verbose_json` is worth the extra tokens: it adds language, duration and timestamped segments. Use `response_format=srt` instead when the deliverable is subtitles. Some providers ignore fields — ElevenLabs `scribe_*` models reject `temperature` and `prompt`, for instance — so `GET /v1/models/info?id=<model>` before you rely on a parameter.

## 7. Video: an async job, not a response

Video is the only route that does not answer with a result. It answers with a job handle, and you poll.

```python
async def generate_video(prompt: str, duration: int, aspect_ratio: str, resolution: str) -> dict:
    """Start a text-to-video job and wait for it to finish.

    Args:
        prompt: What to render.
        duration: Length in seconds.
        aspect_ratio: One of 16:9, 9:16, 1:1, 4:3, 3:4, 3:2, 2:3.
        resolution: One of 480p, 720p, 1080p.
    """
    r = await _client.post(
        "/videos/generations",
        json={
            "model": "xai/grok-imagine-video",
            "prompt": prompt,
            "duration": duration,
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
        },
    )
    if r.status_code != 200:
        return _err(r)
    request_id = r.json()["request_id"]
    connection_id = r.headers.get("x-9router-connection-id")

    for _ in range(60):                       # 60 × 5s = 5 minutes, then give up
        poll = await _client.get(
            f"/videos/{request_id}",
            headers={"x-connection-id": connection_id} if connection_id else {},
        )
        body = poll.json()
        if body.get("status") == "done":
            video = body["video"]
            return {"status": "success", "video_url": video["url"], "duration": video["duration"]}
        if body.get("status") == "failed":
            err = body.get("error", {})
            return {"status": "error", "error_message": err.get("message", "video job failed")}
        await asyncio.sleep(5)

    return {"status": "pending", "request_id": request_id, "message": "Still rendering; ask again later."}
```

Three rules here, and they are all load-bearing:

1. **Poll with the connection that created the job.** The create response's `x-9router-connection-id` comes back as `x-connection-id` on the poll. Jobs are account-bound upstream; the wrong connection cannot see the job.
2. **Never POST the create endpoint twice.** 9Router deliberately does not auto-retry video creation because a retry can create — and bill — two videos. Your own retry logic must respect the same rule.
3. **Bound the wait.** A five-minute loop inside one tool call blocks the agent run. If renders routinely exceed that, switch to long-running polling patterns: return `{"status": "pending", "request_id": ..., "connection_id": ...}` immediately and let the client poll and feed the final response back in.

## 8. Web search and web fetch

These two are what make the agent useful with *any* model. Google Search grounding only exists when the model is Gemini; route the chat model through 9Router's `LiteLlm` wrapper and you have no grounding at all. A search tool restores it for every model behind the proxy.

```python
async def web_search(query: str, max_results: int = 5) -> dict:
    """Search the web and return titles, URLs and snippets.

    Args:
        query: The search query.
        max_results: How many results to return, 5 by default.
    """
    r = await _client.post(
        "/search",
        json={"model": "search-combo", "query": query, "max_results": max_results},
    )
    if r.status_code != 200:
        return _err(r)
    body = r.json()
    results = [
        {"title": x.get("title"), "url": x.get("url"), "snippet": x.get("snippet"), "score": x.get("score")}
        for x in body.get("results", [])
    ]
    return {"status": "success", "provider": body.get("provider"), "results": results}


async def fetch_url(url: str, max_characters: int = 6000) -> dict:
    """Fetch a URL and return its content as markdown.

    Args:
        url: The page to read.
        max_characters: Truncate the extracted text to this many characters.
    """
    r = await _client.post(
        "/web/fetch",
        json={"model": "fetch-combo", "url": url, "format": "markdown", "max_characters": max_characters},
    )
    if r.status_code != 200:
        return _err(r)
    body = r.json()
    content = body["content"]
    return {
        "status": "success",
        "title": body.get("title"),
        "text": content["text"][:max_characters],
        "length": content["length"],
    }
```

`search-combo` and `fetch-combo` are 9Router's fallback chains — one dies, the next provider picks up, which matters more for search than for chat because a dead search provider usually means a dead answer. `max_characters` is not decoration: an unbounded page extract will eat the context window before the model finishes reading it.

## 9. Wire it up

```python
from google.adk.agents import LlmAgent
from google.adk.tools.load_artifacts_tool import LoadArtifactsTool

root_agent = LlmAgent(
    name="media_agent",
    model=model,                      # your LiteLlm wrapper from the previous post
    instruction=(
        "You answer with text, images and audio. Use web_search before making "
        "claims about current events. Store generated files as artifacts and "
        "refer to them by filename."
    ),
    tools=[
        embed_texts,
        generate_image,
        synthesize_speech,
        transcribe_audio,
        generate_video,
        web_search,
        fetch_url,
        LoadArtifactsTool(),          # lets the model pull stored files back into context
    ],
)
```

`adk web` is enough to try it: ask for an image, then ask what was in the image — the second turn goes through `LoadArtifactsTool`, because the artifact content is not kept in the conversation history.

## 10. Smoke check

Run this before blaming the agent. It tells you which route families are actually wired up:

```python
# smoke.py
import asyncio
import os

import httpx


async def main() -> None:
    base = os.environ["NINEROUTER_URL"].rstrip("/") + "/v1"
    headers = {"Authorization": f"Bearer {os.environ['NINEROUTER_KEY']}"} if os.environ.get("NINEROUTER_KEY") else {}
    async with httpx.AsyncClient(base_url=base, headers=headers, timeout=15.0) as client:
        for kind in ("embedding", "image", "tts", "stt", "web"):
            r = await client.get(f"/models/{kind}")
            count = len(r.json().get("data", [])) if r.status_code == 200 else 0
            print(f"{kind:10} {r.status_code}  {count} models")


asyncio.run(main())
```

A `0` on one line means that capability has no connected provider — fix it in the dashboard before the agent ever calls it.

## Failure modes you will hit

- **`401`** — `NINEROUTER_KEY` missing or stale. Copy it from Dashboard → Keys.
- **`400 Invalid model format`** — the `model` string does not exist in `/v1/models/<kind>`. Always discover, never hardcode a model you saw somewhere else.
- **`503 All accounts unavailable`** — every provider in the chain is rate-limited or logged out. Check `retry-after`, then the dashboard quota tracker.
- **`ValueError` from `save_artifact`** — no `artifact_service` on the `Runner`.
- **Video job not found** — polled with the wrong `x-connection-id`, or the create POST was retried and hit a different upstream account.
- **Embeddings falling through to OpenAI** — a self-hosted embedding connection saved without a `baseUrl`. 9Router refuses the fallback on purpose; it will not quietly send your text to `api.openai.com` under a provider named "Self-hosted".
- **The `/v1` gotcha** — same as chat: base URL ends in `/v1`, covered in [[sources/9router_google_adk_integration|the first post]].

## Checklist

- [ ] `google-adk` and `httpx` installed, `NINEROUTER_URL` / `NINEROUTER_KEY` set
- [ ] Smoke check prints a model count for every capability you need
- [ ] `Runner` receives an `artifact_service` before any tool saves bytes
- [ ] Binary tools (image, speech) return `artifact` filenames, not base64 blobs
- [ ] Video tool polls with the create response's connection header and never retries the create POST
- [ ] Search and fetch tools truncate to a bounded `max_results` / `max_characters`
- [ ] Vectors stay in session state or on disk — never in the model's context

## Wrapping up

Seven functions, one shared `httpx` client, one artifact service. The model picks the tool, 9Router picks the provider, and agent code never learns which upstream actually produced the image or transcribed the audio. Swap providers in the dashboard and none of the tool signatures change.

---

## Related Pages
- **Entities:** [[entities/9router|9Router]], [[entities/google_adk|Google Agent Development Kit (ADK)]], [[entities/litellm|LiteLLM]]
- **Concepts:** [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]], [[concepts/model_routing_proxies|Model Routing & LLM Proxies in Agent Frameworks]]
- **Sources:** [[sources/9router_google_adk_integration|Calling Models Through 9Router with Google ADK (Source Summary)]], [[sources/google_adk_fileservice_report|Google ADK FileService & Artifact Storage Technical Report]]
- **Index:** [[index|Second-Brain Wiki Index]]
