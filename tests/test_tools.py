"""Tests for swarm tool submodules: artifacts, search, weather, and datetime."""

import json

import pytest
from google.adk.agents import BaseAgent
from google.adk.artifacts import InMemoryArtifactService
from google.adk.cli.utils.local_storage import PerAgentFileArtifactService
from google.adk.events import Event, EventActions
from google.adk.sessions import Session
from google.adk.tools import ToolContext
from google.genai import types as genai_types

from swarm.registry import SwarmRegistry
from swarm.tools import (
    create_swarm_tools,
    export_slidev_deck,
    get_current_datetime,
    get_weather_forecast,
    serper_search,
)


def test_weather_and_datetime_tools():
    dt = get_current_datetime("UTC")
    assert dt["status"] == "success"
    assert "date" in dt
    assert "time" in dt
    assert dt["timezone"] == "UTC"

    dt_invalid = get_current_datetime("Invalid/TZ")
    assert dt_invalid["status"] == "warning"
    assert dt_invalid["timezone"] == "UTC"

    w = get_weather_forecast("London")
    assert w["status"] in ("success", "error")
    if w["status"] == "success":
        assert "temperature_C" in w
        assert "condition" in w


@pytest.mark.asyncio
async def test_artifact_tools():
    registry = SwarmRegistry()
    tools = {t.__name__: t for t in create_swarm_tools(registry)}
    save_tool = tools["save_file_as_artifact"]
    load_tool = tools["load_file_artifact"]
    list_tool = tools["list_session_artifacts"]

    artifact_service = InMemoryArtifactService()
    session = Session(id="test_session", app_name="test_app", user_id="test_user")

    class MockInvocationContext:
        def __init__(self, s, a):
            self.app_name = "test_app"
            self.user_id = "test_user"
            self.session = s
            self.artifact_service = a

    ctx = ToolContext(
        invocation_context=MockInvocationContext(session, artifact_service),
        event_actions=EventActions(),
    )

    save_res = await save_tool(
        filename="report.txt",
        content="Hello Artifact World",
        mime_type="text/plain",
        tool_context=ctx,
    )
    assert save_res["status"] == "success"
    assert save_res["filename"] == "report.txt"

    list_res = await list_tool(tool_context=ctx)
    assert list_res["status"] == "success"
    assert "report.txt" in list_res["artifacts"]

    load_res = await load_tool(filename="report.txt", tool_context=ctx)
    assert load_res["status"] == "success"
    assert load_res["content"] == "Hello Artifact World"


def test_serper_search_missing_key(monkeypatch):
    monkeypatch.delenv("SERPER_API_KEY", raising=False)
    res = serper_search("python adk")
    assert res["status"] == "error"
    assert "SERPER_API_KEY" in res["message"]


def test_serper_search_empty_query():
    res = serper_search("   ")
    assert res["status"] == "error"
    assert "Search query cannot be empty" in res["message"]


def test_serper_search_mocked_success(monkeypatch):
    monkeypatch.setenv("SERPER_API_KEY", "test_mock_serper_key")

    mock_response_data = {
        "organic": [
            {
                "title": "Google ADK Docs",
                "link": "https://google.github.io/adk",
                "snippet": "Official documentation for Google Agent Development Kit.",
                "position": 1,
            }
        ],
        "knowledgeGraph": {
            "title": "Agent Development Kit",
            "type": "Software",
            "description": "ADK is a framework for multi-agent systems.",
        },
        "peopleAlsoAsk": [
            {"question": "How to use ADK?", "snippet": "Install via pip or uv."}
        ],
    }

    class MockResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return json.dumps(mock_response_data).encode("utf-8")

    def mock_urlopen(req, timeout=10):
        assert req.get_header("X-api-key") == "test_mock_serper_key"
        return MockResponse()

    monkeypatch.setattr("urllib.request.urlopen", mock_urlopen)

    res = serper_search("Google ADK", num_results=3)
    assert res["status"] == "success"
    assert res["query"] == "Google ADK"
    assert len(res["organic"]) == 1
    assert res["organic"][0]["title"] == "Google ADK Docs"
    assert res["knowledge_graph"]["title"] == "Agent Development Kit"
    assert len(res["people_also_ask"]) == 1


@pytest.mark.asyncio
async def test_delegate_to_agent_inherits_parent_artifact_scope(tmp_path):
    """Delegated workers must store artifacts under the parent app/user/session,
    not create a stray swarm_task_<agent_name> folder in the workspace root."""
    registry = SwarmRegistry()
    tools = {t.__name__: t for t in create_swarm_tools(registry)}
    delegate_tool = tools["delegate_to_agent"]
    save_tool = tools["save_file_as_artifact"]

    class DummyWorkerAgent(BaseAgent):
        async def _run_async_impl(self, ctx):
            actions = EventActions()
            worker_tool_ctx = ToolContext(invocation_context=ctx, event_actions=actions)
            await save_tool(
                filename="research_report.md",
                content="# Research Findings\nAll good.",
                mime_type="text/markdown",
                tool_context=worker_tool_ctx,
            )
            yield Event(
                author=self.name,
                content=genai_types.Content(
                    role="model",
                    parts=[genai_types.Part(text="Saved research_report.md.")],
                ),
                actions=actions,
            )

    registry.agents["researcher"] = DummyWorkerAgent(name="researcher")

    artifact_service = PerAgentFileArtifactService(agents_root=tmp_path)
    parent_session = Session(id="parent_sess", app_name="swarm", user_id="test_user")

    class MockInvocationContext:
        def __init__(self, s, a):
            self.app_name = "swarm"
            self.user_id = "test_user"
            self.session = s
            self.artifact_service = a

    parent_actions = EventActions()
    parent_ctx = ToolContext(
        invocation_context=MockInvocationContext(parent_session, artifact_service),
        event_actions=parent_actions,
    )

    res = await delegate_tool(
        agent_name="researcher",
        task_prompt="Write a report.",
        tool_context=parent_ctx,
    )

    assert res["status"] == "success"
    assert "Saved research_report.md." in res["output"]

    # 1. No stray swarm_task_* folder is created under agents_root
    assert not (tmp_path / "swarm_task_researcher").exists()
    assert list(tmp_path.glob("swarm_task_*")) == []

    # 2. Artifact is persisted under the parent 'swarm' app directory
    assert (tmp_path / "swarm" / ".adk" / "artifacts").exists()

    # 3. Parent session can immediately list and load the worker's artifact
    keys = await parent_ctx.list_artifacts()
    assert "research_report.md" in keys
    part = await parent_ctx.load_artifact("research_report.md")
    assert part is not None
    assert part.inline_data.data.decode("utf-8") == "# Research Findings\nAll good."

    # 4. Artifact delta is propagated to the parent tool context actions
    assert "research_report.md" in parent_actions.artifact_delta


