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
    start_slidev_server,
    stop_slidev_server,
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
async def test_export_slidev_deck_validation_and_mocked_pdf_export(monkeypatch, tmp_path):
    """Verify export_slidev_deck input validation and mocked PDF export."""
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

    # 1. Path traversal rejected
    bad_name = await export_slidev_deck(slides_artifact="../secret.md", tool_context=ctx)
    assert bad_name["status"] == "error"
    assert "Invalid slides_artifact" in bad_name["message"]

    # 2. Missing artifact returns clear error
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
        out_idx = args.index("--output") + 1
        from pathlib import Path

        Path(args[out_idx]).write_bytes(b"%PDF-1.4 fake-pdf-bytes")
        return 0, "ok", ""

    monkeypatch.setattr(slidev_mod, "_ensure_slidev_runtime", fake_ensure_runtime)
    monkeypatch.setattr(slidev_mod, "_run_subprocess", fake_run_subprocess)

    # 3. PDF export with --with-clicks
    pdf_res = await export_slidev_deck(
        slides_artifact="slides.md",
        with_clicks=True,
        tool_context=ctx,
    )
    assert pdf_res["status"] == "success"
    assert pdf_res["filename"] == "slides.pdf"
    assert pdf_res["format"] == "pdf"
    assert pdf_res["mime_type"] == "application/pdf"
    assert "--with-clicks" in recorded_cmds[0][0]
    pdf_part = await ctx.load_artifact("slides.pdf")
    assert pdf_part is not None
    assert pdf_part.inline_data.data == b"%PDF-1.4 fake-pdf-bytes"

    # 4. PDF export with custom output filename
    custom_res = await export_slidev_deck(
        slides_artifact="slides.md",
        output_filename="custom_deck.pdf",
        tool_context=ctx,
    )
    assert custom_res["status"] == "success"
    assert custom_res["filename"] == "custom_deck.pdf"
    assert "--with-clicks" not in recorded_cmds[1][0]


@pytest.mark.asyncio
async def test_start_and_stop_slidev_server_lifecycle(monkeypatch, tmp_path):
    """Verify start_slidev_server / stop_slidev_server validation, startup, reuse, and stop."""
    import swarm.tools.slidev as slidev_mod

    slidev_mod._ACTIVE_SERVERS.clear()

    artifact_service = InMemoryArtifactService()
    session = Session(id="slidev_srv_sess", app_name="test_app", user_id="test_user")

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

    # 1. Validation checks
    bad_name = await start_slidev_server(slides_artifact="../evil.md", tool_context=ctx)
    assert bad_name["status"] == "error"
    assert "Invalid slides_artifact" in bad_name["message"]

    bad_port = await start_slidev_server(slides_artifact="slides.md", port=80, tool_context=ctx)
    assert bad_port["status"] == "error"
    assert "Invalid port" in bad_port["message"]

    missing = await start_slidev_server(slides_artifact="missing.md", tool_context=ctx)
    assert missing["status"] == "error"
    assert "not found" in missing["message"]

    # Seed slides.md into session artifacts
    await ctx.save_artifact(
        filename="slides.md",
        artifact=genai_types.Part(
            inline_data=genai_types.Blob(
                mime_type="text/markdown",
                data=b"---\ntheme: seriph\n---\n\n# Live Slidev v1\n",
            )
        ),
    )

    fake_runtime = tmp_path / "slidev_runtime"
    fake_runtime.mkdir()
    fake_bin = fake_runtime / "slidev"
    monkeypatch.setenv("SLIDEV_RUNTIME_DIR", str(fake_runtime))
    monkeypatch.delenv("SLIDEV_PUBLIC_BASE_URL", raising=False)
    monkeypatch.delenv("SLIDEV_SERVER_HOST", raising=False)

    async def fake_ensure_runtime(runtime_dir, *, require_playwright=True):
        assert require_playwright is False
        return fake_bin

    class FakeProc:
        def __init__(self, pid):
            self.pid = pid
            self.returncode = None
            self.terminated = False

        def poll(self):
            return self.returncode

    spawned: list[tuple[list[str], object, FakeProc]] = []

    def fake_spawn(cmd, cwd, log_path):
        assert (cwd / "slides.md").exists()
        assert (cwd / "style.css").exists()
        assert (cwd / "global-bottom.vue").exists()
        proc = FakeProc(pid=4242 + len(spawned))
        spawned.append((list(cmd), cwd, proc))
        return proc

    async def fake_wait_ready(proc, port, log_path, timeout=30.0):
        return None

    terminated_pids: list[int] = []

    def fake_terminate(proc):
        proc.terminated = True
        proc.returncode = 0
        terminated_pids.append(proc.pid)

    monkeypatch.setattr(slidev_mod, "_ensure_slidev_runtime", fake_ensure_runtime)
    monkeypatch.setattr(slidev_mod, "_find_free_port", lambda host="127.0.0.1": 3035)
    monkeypatch.setattr(slidev_mod, "_spawn_slidev_server_process", fake_spawn)
    monkeypatch.setattr(slidev_mod, "_wait_for_server_ready", fake_wait_ready)
    monkeypatch.setattr(slidev_mod, "_terminate_process", fake_terminate)

    # 2. First start launches a server and returns URLs
    start_res = await start_slidev_server(slides_artifact="slides.md", tool_context=ctx)
    assert start_res["status"] == "success"
    assert start_res["url"] == "http://localhost:3035/"
    assert start_res["presenter_url"] == "http://localhost:3035/presenter/"
    assert start_res["overview_url"] == "http://localhost:3035/overview/"
    assert start_res["port"] == 3035
    assert start_res["pid"] == 4242
    assert start_res["reused"] is False
    assert len(spawned) == 1
    assert "--port" in spawned[0][0]
    assert "3035" in spawned[0][0]

    # 3. Updating slides.md and calling start_slidev_server again reuses the live server
    await ctx.save_artifact(
        filename="slides.md",
        artifact=genai_types.Part(
            inline_data=genai_types.Blob(
                mime_type="text/markdown",
                data=b"---\ntheme: seriph\n---\n\n# Live Slidev v2\n",
            )
        ),
    )
    reuse_res = await start_slidev_server(slides_artifact="slides.md", tool_context=ctx)
    assert reuse_res["status"] == "success"
    assert reuse_res["reused"] is True
    assert reuse_res["url"] == "http://localhost:3035/"
    assert len(spawned) == 1
    serve_dir = spawned[0][1]
    assert "# Live Slidev v2" in (serve_dir / "slides.md").read_text(encoding="utf-8")

    # 4. Stop server terminates process and clears registry
    stop_res = await stop_slidev_server(tool_context=ctx)
    assert stop_res["status"] == "success"
    assert stop_res["port"] == 3035
    assert terminated_pids == [4242]
    assert slidev_mod._ACTIVE_SERVERS == {}

    # 5. Stopping again returns warning
    stop_again = await stop_slidev_server(tool_context=ctx)
    assert stop_again["status"] == "warning"
