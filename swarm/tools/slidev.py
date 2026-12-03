"""Slidev presentation tools: export Slidev Markdown artifacts to PDF and serve live previews."""

from __future__ import annotations

import asyncio
import atexit
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
from typing import Any
import urllib.error
import urllib.request

from google.adk.tools import ToolContext
from google.genai import types as genai_types

PACKAGE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = PACKAGE_DIR.parent
DEFAULT_SKILL_ASSETS_DIR = PACKAGE_DIR / "skills" / "slidev-presentation" / "assets"
DEFAULT_RUNTIME_DIR = REPO_ROOT / ".adk" / "slidev_runtime"
DEFAULT_SLIDEV_PORT = 3030

RUNTIME_PACKAGE_JSON: dict[str, Any] = {
    "name": "adk-swarm-slidev-runtime",
    "private": True,
    "type": "module",
    "dependencies": {
        "@slidev/cli": "^52.0.0",
        "@slidev/theme-seriph": "latest",
        "playwright-chromium": "latest",
    },
}


@dataclass
class _SlidevServerEntry:
    """Tracks a live Slidev dev server process for a session."""

    process: subprocess.Popen[Any]
    port: int
    url: str
    presenter_url: str
    overview_url: str
    serve_dir: Path
    slides_artifact: str
    log_path: Path


_ACTIVE_SERVERS: dict[str, _SlidevServerEntry] = {}


def _validate_artifact_name(name: str, param_name: str) -> str:
    """Reject empty names or path traversal characters."""
    cleaned = name.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise ValueError(
            f"Invalid {param_name} '{name}': must be a plain filename without path separators."
        )
    return cleaned


def _resolve_runtime_dir() -> Path:
    env_dir = os.environ.get("SLIDEV_RUNTIME_DIR")
    return Path(env_dir).resolve() if env_dir else DEFAULT_RUNTIME_DIR.resolve()


def _slidev_bin_path(runtime_dir: Path) -> Path:
    bin_name = "slidev.cmd" if os.name == "nt" else "slidev"
    return runtime_dir / "node_modules" / ".bin" / bin_name


def _npm_executable() -> str | None:
    return shutil.which("npm.cmd" if os.name == "nt" else "npm") or shutil.which("npm")


def _session_key(tool_context: ToolContext | None) -> str:
    """Derive a stable per-session key from the ADK ToolContext."""
    if tool_context is None:
        return "default"
    inv = getattr(tool_context, "_invocation_context", None)
    if inv is not None:
        app_name = getattr(inv, "app_name", "app")
        user_id = getattr(inv, "user_id", "user")
        session = getattr(inv, "session", None)
        session_id = getattr(session, "id", "default") if session else "default"
        return f"{app_name}:{user_id}:{session_id}"
    return "default"


