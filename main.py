"""FastAPI server wrapping the ADK Agent Swarm via Google ADK's get_fast_api_app."""

import json
import os
from pathlib import Path
import re

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from google.adk.cli.fast_api import get_fast_api_app
from google.adk.events import Event, EventActions
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from pydantic import BaseModel
import uvicorn
import yaml

# Load environment variables from the project root .env file
load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent
AGENT_DIR = str(PROJECT_ROOT)

# Local persistence directory (.adk/ is gitignored)
DATA_DIR = PROJECT_ROOT / ".adk"
ARTIFACTS_DIR = DATA_DIR / "artifacts"
DATA_DIR.mkdir(parents=True, exist_ok=True)
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


def _sqlite_uri(db_path: Path) -> str:
    """Build a cross-platform sqlite:/// URI for ADK's SQLite services."""
    return f"sqlite:///{db_path.resolve().as_posix()}"


# Session & memory services backed by SQLite; artifacts backed by local filesystem
SESSION_SERVICE_URI = os.environ.get(
    "SESSION_SERVICE_URI",
    _sqlite_uri(DATA_DIR / "sessions.db"),
)
MEMORY_SERVICE_URI = os.environ.get(
    "MEMORY_SERVICE_URI",
    _sqlite_uri(DATA_DIR / "memory.db"),
)
ARTIFACT_SERVICE_URI = os.environ.get(
    "ARTIFACT_SERVICE_URI",
    ARTIFACTS_DIR.resolve().as_uri(),
)

# CORS: allow localhost by default (overridable via comma-separated ALLOWED_ORIGINS)
DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost",
    "http://localhost:3000",
    "http://localhost:8000",
    "http://localhost:8080",
    "http://127.0.0.1",
    "http://127.0.0.1:8000",
]
_env_origins = os.environ.get("ALLOWED_ORIGINS")
ALLOWED_ORIGINS = (
    [origin.strip() for origin in _env_origins.split(",") if origin.strip()]
    if _env_origins
    else DEFAULT_ALLOWED_ORIGINS
)

SERVE_WEB_INTERFACE = os.environ.get("SERVE_WEB_INTERFACE", "true").lower() in {
    "1",
    "true",
    "yes",
}
ENABLE_DASHBOARD = os.environ.get("ENABLE_DASHBOARD", "true").lower() in {
    "1",
    "true",
    "yes",
}

app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    session_service_uri=SESSION_SERVICE_URI,
    memory_service_uri=MEMORY_SERVICE_URI,
    artifact_service_uri=ARTIFACT_SERVICE_URI,
    allow_origins=ALLOWED_ORIGINS,
    web=SERVE_WEB_INTERFACE,
)


@app.middleware("http")
async def api_key_auth_middleware(request, call_next):
    """Enforce Bearer / X-API-Key auth on API and agent-run routes when SWARM_API_KEY is set."""
    expected_key = os.environ.get("SWARM_API_KEY", "").strip()
    if expected_key and request.method != "OPTIONS":
        path = request.url.path
        if path.startswith("/api/") or path in {"/run", "/run_sse"}:
            import hmac
            from fastapi.responses import JSONResponse

            auth_header = request.headers.get("authorization", "")
            bearer_token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
            api_key = request.headers.get("x-api-key", "").strip()
            provided = bearer_token or api_key
            if not provided or not hmac.compare_digest(provided, expected_key):
                return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
    return await call_next(request)


# ---------------------------------------------------------------------------
# Dashboard routes (self-contained HTML at /dashboard + telemetry APIs)
# ---------------------------------------------------------------------------

DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
DASHBOARD_HTML = DASHBOARD_DIR / "index.html"
SKILLS_DIR = PROJECT_ROOT / "swarm" / "skills"
MCP_CONFIG_PATH = PROJECT_ROOT / "swarm" / "config" / "mcp.json"

# Header keys whose values must never be exposed by /api/swarm/mcp.
_SECRET_HEADER_RE = re.compile(
    r"authorization|token|secret|password|passwd|api[_-]?key|bearer|cookie|credential",
    re.IGNORECASE,
)


def _redact_mcp_headers(node: object) -> object:
    """Recursively redact secret-looking header values in an MCP config tree."""
    if isinstance(node, dict):
        redacted = {}
        for key, value in node.items():
            if isinstance(value, str) and _SECRET_HEADER_RE.search(str(key)):
                redacted[key] = "***REDACTED***"
            else:
                redacted[key] = _redact_mcp_headers(value)
        return redacted
    if isinstance(node, list):
        return [_redact_mcp_headers(item) for item in node]
    return node


