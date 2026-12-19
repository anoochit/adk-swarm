# How-To: Deploy ADK Agent Swarm with Docker

The repository includes a multi-stage [Dockerfile](../../Dockerfile), [.dockerignore](../../.dockerignore), [docker-compose.yaml](../../docker-compose.yaml), and [Caddyfile](../../Caddyfile) designed for universal deployment on a local machine, VPS, or managed container platform.

---

## 1. Quick Start (Default SQLite + Local Filesystem Stack)

1. Copy `.env.example` to `.env` and set `GEMINI_API_KEY` (and optionally `SERPER_API_KEY`):

```bash
cp .env.example .env
```

2. Build and start the container:

```bash
docker compose up -d --build
```

3. Verify the container is healthy and serving the `swarm` app:

```bash
docker compose ps
curl http://localhost:8000/list-apps
```

What is persisted automatically:
- **Sessions, memory & artifacts**: Stored in the named Docker volume `adk_data` mounted at `/app/.adk`.
- **Dynamically spawned agents**: `./swarm/config` is bind-mounted at `/app/swarm/config` so `spawn_agent(..., persist=True)` writes directly to `swarm/config/swarm_config.yaml` on the host.

> ⚠️ **The second-brain wiki is not mounted by default.** `wiki/` is baked into the image at build time (default root `/app/wiki`, overridable via `SWARM_WIKI_DIR`), so `wiki_write` / `wiki_lint` changes are lost on `docker compose up -d --build`. To persist it, add a bind mount next to the other volumes in `docker-compose.yaml`:
>
> ```yaml
>     volumes:
>       - adk_data:/app/.adk
>       - ./swarm/config:/app/swarm/config
>       - ./wiki:/app/wiki        # persist the second-brain wiki
> ```

---

## 2. Enable PostgreSQL 17 for Sessions (`--profile postgres`)

For multi-worker or production deployments backed by PostgreSQL (`DatabaseSessionService`):

1. Add the PostgreSQL settings to `.env`:

```env
POSTGRES_USER=adk
POSTGRES_PASSWORD=change-me-strong-password
POSTGRES_DB=adk_swarm
SESSION_SERVICE_URI=postgresql+asyncpg://adk:change-me-strong-password@postgres:5432/adk_swarm
```

2. Start with the `postgres` profile:

```bash
docker compose --profile postgres up -d
```

> **Note**: The Docker image pre-installs the `postgres` extra (`sqlalchemy[asyncio]` + `asyncpg`), so no rebuild is required. ADK's memory service continues using SQLite (`/app/.adk/memory.db`) since `google-adk` does not ship a PostgreSQL memory backend.

---

## 3. Enable HTTPS & Reverse Proxy on a VPS (`--profile proxy`)

The `proxy` profile launches **Caddy 2** with [Caddyfile](../../Caddyfile), which disables response buffering (`flush_interval -1`) so ADK's `/run_sse` endpoint streams tokens cleanly.

1. Point your DNS A/AAAA record to your server and set `DOMAIN` in `.env`:

```env
DOMAIN=swarm.example.com
ALLOWED_ORIGINS=https://swarm.example.com
```

2. Start with the `proxy` profile:

```bash
docker compose --profile proxy up -d
```

Caddy automatically provisions and renews Let's Encrypt TLS certificates on ports `80` and `443`.

---

## 4. Enable OpenTelemetry Tracing with Jaeger (`--profile observability`)

ADK includes OpenTelemetry instrumentation. Start Jaeger alongside the swarm to inspect traces at [http://localhost:16686](http://localhost:16686):

```bash
docker compose --profile observability up -d
```

To launch **all** companion services together (`postgres` + `caddy` + `jaeger`):

```bash
docker compose --profile full up -d
```

---

## 5. Deploying the Image to Cloud Run / Fly.io / Kubernetes

Because `Dockerfile` reads `${PORT:-8000}` and uses a non-root user (`adk`) with a built-in `/list-apps` healthcheck, you can build and push the same image to any container platform:

```bash
docker build -t ghcr.io/<your-user>/adk-swarm:latest .
docker push ghcr.io/<your-user>/adk-swarm:latest
```

Set `GEMINI_API_KEY` (and optionally `SESSION_SERVICE_URI` for Cloud SQL / managed Postgres and `ARTIFACT_SERVICE_URI=gs://<your-bucket>` for GCS) as platform environment variables / secrets.
