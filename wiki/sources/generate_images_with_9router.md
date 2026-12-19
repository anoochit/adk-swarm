---
title: Generating Images with 9Router
tags: [9router, google-adk, image-generation, python, curl, guide]
updated_at: 2026-12-19
sources:
  - https://blog.redlinesoft.net/posts/generating-images-with-9router/
---

# Generating Images with 9Router: Technical Guide

To generate an image using **9Router**, you can make a standard POST request to its OpenAI-compatible image endpoint:

* **Endpoint:** `POST /v1/images/generations`
* **Base URL:** `http://localhost:20128/v1` (always ensure the `/v1` suffix is appended)
* **Headers:** `Authorization: Bearer <NINEROUTER_KEY>` (if configured)

This comprehensive, step-by-step technical guide covers model discovery, direct HTTP cURL requests, Python client implementations, and wrapping the image endpoint inside a [[entities/google_adk|Google Agent Development Kit (ADK)]] tool with artifact storage.

---

### Quick Start Examples

#### 1. Discover Active Image Models
Before sending requests, list what models your [[entities/9router|9Router]] has available:
```bash
curl http://localhost:20128/v1/models/image
```

#### 2. Generate and Download Directly (cURL Binary Mode)
By adding `?response_format=binary` to your query, 9Router will return raw image bytes directly instead of a temporary hosting URL. You can stream this straight into a file:
```bash
curl -X POST "http://localhost:20128/v1/images/generations?response_format=binary" \
     -H "Content-Type: application/json" \
     -H "Authorization: Bearer your_ninerouter_key" \
     -d '{
       "model": "gemini/gemini-3-pro-image-preview",
       "prompt": "A cute watercolor kitten playing with yarn",
       "size": "1024x1024"
     }' \
     --output kitten.png
```

#### 3. Standard Python Implementation (`httpx`)
If you are writing a simple Python integration, you can request binary formats and write the bytes to disk asynchronously:

```python
import os
import asyncio
import httpx

async def generate_image(prompt: str, filename: str = "output.png"):
    base_url = os.environ.get("NINEROUTER_URL", "http://localhost:20128").rstrip("/")
    api_key = os.environ.get("NINEROUTER_KEY", "")
    
    async with httpx.AsyncClient(
        base_url=f"{base_url}/v1",
        headers={"Authorization": f"Bearer {api_key}"} if api_key else {}
    ) as client:
        payload = {
            "model": "gemini/gemini-3-pro-image-preview",
            "prompt": prompt,
            "size": "1024x1024"
        }
        
        # Request raw binary bytes
        response = await client.post("/images/generations?response_format=binary", json=payload)
        
        if response.status_code == 200:
            with open(filename, "wb") as f:
                f.write(response.content)
            print(f"Saved image to {filename}!")
        else:
            print(f"Error {response.status_code}: {response.text}")

asyncio.run(generate_image("A majestic red panda wearing a chef hat"))
```

---

### Google Agent Development Kit (ADK) Integration
When integrating this with [[entities/google_adk|Google ADK]], you can wrap the generation route into an async agent tool. Instead of passing large binary chunks (such as base64-encoded strings) back to the LLM context, use Google ADK's `ToolContext` and the built-in artifact service to save the image.

#### ADK Image Tool Implementation
```python
import os
import uuid
import httpx
import google.genai.types as types
from google.adk.tools import ToolContext

# Setup base client
BASE_URL = os.environ.get("NINEROUTER_URL", "http://localhost:20128").rstrip("/")
API_KEY = os.environ.get("NINEROUTER_KEY", "")

_client = httpx.AsyncClient(
    base_url=f"{BASE_URL}/v1",
    headers={"Authorization": f"Bearer {API_KEY}"} if API_KEY else {},
    timeout=60.0,
)

async def generate_image_tool(prompt: str, size: str, tool_context: ToolContext) -> dict:
    """Generate an image using 9Router and store it as a session artifact.

    Args:
        prompt: Detailed prompt describing the image to render.
        size: Dimension of the image, e.g., "1024x1024" or "1792x1024".
    """
    # Use 9Router's raw binary mode to download the image directly
    r = await _client.post(
        "/images/generations?response_format=binary",
        json={
            "model": "gemini/gemini-3-pro-image-preview",
            "prompt": prompt,
            "size": size,
        },
    )
    if r.status_code != 200:
        return {"status": "error", "error_message": f"9Router error 9Router {r.status_code}: {r.text[:300]}"}
        
    filename = f"image_{uuid.uuid4().hex[:8]}.png"
    mime = r.headers.get("content-type", "image/png")
    
    # Persist the binary data to ADK Artifact Storage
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

For the complete suite of media tools, full setup instructions, and smoke checks, see [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]].

---

### Important Gotchas to Keep in Mind
* **The `/v1` Gotcha:** Your base URL must end in `/v1`. If you point your client only to `http://localhost:20128`, 9Router will return a `404 Not Found`.
* **ADK `save_artifact` Requirement:** If you are wrapping this endpoint inside a Google ADK Tool, ensure your agent's `Runner` is initialized with an artifact service (e.g., `InMemoryArtifactService()`). If missing, calling `tool_context.save_artifact` will throw a `ValueError`. See [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]] for details.

---

## Related Pages
- **Entities:** [[entities/9router|9Router]], [[entities/google_adk|Google Agent Development Kit (ADK)]]
- **Concepts:** [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]], [[concepts/model_routing_proxies|Model Routing & LLM Proxies in Agent Frameworks]]
- **Sources:** [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]], [[sources/9router_google_adk_integration|Calling Models Through 9Router with Google ADK (Source Summary)]]
- **Index:** [[index|Second-Brain Wiki Index]]
