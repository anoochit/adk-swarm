"""Tests for multi-media generation tools (image, video, voice, music) and media agents."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace
import wave

import pytest
from google.adk.artifacts import InMemoryArtifactService
from google.adk.events import EventActions
from google.adk.sessions import Session
from google.adk.tools import ToolContext
from google.genai import types as genai_types

from swarm.registry import SwarmRegistry
from swarm.tools import (
    create_swarm_tools,
    generate_image,
    generate_music,
    generate_video,
    generate_voice,
)
import swarm.tools.media as media_mod


def _make_tool_context() -> ToolContext:
    artifact_service = InMemoryArtifactService()
    session = Session(id="media_sess", app_name="test_app", user_id="test_user")

    class MockInvocationContext:
        def __init__(self, s, a):
            self.app_name = "test_app"
            self.user_id = "test_user"
            self.session = s
            self.artifact_service = a

    return ToolContext(
        invocation_context=MockInvocationContext(session, artifact_service),
        event_actions=EventActions(),
    )


@pytest.mark.asyncio
async def test_media_tools_validation_and_missing_key(monkeypatch):
    ctx = _make_tool_context()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    # Missing tool_context
    assert (await generate_image("a cat"))["status"] == "error"
    assert (await generate_video("a cat running"))["status"] == "error"
    assert (await generate_voice("hello"))["status"] == "error"
    assert (await generate_music("ambient synth"))["status"] == "error"

    # Empty prompts
    assert (await generate_image("   ", tool_context=ctx))["status"] == "error"
    assert (await generate_video("   ", tool_context=ctx))["status"] == "error"
    assert (await generate_voice("   ", tool_context=ctx))["status"] == "error"
    assert (await generate_music("   ", tool_context=ctx))["status"] == "error"

    # Path traversal rejected
    bad = await generate_image("a sunset", output_filename="../evil.png", tool_context=ctx)
    assert bad["status"] == "error"
    assert "Invalid output_filename" in bad["message"]

    # Invalid aspect ratios rejected
    bad_ratio = await generate_image("a sunset", aspect_ratio="21:9", tool_context=ctx)
    assert bad_ratio["status"] == "error"
    assert "Invalid aspect_ratio" in bad_ratio["message"]

    bad_vid_ratio = await generate_video("waves", aspect_ratio="1:1", tool_context=ctx)
    assert bad_vid_ratio["status"] == "error"
    assert "Invalid aspect_ratio" in bad_vid_ratio["message"]

    # Missing API key returns clear error
    no_key = await generate_image("a sunset", tool_context=ctx)
    assert no_key["status"] == "error"
    assert "GEMINI_API_KEY" in no_key["message"]


@pytest.mark.asyncio
async def test_generate_image_imagen_and_gemini(monkeypatch):
    ctx = _make_tool_context()
    fake_png = b"\x89PNG\r\n\x1a\nfakepngbytes"
    recorded_calls: list[dict] = []

    class FakeModels:
        async def generate_images(self, *, model, prompt, config):
            recorded_calls.append({"fn": "generate_images", "model": model, "prompt": prompt, "config": config})
            img = SimpleNamespace(image_bytes=fake_png, mime_type="image/png")
            return SimpleNamespace(generated_images=[SimpleNamespace(image=img)])

        async def generate_content(self, *, model, contents, config):
            recorded_calls.append({"fn": "generate_content", "model": model, "contents": contents})
            part = SimpleNamespace(
                inline_data=SimpleNamespace(data=fake_png, mime_type="image/png")
            )
            return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))])

    fake_client = SimpleNamespace(aio=SimpleNamespace(models=FakeModels()))
    monkeypatch.setattr(media_mod, "_create_genai_client", lambda api_version=None: fake_client)

    # 1. Default Imagen path
    res = await generate_image(
        prompt="Minimalist studio photo of a ceramic mug",
        output_filename="mug.png",
        aspect_ratio="16:9",
        negative_prompt="text, watermark",
        tool_context=ctx,
    )
    assert res["status"] == "success"
    assert res["filename"] == "mug.png"
    assert res["mime_type"] == "image/png"
    assert res["size_bytes"] == len(fake_png)
    assert recorded_calls[0]["fn"] == "generate_images"
    saved = await ctx.load_artifact("mug.png")
    assert saved is not None
    assert saved.inline_data.data == fake_png

    # 2. Gemini native image model path
    res2 = await generate_image(
        prompt="Cyberpunk neon skyline",
        output_filename="skyline.png",
        model="gemini-2.5-flash-image",
        tool_context=ctx,
    )
    assert res2["status"] == "success"
    assert res2["model"] == "gemini-2.5-flash-image"
    assert recorded_calls[1]["fn"] == "generate_content"


@pytest.mark.asyncio
async def test_generate_video_text_and_image_to_video(monkeypatch):
    ctx = _make_tool_context()
    fake_mp4 = b"\x00\x00\x00\x18ftypmp42fakevideo"
    poll_count = 0
    seen_images: list = []

    class FakeModels:
        async def generate_videos(self, **kwargs):
            seen_images.append(kwargs.get("image"))
            return SimpleNamespace(done=False, name="op-1")

    class FakeOperations:
        async def get(self, op):
            nonlocal poll_count
            poll_count += 1
            video_obj = SimpleNamespace(video_bytes=None, mime_type="video/mp4")
            return SimpleNamespace(
                done=True,
                error=None,
                response=SimpleNamespace(generated_videos=[SimpleNamespace(video=video_obj)]),
            )

    class FakeFiles:
        async def download(self, *, file):
            return fake_mp4

    fake_client = SimpleNamespace(
        aio=SimpleNamespace(
            models=FakeModels(),
            operations=FakeOperations(),
            files=FakeFiles(),
        )
    )
    monkeypatch.setattr(media_mod, "_create_genai_client", lambda api_version=None: fake_client)
    monkeypatch.setattr(media_mod, "VIDEO_POLL_INTERVAL_SECONDS", 0.0)

    # 1. Text-to-video
    res = await generate_video(
        prompt="Slow drone pan over misty pine mountains at sunrise",
        output_filename="mountains.mp4",
        aspect_ratio="16:9",
        duration_seconds=6,
        tool_context=ctx,
    )
    assert res["status"] == "success"
    assert res["filename"] == "mountains.mp4"
    assert res["mime_type"] == "video/mp4"
    assert res["duration_seconds"] == 6
    assert poll_count == 1
    assert seen_images[0] is None
    saved = await ctx.load_artifact("mountains.mp4")
    assert saved is not None
    assert saved.inline_data.data == fake_mp4

    # 2. Image-to-video using an existing session image artifact
    await ctx.save_artifact(
        filename="keyframe.png",
        artifact=genai_types.Part(
            inline_data=genai_types.Blob(mime_type="image/png", data=b"\x89PNGframe")
        ),
    )
    res2 = await generate_video(
        prompt="Gentle camera push-in",
        output_filename="animated.mp4",
        reference_image_artifact="keyframe.png",
        tool_context=ctx,
    )
    assert res2["status"] == "success"
    assert seen_images[1] is not None
    assert seen_images[1].image_bytes == b"\x89PNGframe"


@pytest.mark.asyncio
async def test_generate_voice_single_and_multi_speaker(monkeypatch):
    ctx = _make_tool_context()
    # 0.1s of 24kHz 16-bit mono silence
    fake_pcm = b"\x00\x00" * 2400
    captured_configs: list = []

    class FakeModels:
        async def generate_content(self, *, model, contents, config):
            captured_configs.append((contents, config))
            part = SimpleNamespace(
                inline_data=SimpleNamespace(
                    data=fake_pcm,
                    mime_type="audio/L16;codec=pcm;rate=24000",
                )
            )
            return SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))])

    fake_client = SimpleNamespace(aio=SimpleNamespace(models=FakeModels()))
    monkeypatch.setattr(media_mod, "_create_genai_client", lambda api_version=None: fake_client)

    # 1. Single-speaker with style direction
    res = await generate_voice(
        text="Welcome to the ADK Agent Swarm!",
        output_filename="intro.wav",
        voice_name="Puck",
        style_instructions="Speak warmly and clearly",
        tool_context=ctx,
    )
    assert res["status"] == "success"
    assert res["mime_type"] == "audio/wav"
    assert res["voice"] == "Puck"
    assert "Speak warmly and clearly:" in captured_configs[0][0]

    saved = await ctx.load_artifact("intro.wav")
    assert saved is not None
    with wave.open(io.BytesIO(saved.inline_data.data), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 24000
        assert wf.getnframes() == 2400

    # 2. Multi-speaker dialogue
    res2 = await generate_voice(
        text="Host: Hello!\nGuest: Glad to be here.",
        output_filename="podcast.wav",
        speaker_voices={"Host": "Kore", "Guest": "Fenrir"},
        tool_context=ctx,
    )
    assert res2["status"] == "success"
    assert res2["voice"] == {"Host": "Kore", "Guest": "Fenrir"}
    speech_cfg = captured_configs[1][1].speech_config
    assert speech_cfg.multi_speaker_voice_config is not None
    assert len(speech_cfg.multi_speaker_voice_config.speaker_voice_configs) == 2


@pytest.mark.asyncio
async def test_generate_music_lyria_realtime(monkeypatch):
    ctx = _make_tool_context()
    # 48kHz * 2ch * 2bytes = 192,000 bytes/sec; 5 seconds = 960,000 bytes
    one_sec_pcm = b"\x00\x00" * (48000 * 2)
    lifecycle: list[str] = []

    class FakeMusicSession:
        async def __aenter__(self):
            lifecycle.append("enter")
            return self

        async def __aexit__(self, *args):
            lifecycle.append("exit")

        async def set_weighted_prompts(self, *, prompts):
            lifecycle.append(f"prompts:{prompts[0].text}")

        async def set_music_generation_config(self, *, config):
            lifecycle.append(f"config:bpm={config.bpm}")

        async def play(self):
            lifecycle.append("play")

        async def stop(self):
            lifecycle.append("stop")

        async def receive(self):
            for _ in range(6):
                chunk = SimpleNamespace(data=one_sec_pcm)
                yield SimpleNamespace(server_content=SimpleNamespace(audio_chunks=[chunk]))

    class FakeMusicAPI:
        def connect(self, *, model):
            lifecycle.append(f"connect:{model}")
            return FakeMusicSession()

    fake_client = SimpleNamespace(aio=SimpleNamespace(live=SimpleNamespace(music=FakeMusicAPI())))
    monkeypatch.setattr(media_mod, "_create_genai_client", lambda api_version=None: fake_client)

    res = await generate_music(
        prompt="Lo-fi chillhop with warm Rhodes piano",
        output_filename="lofi.wav",
        duration_seconds=5,
        bpm=85,
        density=0.5,
        brightness=0.4,
        tool_context=ctx,
    )
    assert res["status"] == "success"
    assert res["filename"] == "lofi.wav"
    assert res["mime_type"] == "audio/wav"
    assert res["duration_seconds"] == 5.0
    assert "play" in lifecycle
    assert "stop" in lifecycle
    assert "config:bpm=85" in lifecycle

    saved = await ctx.load_artifact("lofi.wav")
    assert saved is not None
    with wave.open(io.BytesIO(saved.inline_data.data), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 48000
        assert wf.getnframes() == 48000 * 5


def test_media_agents_configured_in_swarm_yaml():
    """Verify all 5 multi-media agents load cleanly from swarm_config.yaml with their tools."""
    repo_root = Path(__file__).resolve().parent.parent
    config_path = repo_root / "swarm" / "config" / "swarm_config.yaml"

    registry = SwarmRegistry()
    for t in create_swarm_tools(registry):
        registry.register_tool(t.__name__, t)
    registry.load_from_config(str(config_path))

    expected = {
        "media_producer": {"generate_image", "generate_video", "generate_voice", "generate_music"},
        "image_generator": {"generate_image"},
        "video_generator": {"generate_video", "generate_image"},
        "voice_artist": {"generate_voice"},
        "music_composer": {"generate_music"},
    }

    coordinator = registry.get_agent("coordinator")
    assert coordinator is not None
    sub_names = {a.name for a in coordinator.sub_agents}

    for agent_name, required_tools in expected.items():
        agent = registry.get_agent(agent_name)
        assert agent is not None, f"Missing agent '{agent_name}' in swarm_config.yaml"
        assert agent_name in sub_names
        agent_tool_names = {getattr(t, "__name__", str(t)) for t in agent.tools}
        assert required_tools <= agent_tool_names
        assert "save_file_as_artifact" in agent_tool_names
