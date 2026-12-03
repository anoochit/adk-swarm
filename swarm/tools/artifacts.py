"""Session-scoped versioned artifact management tools."""

from typing import Any

from google.adk.tools import ToolContext
from google.genai import types as genai_types


async def save_file_as_artifact(
    filename: str,
    content: str,
    mime_type: str = "text/plain",
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Saves text or document content as a versioned session artifact in ADK.

    Args:
        filename: Name of the artifact file (e.g. 'summary.md', 'code.py', 'user:pref.json').
        content: Text or string content of the file.
        mime_type: MIME type (e.g. 'text/plain', 'text/markdown', 'application/json').
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to save artifact."}

    try:
        part = genai_types.Part(
            inline_data=genai_types.Blob(
                mime_type=mime_type,
                data=content.encode("utf-8"),
            )
        )
        version = await tool_context.save_artifact(filename=filename, artifact=part)
        return {
            "status": "success",
            "message": f"Artifact '{filename}' saved successfully.",
            "filename": filename,
            "version": version,
        }
    except Exception as e:
        return {"status": "error", "message": f"Failed saving artifact: {e!s}"}


async def load_file_artifact(
    filename: str,
    version: int | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Loads an existing artifact from the session by filename and optional version.

    Args:
        filename: Name of the artifact file to load.
        version: Optional version number (defaults to latest if None).
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to load artifact."}

    try:
        part = await tool_context.load_artifact(filename=filename, version=version)
        if not part:
            return {"status": "error", "message": f"Artifact '{filename}' not found."}

        content = None
        if part.text:
            content = part.text
        elif part.inline_data and part.inline_data.data:
            content = part.inline_data.data.decode("utf-8", errors="replace")

        return {
            "status": "success",
            "filename": filename,
            "content": content,
        }
    except Exception as e:
        return {"status": "error", "message": f"Failed loading artifact: {e!s}"}


async def list_session_artifacts(
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Lists the names of all artifacts attached to the current session."""
    if not tool_context:
        return {"status": "error", "message": "No tool context available to list artifacts."}

    try:
        names = await tool_context.list_artifacts()
        return {
            "status": "success",
            "artifacts": names,
        }
    except Exception as e:
        return {"status": "error", "message": f"Failed listing artifacts: {e!s}"}
