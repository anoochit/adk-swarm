"""FastAPI server wrapping the ADK Agent Swarm via Google ADK's get_fast_api_app."""

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app
import uvicorn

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

# CORS: allow localhost and any domain (overridable via comma-separated ALLOWED_ORIGINS)
DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost",
    "http://localhost:3000",
    "http://localhost:8000",
    "http://localhost:8080",
    "http://127.0.0.1",
    "http://127.0.0.1:8000",
    "*",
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

app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    session_service_uri=SESSION_SERVICE_URI,
    memory_service_uri=MEMORY_SERVICE_URI,
    artifact_service_uri=ARTIFACT_SERVICE_URI,
    allow_origins=ALLOWED_ORIGINS,
    web=SERVE_WEB_INTERFACE,
)


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