if ENABLE_DASHBOARD:
    @app.get("/dashboard")
    def dashboard_page() -> FileResponse:
        """Serve the self-contained ops dashboard (also openable via file://)."""
        return FileResponse(DASHBOARD_HTML, media_type="text/html; charset=utf-8")

    @app.get("/api/swarm/summary")
    def swarm_summary() -> dict:
        """High-level swarm telemetry for dashboard KPI cards."""
        from swarm.agent import registry

        roster = registry.list_agents()
        config_metadata = registry.config_metadata or {}
        tool_count = len(registry.tool_catalog)
        return {
            "swarm_name": config_metadata.get("name", "swarm"),
            "version": config_metadata.get("version"),
            "default_model": registry.default_model,
            "fallback_models": registry.fallback_models,
            "auto_fallback": registry.auto_fallback,
            "root_agent": registry.root_agent_name,
            "agent_count": len(roster),
            "team_count": len(registry.list_teams()),
            "root_count": sum(1 for a in roster if a.get("is_root")),
            "tool_count": tool_count,
            "mcp_server_count": len(registry.mcp_toolsets),
            "config_path": registry.config_path,
        }

    @app.get("/api/swarm/roster")
    def swarm_roster() -> dict:
        """Full agent roster (runtime registry truth, incl. dynamic spawns)."""
        from swarm.agent import registry

        agents = registry.list_agents()
        for entry in agents:
            agent = registry.agents.get(entry["name"])
            if agent is not None:
                entry["instruction"] = getattr(agent, "instruction", "") or ""
        return {
            "root_agent": registry.root_agent_name,
            "agents": agents,
            "teams": registry.list_teams(),
            "tool_catalog": sorted(registry.tool_catalog.keys()),
        }

    @app.get("/api/swarm/skills")
    def swarm_skills() -> dict:
        """Scan swarm/skills/*/SKILL.md front-matter for the dashboard."""
        skills = []
        if SKILLS_DIR.is_dir():
            for skill_dir in sorted(SKILLS_DIR.iterdir()):
                skill_md = skill_dir / "SKILL.md"
                if not skill_md.is_file():
                    continue
                text = skill_md.read_text(encoding="utf-8", errors="replace")
                name, description = skill_dir.name, ""
                body = text
                if text.startswith("---"):
                    parts = text.split("---", 2)
                    if len(parts) >= 3:
                        try:
                            meta = yaml.safe_load(parts[1]) or {}
                            name = str(meta.get("name", name))
                            description = str(meta.get("description", ""))
                        except yaml.YAMLError:
                            pass
                        body = parts[2].strip()
                # First markdown heading as a fallback title
                heading = ""
                for line in body.splitlines():
                    if line.startswith("#"):
                        heading = line.lstrip("#").strip()
                        break
                skills.append({
                    "name": name,
                    "description": description,
                    "heading": heading,
                    "path": str(skill_md.relative_to(PROJECT_ROOT)),
                })
        return {"skills": skills}

    @app.get("/api/wiki/graph")
    def wiki_graph_endpoint() -> dict:
        """Wikilink node/edge graph of the second-brain wiki for the dashboard."""
        from swarm.tools.wiki import wiki_graph

        return wiki_graph()

    @app.get("/api/swarm/mcp")
    def swarm_mcp() -> dict:
        """MCP server config with Authorization/secret header values redacted."""
        if not MCP_CONFIG_PATH.is_file():
            return {"mcpServers": {}}
        try:
            with open(MCP_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            return {"mcpServers": {}, "error": str(e)}
        redacted = _redact_mcp_headers(data)
        servers = redacted.get("mcpServers", {}) if isinstance(redacted, dict) else {}
        return {"mcpServers": servers}


class SessionStatePatch(BaseModel):
    state: dict[str, object]


@app.patch("/apps/{app_name}/users/{user_id}/sessions/{session_id}/state")
async def patch_session_state(
    app_name: str,
    user_id: str,
    session_id: str,
    payload: SessionStatePatch,
) -> dict:
    """Merge state keys into an existing ADK session via EventActions.state_delta."""
    session_service = getattr(app.state, "session_service", None)
    if session_service is None:
        db_path = SESSION_SERVICE_URI.removeprefix("sqlite:///")
        session_service = SqliteSessionService(db_path=db_path)

    session = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    event = Event(
        invocation_id=f"state-patch-{os.urandom(4).hex()}",
        author="user",
        actions=EventActions(state_delta=payload.state),
    )
    await session_service.append_event(session=session, event=event)
    updated = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    return {
        "id": updated.id if updated else session_id,
        "state": updated.state if updated else {**session.state, **payload.state},
    }


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