@pytest.mark.asyncio
async def test_export_slidev_deck_validation_and_mocked_exports(monkeypatch, tmp_path):
    """Verify export_slidev_deck input validation, PDF export, and single-file HTML export."""
    import swarm.tools.slidev as slidev_mod

    artifact_service = InMemoryArtifactService()
    session = Session(id="slidev_sess", app_name="test_app", user_id="test_user")

    class MockInvocationContext:
        def __init__(self, s, a):
            self.app_name = "test_app"
            self.user_id = "test_user"
            self.session = s
            self.artifact_service = a

    ctx = ToolContext(
        invocation_context=MockInvocationContext(session, artifact_service),
        event_actions=EventActions(),
    )

    # 1. Invalid format rejected
    bad_fmt = await export_slidev_deck(output_format="pptx", tool_context=ctx)
    assert bad_fmt["status"] == "error"
    assert "Unsupported output_format" in bad_fmt["message"]

    # 2. Path traversal rejected
    bad_name = await export_slidev_deck(slides_artifact="../secret.md", tool_context=ctx)
    assert bad_name["status"] == "error"
    assert "Invalid slides_artifact" in bad_name["message"]

    # 3. Missing artifact returns clear error
    missing = await export_slidev_deck(slides_artifact="missing.md", tool_context=ctx)
    assert missing["status"] == "error"
    assert "not found" in missing["message"]

    # Seed slides.md into session artifacts
    await ctx.save_artifact(
        filename="slides.md",
        artifact=genai_types.Part(
            inline_data=genai_types.Blob(
                mime_type="text/markdown",
                data=b"---\ntheme: seriph\n---\n\n# Hello Slidev\n",
            )
        ),
    )

    fake_runtime = tmp_path / "slidev_runtime"
    fake_runtime.mkdir()
    fake_bin = fake_runtime / "slidev"
    monkeypatch.setenv("SLIDEV_RUNTIME_DIR", str(fake_runtime))

    async def fake_ensure_runtime(runtime_dir):
        return fake_bin

    recorded_cmds = []

    async def fake_run_subprocess(args, cwd, timeout=180.0):
        recorded_cmds.append((list(args), cwd))
        assert (cwd / "slides.md").exists()
        assert (cwd / "style.css").exists()
        assert (cwd / "global-bottom.vue").exists()
        if "export" in args:
            out_idx = args.index("--output") + 1
            from pathlib import Path

            Path(args[out_idx]).write_bytes(b"%PDF-1.4 fake-pdf-bytes")
        elif "build" in args:
            assert (cwd / "vite.config.ts").exists()
            vite_cfg = (cwd / "vite.config.ts").read_text(encoding="utf-8")
            assert "viteSingleFile" in vite_cfg
            assert "clearManualChunks" in vite_cfg
            out_idx = args.index("--out") + 1
            from pathlib import Path

            dist = Path(args[out_idx])
            dist.mkdir(parents=True, exist_ok=True)
            (dist / "index.html").write_text("<html><body>Single-file Deck</body></html>", encoding="utf-8")
        return 0, "ok", ""

    monkeypatch.setattr(slidev_mod, "_ensure_slidev_runtime", fake_ensure_runtime)
    monkeypatch.setattr(slidev_mod, "_run_subprocess", fake_run_subprocess)

    # 4. PDF export with --with-clicks
    pdf_res = await export_slidev_deck(
        slides_artifact="slides.md",
        output_format="pdf",
        with_clicks=True,
        tool_context=ctx,
    )
    assert pdf_res["status"] == "success"
    assert pdf_res["filename"] == "slides.pdf"
    assert pdf_res["mime_type"] == "application/pdf"
    assert "--with-clicks" in recorded_cmds[0][0]
    pdf_part = await ctx.load_artifact("slides.pdf")
    assert pdf_part is not None
    assert pdf_part.inline_data.data == b"%PDF-1.4 fake-pdf-bytes"

    # 5. Single-file HTML export
    html_res = await export_slidev_deck(
        slides_artifact="slides.md",
        output_format="html",
        output_filename="deck_bundle.html",
        tool_context=ctx,
    )
    assert html_res["status"] == "success"
    assert html_res["filename"] == "deck_bundle.html"
    assert html_res["mime_type"] == "text/html"
    html_part = await ctx.load_artifact("deck_bundle.html")
    assert html_part is not None
    assert b"Single-file Deck" in html_part.inline_data.data
