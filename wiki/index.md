# Second-Brain Wiki Index

Master catalog of all knowledge pages in the swarm's second brain.

## Entities
- [[entities/9router|9Router]] — Local LLM proxy service with prefix-based model dispatch, fallback tiers, OpenAI compatibility, and multi-modal media route endpoints
- [[entities/google_adk|Google Agent Development Kit (ADK)]] — Agentic framework featuring multi-agent orchestration, tools, binary artifact storage, and LiteLLM model integration
- [[entities/lancedb|LanceDB]] — Embedded, serverless vector database built in Rust on Apache Arrow for high-performance agent RAG
- [[entities/litellm|LiteLLM]] — Multi-provider LLM interface library powering Google ADK's `LiteLlm` adapter

## Concepts
- [[concepts/google_adk_artifact_storage|Google ADK FileService & Artifact Storage Architecture]] — System architecture, scoping, versioning, and ToolContext integration for file and binary artifact storage in Google ADK
- [[concepts/lancedb_adk_rag|LanceDB Markdown RAG in Google ADK]] — Architectural pattern for low-latency, header-aware Markdown RAG using embedded LanceDB and Google ADK
- [[concepts/model_routing_proxies|Model Routing & LLM Proxies in Agent Frameworks]] — Architectural pattern for decoupling agent frameworks from LLM providers via proxy layers, double-prefixing, and fallback tiers

## Sources
- [[sources/9router_google_adk_integration|Calling Models Through 9Router with Google ADK (Source Summary)]] — Technical summary and integration guide on bridging Google ADK agents to 9Router via LiteLLM
- [[sources/adk-media-tools-9router-endpoints|Media Tools for Google ADK Through 9Router's Media Endpoints]] — Implementation guide on wrapping 9Router media endpoints (embeddings, text-to-image, speech synthesis, audio transcription, video, web search, web fetch) as Google ADK function tools using session artifacts
- [[sources/alldocube_iplay_70_max_pro_specs_report|Alldocube iPlay 70 Max Pro Specifications Report]] — Specifications report for the Alldocube iPlay 70 Max Pro 13-inch Android tablet, detailing its hardware, display, connectivity, and AI readiness
- [[sources/barnaby_and_the_lost_star|Barnaby and the Lost Star Walkthrough]] — Summary and full text of the verified five-chapter children's storybook designed with precise word-count constraints
- [[sources/generate_images_with_9router|Generating Images with 9Router]] — Step-by-step guide for discovery, cURL, Python scripting, and Google ADK tool integration for image generation on 9Router
- [[sources/google_adk_fileservice_report|Google ADK FileService & Artifact Storage Technical Report]] — Technical summary and implementation guide for FileArtifactService, GcsArtifactService, and ToolContext artifact operations in Google ADK
- [[sources/lancedb_adk_markdown_rag_implementation|LanceDB Markdown RAG Complete Runnable Implementation]] — Complete runnable Python implementation (lancedb_adk_markdown_rag.py) with header-aware chunking, hybrid search, and ADK agent grounding
- [[sources/lancedb_markdown_google_adk_guide|LanceDB Markdown Integration Guide for Google ADK]] — Production guide on building header-aware Markdown RAG agents with LanceDB and Google ADK
- [[sources/librarian_walkthrough|Wiki Maintenance Audit and Librarian Walkthrough]] — Documentation of the complete wiki maintenance audit, file decommissionings, and schema alignment
- [[sources/weather_nakhon_ratchasima|Weather Forecast for Nakhon Ratchasima]] — Weather observation and 3-day forecast for Nakhon Ratchasima, Thailand

## Syntheses
- [[syntheses/google_adk_production_architecture|Production Agent Architecture with Google ADK: Model Routing, In-Process Vector RAG, and Artifact Storage]] — Integrated architectural blueprint, comparative decision matrix, and production guidelines combining 9Router model routing, LanceDB hybrid Markdown RAG, and FileService artifact storage in Google ADK