def _safe_dir_name(session_key: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", session_key).strip("_")
    return cleaned[:80] or "default"


def _is_port_available(port: int, host: str = "127.0.0.1") -> bool:
    """Return True if nothing is listening on IPv4/IPv6 loopback and we can bind to port."""
    for family, addr in (
        (socket.AF_INET, "127.0.0.1"),
        (socket.AF_INET6, "::1"),
    ):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as probe:
                probe.settimeout(0.2)
                if probe.connect_ex((addr, port)) == 0:
                    return False
        except OSError:
            pass

    for family, bind_addr in (
        (socket.AF_INET, host if ":" not in host else "127.0.0.1"),
        (socket.AF_INET6, "::1"),
    ):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.bind((bind_addr, port))
        except OSError as err:
            # Skip IPv6 bind check only if IPv6 is unsupported on the host
            if family == socket.AF_INET6 and getattr(err, "errno", None) in (97, 10047):
                continue
            return False
    return True


def _find_free_port(
    start_port: int | None = None,
    host: str = "127.0.0.1",
    max_attempts: int = 100,
) -> int:
    """Find an available local TCP port starting at start_port (or SLIDEV_DEFAULT_PORT)."""
    if start_port is None:
        try:
            start_port = int(os.environ.get("SLIDEV_DEFAULT_PORT", str(DEFAULT_SLIDEV_PORT)))
        except ValueError:
            start_port = DEFAULT_SLIDEV_PORT

    for candidate in range(start_port, min(start_port + max_attempts, 65536)):
        if _is_port_available(candidate, host=host):
            return candidate
    raise RuntimeError(
        f"No free TCP port found in range {start_port}-{min(start_port + max_attempts - 1, 65535)}."
    )


def _build_public_url(port: int) -> str:
    """Build the user-facing URL for the running Slidev server."""
    base = os.environ.get("SLIDEV_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if base:
        return f"{base}/"
    return f"http://localhost:{port}/"


def _is_process_alive(proc: subprocess.Popen[Any]) -> bool:
    return proc.poll() is None


def _terminate_process(proc: subprocess.Popen[Any]) -> None:
    """Terminate a Slidev server process (and its child tree) cleanly."""
    if proc.poll() is not None:
        return

    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=10,
            )
        except Exception:
            proc.kill()
        return

    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except Exception:
        try:
            proc.terminate()
        except Exception:
            return

    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            proc.kill()


def _cleanup_all_servers() -> None:
    """Best-effort shutdown hook for any Slidev servers still alive on interpreter exit."""
    for entry in list(_ACTIVE_SERVERS.values()):
        try:
            _terminate_process(entry.process)
        except Exception:
            pass
    _ACTIVE_SERVERS.clear()


atexit.register(_cleanup_all_servers)


def _spawn_slidev_server_process(
    cmd: list[str],
    cwd: Path,
    log_path: Path,
) -> subprocess.Popen[Any]:
    """Spawn the Slidev dev server in the background with output redirected to log_path."""
    kwargs: dict[str, Any] = {
        "cwd": str(cwd),
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True

    with open(log_path, "wb") as log_file:
        return subprocess.Popen(
            cmd,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            **kwargs,
        )


def _http_probe(url: str) -> bool:
    """Return True if the local Slidev HTTP server responds."""
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=1.0) as resp:
            return resp.status < 500
    except urllib.error.HTTPError as err:
        return err.code < 500
    except Exception:
        return False


async def _wait_for_server_ready(
    proc: subprocess.Popen[Any],
    port: int,
    log_path: Path,
    timeout: float = 30.0,
) -> None:
    """Poll until the Slidev HTTP server accepts requests or the process exits."""
    deadline = time.monotonic() + timeout
    probe_urls = (f"http://localhost:{port}/", f"http://127.0.0.1:{port}/")

    while time.monotonic() < deadline:
        if proc.poll() is not None:
            detail = ""
            if log_path.exists():
                detail = log_path.read_text(encoding="utf-8", errors="replace").strip()[-1000:]
            raise RuntimeError(
                f"Slidev server exited unexpectedly (exit {proc.returncode}): {detail}"
            )

        for probe_url in probe_urls:
            if await asyncio.to_thread(_http_probe, probe_url):
                return

        await asyncio.sleep(0.25)

    _terminate_process(proc)
    detail = ""
    if log_path.exists():
        detail = log_path.read_text(encoding="utf-8", errors="replace").strip()[-1000:]
    raise TimeoutError(
        f"Slidev server did not become ready on port {port} within {int(timeout)}s: {detail}"
    )


async def _run_subprocess(
    args: list[str],
    cwd: Path,
    timeout: float = 180.0,
) -> tuple[int, str, str]:
    """Run an external command without a shell and capture stdout/stderr."""
    proc = await asyncio.create_subprocess_exec(
        *args,
        cwd=str(cwd),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except TimeoutError:
        proc.kill()
        await proc.communicate()
        raise TimeoutError(f"Command timed out after {int(timeout)}s: {' '.join(args)}")

    return (
        proc.returncode or 0,
        stdout_b.decode("utf-8", errors="replace"),
        stderr_b.decode("utf-8", errors="replace"),
    )


async def _ensure_slidev_runtime(
    runtime_dir: Path,
    *,
    require_playwright: bool = True,
) -> Path:
    """Ensure the cached Slidev runtime (CLI, theme, playwright-chromium) is installed."""
    slidev_bin = _slidev_bin_path(runtime_dir)
    node_modules = runtime_dir / "node_modules"
    required_pkgs = [
        node_modules / "@slidev" / "cli",
        node_modules / "@slidev" / "theme-seriph",
    ]
    if require_playwright:
        required_pkgs.append(node_modules / "playwright-chromium")

    if slidev_bin.exists() and all(p.exists() for p in required_pkgs):
        return slidev_bin

    npm_exe = _npm_executable()
    if not npm_exe:
        raise RuntimeError(
            "Node.js / npm is not installed or not on PATH. "
            "Install Node.js >= 22 to enable Slidev tools."
        )

    runtime_dir.mkdir(parents=True, exist_ok=True)
    pkg_path = runtime_dir / "package.json"
    pkg_path.write_text(json.dumps(RUNTIME_PACKAGE_JSON, indent=2), encoding="utf-8")

    rc, stdout, stderr = await _run_subprocess(
        [npm_exe, "install", "--no-audit", "--no-fund"],
        cwd=runtime_dir,
        timeout=300.0,
    )
    if rc != 0 or not slidev_bin.exists():
        detail = (stderr or stdout).strip()[-1000:]
        raise RuntimeError(f"Failed to install Slidev runtime dependencies (exit {rc}): {detail}")

    return slidev_bin


async def _load_artifact_text(tool_context: ToolContext, filename: str) -> str | None:
    """Load a text artifact from the session, returning None if absent."""
    part = await tool_context.load_artifact(filename=filename)
    if not part:
        return None
    if part.text:
        return part.text
    if part.inline_data and part.inline_data.data:
        return part.inline_data.data.decode("utf-8", errors="replace")
    return None


async def _stage_slidev_deck(
    tool_context: ToolContext,
    slides_content: str,
    target_dir: Path,
) -> None:
    """Write slides.md and companion assets (style.css, global-bottom.vue) into target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "slides.md").write_text(slides_content, encoding="utf-8")

    for companion in ("style.css", "global-bottom.vue"):
        content = await _load_artifact_text(tool_context, companion)
        if content is None:
            fallback = DEFAULT_SKILL_ASSETS_DIR / companion
            if fallback.exists():
                content = fallback.read_text(encoding="utf-8")
        if content is not None:
            (target_dir / companion).write_text(content, encoding="utf-8")


async def export_slidev_deck(
    slides_artifact: str = "slides.md",
    output_filename: str | None = None,
    with_clicks: bool = False,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Exports a Slidev presentation artifact to a PDF session artifact.

    Loads `slides_artifact` (and optional companion `style.css` and `global-bottom.vue`
    artifacts, falling back to the built-in Swiss-Technical skill assets), runs
    `slidev export`, and persists the exported PDF as a versioned session artifact.

    Args:
        slides_artifact: Session artifact filename for the Slidev Markdown deck (default: 'slides.md').
        output_filename: Optional output PDF artifact filename. Defaults to '<stem>.pdf'.
        with_clicks: Whether to render each v-click step on its own PDF page.
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to export Slidev deck."}

    try:
        slides_name = _validate_artifact_name(slides_artifact, "slides_artifact")
        default_out = f"{Path(slides_name).stem}.pdf"
        out_name = _validate_artifact_name(output_filename or default_out, "output_filename")
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    try:
        slides_content = await _load_artifact_text(tool_context, slides_name)
    except Exception as e:
        return {"status": "error", "message": f"Failed to load artifact '{slides_name}': {e!s}"}

    if not slides_content:
        return {
            "status": "error",
            "message": f"Slidev artifact '{slides_name}' not found in current session.",
        }

    runtime_dir = _resolve_runtime_dir()
    try:
        slidev_bin = await _ensure_slidev_runtime(runtime_dir)
    except Exception as e:
        return {"status": "error", "message": str(e)}

    builds_root = runtime_dir / "_builds"
    builds_root.mkdir(parents=True, exist_ok=True)
    build_dir = Path(tempfile.mkdtemp(prefix="deck_", dir=str(builds_root)))

    try:
        await _stage_slidev_deck(tool_context, slides_content, build_dir)

        out_file = build_dir / "presentation.pdf"
        cmd = [str(slidev_bin), "export", "slides.md", "--output", str(out_file)]
        if with_clicks:
            cmd.append("--with-clicks")

        rc, stdout, stderr = await _run_subprocess(cmd, cwd=build_dir, timeout=180.0)
        if rc != 0 or not out_file.exists():
            detail = (stderr or stdout).strip()[-1000:]
            return {
                "status": "error",
                "message": f"Slidev PDF export failed (exit {rc}): {detail}",
            }

        exported_bytes = out_file.read_bytes()
        mime_type = "application/pdf"
        part = genai_types.Part(
            inline_data=genai_types.Blob(mime_type=mime_type, data=exported_bytes)
        )
        version = await tool_context.save_artifact(filename=out_name, artifact=part)

        return {
            "status": "success",
            "message": f"Exported '{slides_name}' to PDF artifact '{out_name}'.",
            "filename": out_name,
            "version": version,
            "format": "pdf",
            "mime_type": mime_type,
            "size_bytes": len(exported_bytes),
        }
    except Exception as e:
        return {"status": "error", "message": f"Slidev export failed: {e!s}"}
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)


async def start_slidev_server(
    slides_artifact: str = "slides.md",
    port: int | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Starts a live Slidev development server for a session artifact and returns its URL.

    Loads `slides_artifact` (and optional companion `style.css` and `global-bottom.vue`
    artifacts, falling back to the built-in Swiss-Technical skill assets), starts the
    Slidev dev server in the background, waits until it is reachable, and returns the
    live presentation, presenter, and overview URLs so they can be shared in chat.

    If a Slidev server is already running for the current session on the requested port
    (or any port when `port` is omitted), the staged files are updated in place for
    instant hot-reload and the existing URL is returned.

    Args:
        slides_artifact: Session artifact filename for the Slidev Markdown deck (default: 'slides.md').
        port: Optional TCP port (1024-65535). Defaults to the first free port starting at 3030.
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to start Slidev server."}

    try:
        slides_name = _validate_artifact_name(slides_artifact, "slides_artifact")
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    if port is not None and not (1024 <= port <= 65535):
        return {
            "status": "error",
            "message": f"Invalid port '{port}': must be an integer between 1024 and 65535.",
        }

    try:
        slides_content = await _load_artifact_text(tool_context, slides_name)
    except Exception as e:
        return {"status": "error", "message": f"Failed to load artifact '{slides_name}': {e!s}"}

    if not slides_content:
        return {
            "status": "error",
            "message": f"Slidev artifact '{slides_name}' not found in current session.",
        }

    session_key = _session_key(tool_context)
    existing = _ACTIVE_SERVERS.get(session_key)
    if existing is not None:
        if _is_process_alive(existing.process) and (port is None or existing.port == port):
            try:
                await _stage_slidev_deck(tool_context, slides_content, existing.serve_dir)
                existing.slides_artifact = slides_name
                return {
                    "status": "success",
                    "message": f"Slidev server is running for '{slides_name}' at {existing.url}",
                    "url": existing.url,
                    "presenter_url": existing.presenter_url,
                    "overview_url": existing.overview_url,
                    "port": existing.port,
                    "slides_artifact": slides_name,
                    "pid": existing.process.pid,
                    "reused": True,
                }
            except Exception as e:
                return {"status": "error", "message": f"Failed to refresh Slidev deck: {e!s}"}

        _terminate_process(existing.process)
        _ACTIVE_SERVERS.pop(session_key, None)

    runtime_dir = _resolve_runtime_dir()
    try:
        slidev_bin = await _ensure_slidev_runtime(runtime_dir, require_playwright=False)
    except Exception as e:
        return {"status": "error", "message": str(e)}

    bind_host = os.environ.get("SLIDEV_SERVER_HOST", "127.0.0.1").strip() or "127.0.0.1"
    try:
        if port is not None:
            if not _is_port_available(port, host=bind_host):
                return {
                    "status": "error",
                    "message": f"Port {port} is already in use. Choose another port or omit `port`.",
                }
            selected_port = port
        else:
            selected_port = _find_free_port(host=bind_host)
    except Exception as e:
        return {"status": "error", "message": str(e)}

    serve_dir = runtime_dir / "_servers" / _safe_dir_name(session_key)
    log_path = serve_dir / "slidev.log"

    try:
        await _stage_slidev_deck(tool_context, slides_content, serve_dir)

        cmd = [str(slidev_bin), "slides.md", "--port", str(selected_port)]
        if bind_host not in ("127.0.0.1", "localhost"):
            cmd.append("--remote")

        proc = _spawn_slidev_server_process(cmd, cwd=serve_dir, log_path=log_path)
        await _wait_for_server_ready(proc, selected_port, log_path, timeout=30.0)

        url = _build_public_url(selected_port)
        entry = _SlidevServerEntry(
            process=proc,
            port=selected_port,
            url=url,
            presenter_url=f"{url}presenter/",
            overview_url=f"{url}overview/",
            serve_dir=serve_dir,
            slides_artifact=slides_name,
            log_path=log_path,
        )
        _ACTIVE_SERVERS[session_key] = entry

        return {
            "status": "success",
            "message": f"Slidev server is running for '{slides_name}' at {url}",
            "url": entry.url,
            "presenter_url": entry.presenter_url,
            "overview_url": entry.overview_url,
            "port": entry.port,
            "slides_artifact": slides_name,
            "pid": proc.pid,
            "reused": False,
        }
    except Exception as e:
        return {"status": "error", "message": f"Failed to start Slidev server: {e!s}"}


async def stop_slidev_server(
    port: int | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Stops a running Slidev development server for the current session (or matching port).

    Args:
        port: Optional TCP port of a specific Slidev server to stop. Defaults to the current session's server.
    """
    target_key: str | None = None

    if port is not None:
        for key, entry in _ACTIVE_SERVERS.items():
            if entry.port == port:
                target_key = key
                break
    else:
        session_key = _session_key(tool_context)
        if session_key in _ACTIVE_SERVERS:
            target_key = session_key
        elif len(_ACTIVE_SERVERS) == 1:
            target_key = next(iter(_ACTIVE_SERVERS))

    if target_key is None:
        return {
            "status": "warning",
            "message": (
                f"No active Slidev server found on port {port}."
                if port is not None
                else "No active Slidev server is running for the current session."
            ),
        }

    entry = _ACTIVE_SERVERS.pop(target_key)
    _terminate_process(entry.process)

    return {
        "status": "success",
        "message": f"Stopped Slidev server on {entry.url} (port {entry.port}).",
        "url": entry.url,
        "port": entry.port,
    }
