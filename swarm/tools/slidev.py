"""Slidev presentation export tool: converts Slidev Markdown artifacts to PDF or single-file HTML."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any

from google.adk.tools import ToolContext
from google.genai import types as genai_types

PACKAGE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = PACKAGE_DIR.parent
DEFAULT_SKILL_ASSETS_DIR = PACKAGE_DIR / "skills" / "slidev-presentation" / "assets"
DEFAULT_RUNTIME_DIR = REPO_ROOT / ".adk" / "slidev_runtime"

RUNTIME_PACKAGE_JSON: dict[str, Any] = {
    "name": "adk-swarm-slidev-runtime",
    "private": True,
    "type": "module",
    "dependencies": {
        "@slidev/cli": "^52.0.0",
        "@slidev/theme-seriph": "latest",
        "playwright-chromium": "latest",
        "vite-plugin-singlefile": "^2.0.0",
    },
}

SINGLEFILE_VITE_CONFIG = """\
import { defineConfig } from 'vite'
import { viteSingleFile } from 'vite-plugin-singlefile'

function clearManualChunks() {
  return {
    name: 'clear-manual-chunks',
    enforce: 'post' as const,
    configResolved(config: any) {
      for (const key of ['rollupOptions', 'rolldownOptions']) {
        const out = config.build?.[key]?.output
        if (Array.isArray(out)) {
          for (const o of out) delete o.manualChunks
        } else if (out && typeof out === 'object') {
          delete out.manualChunks
        }
      }
    },
  }
}

export default defineConfig({
  plugins: [viteSingleFile(), clearManualChunks()],
})
"""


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


async def _ensure_slidev_runtime(runtime_dir: Path) -> Path:
    """Ensure the cached Slidev runtime (CLI, theme, playwright-chromium, singlefile) is installed."""
    slidev_bin = _slidev_bin_path(runtime_dir)
    node_modules = runtime_dir / "node_modules"
    required_pkgs = (
        node_modules / "@slidev" / "cli",
        node_modules / "@slidev" / "theme-seriph",
        node_modules / "playwright-chromium",
        node_modules / "vite-plugin-singlefile",
    )
    if slidev_bin.exists() and all(p.exists() for p in required_pkgs):
        return slidev_bin

    npm_exe = _npm_executable()
    if not npm_exe:
        raise RuntimeError(
            "Node.js / npm is not installed or not on PATH. "
            "Install Node.js >= 22 to enable Slidev PDF/HTML export."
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


async def export_slidev_deck(
    slides_artifact: str = "slides.md",
    output_format: str = "pdf",
    output_filename: str | None = None,
    with_clicks: bool = False,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Exports a Slidev presentation artifact to a PDF or single-file HTML artifact.

    Loads `slides_artifact` (and optional companion `style.css` and `global-bottom.vue`
    artifacts, falling back to the built-in Swiss-Technical skill assets), runs Slidev
    CLI, and persists the exported file as a versioned session artifact.

    Args:
        slides_artifact: Session artifact filename for the Slidev Markdown deck (default: 'slides.md').
        output_format: Target export format: 'pdf' or 'html' (single self-contained HTML file).
        output_filename: Optional output artifact filename. Defaults to '<stem>.pdf' or '<stem>.html'.
        with_clicks: For PDF export, whether to render each v-click step on its own page.
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to export Slidev deck."}

    fmt = output_format.strip().lower()
    if fmt not in {"pdf", "html"}:
        return {
            "status": "error",
            "message": f"Unsupported output_format '{output_format}'. Use 'pdf' or 'html'.",
        }

    try:
        slides_name = _validate_artifact_name(slides_artifact, "slides_artifact")
        default_out = f"{Path(slides_name).stem}.{fmt}"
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
        # Write slides.md
        (build_dir / "slides.md").write_text(slides_content, encoding="utf-8")

        # Write companion style.css and global-bottom.vue from session or skill defaults
        for companion in ("style.css", "global-bottom.vue"):
            content = await _load_artifact_text(tool_context, companion)
            if content is None:
                fallback = DEFAULT_SKILL_ASSETS_DIR / companion
                if fallback.exists():
                    content = fallback.read_text(encoding="utf-8")
            if content is not None:
                (build_dir / companion).write_text(content, encoding="utf-8")

        if fmt == "pdf":
            out_file = build_dir / "presentation.pdf"
            cmd = [str(slidev_bin), "export", "slides.md", "--output", str(out_file)]
            if with_clicks:
                cmd.append("--with-clicks")
            mime_type = "application/pdf"
        else:
            (build_dir / "vite.config.ts").write_text(SINGLEFILE_VITE_CONFIG, encoding="utf-8")
            dist_dir = build_dir / "dist"
            out_file = dist_dir / "index.html"
            cmd = [str(slidev_bin), "build", "slides.md", "--out", str(dist_dir)]
            mime_type = "text/html"

        rc, stdout, stderr = await _run_subprocess(cmd, cwd=build_dir, timeout=180.0)
        if rc != 0 or not out_file.exists():
            detail = (stderr or stdout).strip()[-1000:]
            return {
                "status": "error",
                "message": f"Slidev {fmt.upper()} export failed (exit {rc}): {detail}",
            }

        exported_bytes = out_file.read_bytes()
        part = genai_types.Part(
            inline_data=genai_types.Blob(mime_type=mime_type, data=exported_bytes)
        )
        version = await tool_context.save_artifact(filename=out_name, artifact=part)

        return {
            "status": "success",
            "message": f"Exported '{slides_name}' to {fmt.upper()} artifact '{out_name}'.",
            "filename": out_name,
            "version": version,
            "format": fmt,
            "mime_type": mime_type,
            "size_bytes": len(exported_bytes),
        }
    except Exception as e:
        return {"status": "error", "message": f"Slidev export failed: {e!s}"}
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)
