"""Multi-media generation tools: image, video, voice (TTS), and music.

All tools use the Google GenAI SDK (`google-genai`) authenticated via
`GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and persist generated binary media
directly as versioned ADK session artifacts.
"""

from __future__ import annotations

import asyncio
import io
import os
from pathlib import Path
import re
from typing import Any
import wave

from google import genai
from google.adk.tools import ToolContext
from google.genai import types as genai_types

DEFAULT_IMAGE_MODEL = "imagen-4.0-generate-001"
DEFAULT_VIDEO_MODEL = "veo-3.0-generate-001"
DEFAULT_VOICE_MODEL = "gemini-2.5-flash-preview-tts"
DEFAULT_MUSIC_MODEL = "models/lyria-realtime-exp"

VALID_IMAGE_ASPECT_RATIOS = frozenset({"1:1", "3:4", "4:3", "9:16", "16:9"})
VALID_VIDEO_ASPECT_RATIOS = frozenset({"16:9", "9:16"})

# Gemini TTS returns 24 kHz, 16-bit signed little-endian mono PCM.
TTS_PCM_SAMPLE_RATE = 24000
TTS_PCM_CHANNELS = 1
TTS_PCM_SAMPLE_WIDTH = 2

# Lyria RealTime streams 48 kHz, 16-bit signed little-endian stereo PCM.
LYRIA_PCM_SAMPLE_RATE = 48000
LYRIA_PCM_CHANNELS = 2
LYRIA_PCM_SAMPLE_WIDTH = 2

VIDEO_POLL_INTERVAL_SECONDS = 10.0
VIDEO_POLL_TIMEOUT_SECONDS = 600.0


def _validate_filename(name: str, param_name: str = "output_filename") -> str:
    """Reject empty filenames or path traversal sequences."""
    cleaned = name.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or ".." in cleaned:
        raise ValueError(
            f"Invalid {param_name} '{name}': must be a plain filename without path separators."
        )
    return cleaned


def _get_api_key() -> str | None:
    """Resolve Gemini API key from standard environment variables."""
    return (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
        or None
    )


def _create_genai_client(api_version: str | None = None) -> genai.Client:
    """Construct a Google GenAI client using GEMINI_API_KEY / GOOGLE_API_KEY."""
    api_key = _get_api_key()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY (or GOOGLE_API_KEY) environment variable is not set."
        )
    kwargs: dict[str, Any] = {"api_key": api_key}
    if api_version:
        kwargs["http_options"] = {"api_version": api_version}
    return genai.Client(**kwargs)


def _pcm_to_wav(
    pcm_data: bytes,
    sample_rate: int,
    channels: int = 1,
    sample_width: int = 2,
) -> bytes:
    """Wrap raw signed little-endian PCM audio bytes in a standard RIFF WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_data)
    return buf.getvalue()


def _parse_pcm_rate(mime_type: str | None, default_rate: int) -> int:
    """Extract sample rate from a MIME type like 'audio/L16;codec=pcm;rate=24000'."""
    if not mime_type:
        return default_rate
    match = re.search(r"rate=(\d+)", mime_type)
    if match:
        try:
            rate = int(match.group(1))
            if 8000 <= rate <= 192000:
                return rate
        except ValueError:
            pass
    return default_rate


def _image_mime_for_filename(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "image/png"


async def generate_image(
    prompt: str,
    output_filename: str = "generated_image.png",
    aspect_ratio: str = "1:1",
    negative_prompt: str | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Generates an image from a text prompt and saves it as a versioned session artifact.

    Uses Google Imagen (`imagen-4.0-generate-001` by default, overridable via
    `MEDIA_IMAGE_MODEL`) or Gemini native image generation when a `gemini-*`
    model is specified.

    Args:
        prompt: Detailed visual description of the image to generate.
        output_filename: Artifact filename for the saved image (default: 'generated_image.png').
        aspect_ratio: Output aspect ratio: '1:1', '3:4', '4:3', '9:16', or '16:9'.
        negative_prompt: Optional elements to exclude from the image (Imagen models).
        model: Optional model override (e.g. 'imagen-4.0-generate-001' or 'gemini-2.5-flash-image').
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to save image artifact."}

    cleaned_prompt = prompt.strip()
    if not cleaned_prompt:
        return {"status": "error", "message": "Image prompt cannot be empty."}

    try:
        out_name = _validate_filename(output_filename, "output_filename")
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    if aspect_ratio not in VALID_IMAGE_ASPECT_RATIOS:
        return {
            "status": "error",
            "message": (
                f"Invalid aspect_ratio '{aspect_ratio}'. "
                f"Must be one of: {', '.join(sorted(VALID_IMAGE_ASPECT_RATIOS))}."
            ),
        }

    resolved_model = (
        (model or "").strip()
        or os.environ.get("MEDIA_IMAGE_MODEL", "").strip()
        or DEFAULT_IMAGE_MODEL
    )

    try:
        client = _create_genai_client()
        image_bytes: bytes | None = None
        mime_type = _image_mime_for_filename(out_name)

        if resolved_model.startswith("gemini"):
            response = await client.aio.models.generate_content(
                model=resolved_model,
                contents=cleaned_prompt,
                config=genai_types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                ),
            )
            candidates = getattr(response, "candidates", None) or []
            for cand in candidates:
                content = getattr(cand, "content", None)
                parts = getattr(content, "parts", None) or []
                for part in parts:
                    inline = getattr(part, "inline_data", None)
                    if inline and inline.data and (inline.mime_type or "").startswith("image/"):
                        image_bytes = inline.data
                        mime_type = inline.mime_type or mime_type
                        break
                if image_bytes:
                    break
        else:
            cfg_kwargs: dict[str, Any] = {
                "number_of_images": 1,
                "aspect_ratio": aspect_ratio,
                "output_mime_type": mime_type,
            }
            if negative_prompt and negative_prompt.strip():
                cfg_kwargs["negative_prompt"] = negative_prompt.strip()

            response = await client.aio.models.generate_images(
                model=resolved_model,
                prompt=cleaned_prompt,
                config=genai_types.GenerateImagesConfig(**cfg_kwargs),
            )
            generated = getattr(response, "generated_images", None) or []
            if generated and getattr(generated[0], "image", None):
                img_obj = generated[0].image
                image_bytes = getattr(img_obj, "image_bytes", None)
                if getattr(img_obj, "mime_type", None):
                    mime_type = img_obj.mime_type

        if not image_bytes:
            return {
                "status": "error",
                "message": f"Model '{resolved_model}' returned no image data.",
            }

        part = genai_types.Part(
            inline_data=genai_types.Blob(mime_type=mime_type, data=image_bytes)
        )
        version = await tool_context.save_artifact(filename=out_name, artifact=part)

        return {
            "status": "success",
            "message": f"Generated image saved as artifact '{out_name}'.",
            "filename": out_name,
            "version": version,
            "mime_type": mime_type,
            "size_bytes": len(image_bytes),
            "aspect_ratio": aspect_ratio,
            "model": resolved_model,
        }
    except Exception as e:
        return {"status": "error", "message": f"Image generation failed: {e!s}"}


async def generate_video(
    prompt: str,
    output_filename: str = "generated_video.mp4",
    aspect_ratio: str = "16:9",
    duration_seconds: int = 8,
    reference_image_artifact: str | None = None,
    negative_prompt: str | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Generates a short video clip (text-to-video or image-to-video) and saves it as a session artifact.

    Uses Google Veo (`veo-3.0-generate-001` by default, overridable via
    `MEDIA_VIDEO_MODEL`). Polls the long-running generation operation until
    completion and persists the resulting MP4 video as a versioned session artifact.

    Args:
        prompt: Detailed scene, camera motion, lighting, and action description.
        output_filename: Artifact filename for the saved video (default: 'generated_video.mp4').
        aspect_ratio: Video aspect ratio: '16:9' (landscape) or '9:16' (vertical/shorts).
        duration_seconds: Target clip duration in seconds (clamped between 4 and 8).
        reference_image_artifact: Optional session image artifact filename to animate (image-to-video).
        negative_prompt: Optional elements to avoid in the generated video.
        model: Optional Veo model override (e.g. 'veo-3.0-generate-001', 'veo-3.0-fast-generate-001').
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to save video artifact."}

    cleaned_prompt = prompt.strip()
    if not cleaned_prompt:
        return {"status": "error", "message": "Video prompt cannot be empty."}

    try:
        out_name = _validate_filename(output_filename, "output_filename")
        ref_name = (
            _validate_filename(reference_image_artifact, "reference_image_artifact")
            if reference_image_artifact
            else None
        )
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    if aspect_ratio not in VALID_VIDEO_ASPECT_RATIOS:
        return {
            "status": "error",
            "message": (
                f"Invalid aspect_ratio '{aspect_ratio}'. "
                f"Must be one of: {', '.join(sorted(VALID_VIDEO_ASPECT_RATIOS))}."
            ),
        }

    clamped_duration = max(4, min(int(duration_seconds), 8))
    resolved_model = (
        (model or "").strip()
        or os.environ.get("MEDIA_VIDEO_MODEL", "").strip()
        or DEFAULT_VIDEO_MODEL
    )

    try:
        reference_image: genai_types.Image | None = None
        if ref_name:
            ref_part = await tool_context.load_artifact(filename=ref_name)
            if not ref_part or not ref_part.inline_data or not ref_part.inline_data.data:
                return {
                    "status": "error",
                    "message": f"Reference image artifact '{ref_name}' not found or empty.",
                }
            reference_image = genai_types.Image(
                image_bytes=ref_part.inline_data.data,
                mime_type=ref_part.inline_data.mime_type or _image_mime_for_filename(ref_name),
            )

        client = _create_genai_client()
        cfg_kwargs: dict[str, Any] = {
            "aspect_ratio": aspect_ratio,
            "duration_seconds": clamped_duration,
            "number_of_videos": 1,
        }
        if negative_prompt and negative_prompt.strip():
            cfg_kwargs["negative_prompt"] = negative_prompt.strip()

        gen_kwargs: dict[str, Any] = {
            "model": resolved_model,
            "prompt": cleaned_prompt,
            "config": genai_types.GenerateVideosConfig(**cfg_kwargs),
        }
        if reference_image is not None:
            gen_kwargs["image"] = reference_image

        operation = await client.aio.models.generate_videos(**gen_kwargs)

        elapsed = 0.0
        while not getattr(operation, "done", False):
            if elapsed >= VIDEO_POLL_TIMEOUT_SECONDS:
                return {
                    "status": "error",
                    "message": f"Video generation timed out after {int(VIDEO_POLL_TIMEOUT_SECONDS)}s.",
                }
            await asyncio.sleep(VIDEO_POLL_INTERVAL_SECONDS)
            elapsed += VIDEO_POLL_INTERVAL_SECONDS
            operation = await client.aio.operations.get(operation)

        op_error = getattr(operation, "error", None)
        if op_error:
            return {"status": "error", "message": f"Video generation operation failed: {op_error}"}

        response = getattr(operation, "response", None) or getattr(operation, "result", None)
        generated_videos = getattr(response, "generated_videos", None) or []
        if not generated_videos or not getattr(generated_videos[0], "video", None):
            return {
                "status": "error",
                "message": f"Model '{resolved_model}' returned no video output.",
            }

        video_obj = generated_videos[0].video
        video_bytes = getattr(video_obj, "video_bytes", None)
        if not video_bytes:
            video_bytes = await client.aio.files.download(file=video_obj)

        if not video_bytes:
            return {
                "status": "error",
                "message": "Failed to download generated video bytes.",
            }

        mime_type = getattr(video_obj, "mime_type", None) or "video/mp4"
        part = genai_types.Part(
            inline_data=genai_types.Blob(mime_type=mime_type, data=video_bytes)
        )
        version = await tool_context.save_artifact(filename=out_name, artifact=part)

        return {
            "status": "success",
            "message": f"Generated video saved as artifact '{out_name}'.",
            "filename": out_name,
            "version": version,
            "mime_type": mime_type,
            "size_bytes": len(video_bytes),
            "aspect_ratio": aspect_ratio,
            "duration_seconds": clamped_duration,
            "model": resolved_model,
        }
    except Exception as e:
        return {"status": "error", "message": f"Video generation failed: {e!s}"}


async def generate_voice(
    text: str,
    output_filename: str = "generated_voice.wav",
    voice_name: str = "Kore",
    speaker_voices: dict[str, str] | None = None,
    style_instructions: str | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Synthesizes speech (single-speaker or multi-speaker) and saves it as a WAV session artifact.

    Uses Gemini TTS (`gemini-2.5-flash-preview-tts` by default, overridable via
    `MEDIA_VOICE_MODEL`). Supports expressive style directions and multi-speaker
    dialogue scripts (e.g. `speaker_voices={"Host": "Kore", "Guest": "Puck"}`).

    Args:
        text: The script or dialogue to speak aloud.
        output_filename: Artifact filename for the saved audio (default: 'generated_voice.wav').
        voice_name: Prebuilt Gemini voice name for single-speaker mode (e.g. 'Kore', 'Puck',
            'Charon', 'Fenrir', 'Aoede', 'Leda', 'Orus', 'Zephyr').
        speaker_voices: Optional mapping of speaker names to prebuilt voice names for
            multi-speaker dialogue (must match speaker labels in `text`).
        style_instructions: Optional delivery direction (e.g. 'Speak warmly and excitedly').
        model: Optional TTS model override (default: 'gemini-2.5-flash-preview-tts').
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to save voice artifact."}

    cleaned_text = text.strip()
    if not cleaned_text:
        return {"status": "error", "message": "Voice text cannot be empty."}

    try:
        out_name = _validate_filename(output_filename, "output_filename")
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    resolved_model = (
        (model or "").strip()
        or os.environ.get("MEDIA_VOICE_MODEL", "").strip()
        or DEFAULT_VOICE_MODEL
    )

    prompt_content = (
        f"{style_instructions.strip()}:\n{cleaned_text}"
        if style_instructions and style_instructions.strip()
        else cleaned_text
    )

    try:
        if speaker_voices:
            speaker_configs = [
                genai_types.SpeakerVoiceConfig(
                    speaker=speaker,
                    voice_config=genai_types.VoiceConfig(
                        prebuilt_voice_config=genai_types.PrebuiltVoiceConfig(
                            voice_name=v_name
                        )
                    ),
                )
                for speaker, v_name in speaker_voices.items()
            ]
            speech_config = genai_types.SpeechConfig(
                multi_speaker_voice_config=genai_types.MultiSpeakerVoiceConfig(
                    speaker_voice_configs=speaker_configs
                )
            )
        else:
            speech_config = genai_types.SpeechConfig(
                voice_config=genai_types.VoiceConfig(
                    prebuilt_voice_config=genai_types.PrebuiltVoiceConfig(
                        voice_name=voice_name.strip() or "Kore"
                    )
                )
            )

        client = _create_genai_client()
        response = await client.aio.models.generate_content(
            model=resolved_model,
            contents=prompt_content,
            config=genai_types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=speech_config,
            ),
        )

        audio_chunks: list[bytes] = []
        raw_mime: str | None = None
        candidates = getattr(response, "candidates", None) or []
        for cand in candidates:
            content = getattr(cand, "content", None)
            parts = getattr(content, "parts", None) or []
            for part in parts:
                inline = getattr(part, "inline_data", None)
                if inline and inline.data:
                    audio_chunks.append(inline.data)
                    if not raw_mime and inline.mime_type:
                        raw_mime = inline.mime_type

        if not audio_chunks:
            return {
                "status": "error",
                "message": f"Model '{resolved_model}' returned no audio data.",
            }

        raw_audio = b"".join(audio_chunks)
        if not raw_mime or "pcm" in raw_mime.lower() or "l16" in raw_mime.lower():
            sample_rate = _parse_pcm_rate(raw_mime, TTS_PCM_SAMPLE_RATE)
            final_bytes = _pcm_to_wav(
                raw_audio,
                sample_rate=sample_rate,
                channels=TTS_PCM_CHANNELS,
                sample_width=TTS_PCM_SAMPLE_WIDTH,
            )
            final_mime = "audio/wav"
        else:
            final_bytes = raw_audio
            final_mime = raw_mime

        part = genai_types.Part(
            inline_data=genai_types.Blob(mime_type=final_mime, data=final_bytes)
        )
        version = await tool_context.save_artifact(filename=out_name, artifact=part)

        return {
            "status": "success",
            "message": f"Generated voice audio saved as artifact '{out_name}'.",
            "filename": out_name,
            "version": version,
            "mime_type": final_mime,
            "size_bytes": len(final_bytes),
            "voice": speaker_voices if speaker_voices else (voice_name.strip() or "Kore"),
            "model": resolved_model,
        }
    except Exception as e:
        return {"status": "error", "message": f"Voice generation failed: {e!s}"}


async def generate_music(
    prompt: str,
    output_filename: str = "generated_music.wav",
    duration_seconds: int = 15,
    bpm: int | None = None,
    density: float | None = None,
    brightness: float | None = None,
    model: str | None = None,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Generates an instrumental music track and saves it as a WAV session artifact.

    Uses Google Lyria RealTime (`models/lyria-realtime-exp` by default,
    overridable via `MEDIA_MUSIC_MODEL`), captures `duration_seconds` of 48 kHz
    stereo PCM audio, wraps it as a standard WAV file, and persists it as a
    versioned session artifact.

    Args:
        prompt: Musical description including genre, instruments, mood, and tempo feel
            (e.g. 'Warm lo-fi hip-hop beat with Rhodes piano and vinyl crackle').
        output_filename: Artifact filename for the saved audio (default: 'generated_music.wav').
        duration_seconds: Target track length in seconds (clamped between 5 and 60).
        bpm: Optional tempo in beats per minute (60 to 200).
        density: Optional note/instrument density from 0.0 (sparse) to 1.0 (dense).
        brightness: Optional tonal brightness from 0.0 (warm/dark) to 1.0 (bright).
        model: Optional Lyria model override (default: 'models/lyria-realtime-exp').
    """
    if not tool_context:
        return {"status": "error", "message": "No tool context available to save music artifact."}

    cleaned_prompt = prompt.strip()
    if not cleaned_prompt:
        return {"status": "error", "message": "Music prompt cannot be empty."}

    try:
        out_name = _validate_filename(output_filename, "output_filename")
    except ValueError as e:
        return {"status": "error", "message": str(e)}

    clamped_duration = max(5, min(int(duration_seconds), 60))
    resolved_model = (
        (model or "").strip()
        or os.environ.get("MEDIA_MUSIC_MODEL", "").strip()
        or DEFAULT_MUSIC_MODEL
    )

    cfg_kwargs: dict[str, Any] = {}
    if bpm is not None:
        cfg_kwargs["bpm"] = max(60, min(int(bpm), 200))
    if density is not None:
        cfg_kwargs["density"] = max(0.0, min(float(density), 1.0))
    if brightness is not None:
        cfg_kwargs["brightness"] = max(0.0, min(float(brightness), 1.0))

    bytes_per_second = LYRIA_PCM_SAMPLE_RATE * LYRIA_PCM_CHANNELS * LYRIA_PCM_SAMPLE_WIDTH
    target_bytes = clamped_duration * bytes_per_second

    try:
        client = _create_genai_client(api_version="v1alpha")
        pcm_buffer = bytearray()

        async with client.aio.live.music.connect(model=resolved_model) as session:
            await session.set_weighted_prompts(
                prompts=[genai_types.WeightedPrompt(text=cleaned_prompt, weight=1.0)]
            )
            if cfg_kwargs:
                await session.set_music_generation_config(
                    config=genai_types.LiveMusicGenerationConfig(**cfg_kwargs)
                )
            await session.play()

            async for message in session.receive():
                server_content = getattr(message, "server_content", None)
                chunks = getattr(server_content, "audio_chunks", None) or []
                for chunk in chunks:
                    data = getattr(chunk, "data", None)
                    if data:
                        pcm_buffer.extend(data)
                if len(pcm_buffer) >= target_bytes:
                    break

            await session.stop()

        if not pcm_buffer:
            return {
                "status": "error",
                "message": f"Model '{resolved_model}' returned no music audio chunks.",
            }

        trimmed_pcm = bytes(pcm_buffer[:target_bytes])
        wav_bytes = _pcm_to_wav(
            trimmed_pcm,
            sample_rate=LYRIA_PCM_SAMPLE_RATE,
            channels=LYRIA_PCM_CHANNELS,
            sample_width=LYRIA_PCM_SAMPLE_WIDTH,
        )
        actual_duration = round(len(trimmed_pcm) / bytes_per_second, 2)

        part = genai_types.Part(
            inline_data=genai_types.Blob(mime_type="audio/wav", data=wav_bytes)
        )
        version = await tool_context.save_artifact(filename=out_name, artifact=part)

        return {
            "status": "success",
            "message": f"Generated music track saved as artifact '{out_name}'.",
            "filename": out_name,
            "version": version,
            "mime_type": "audio/wav",
            "size_bytes": len(wav_bytes),
            "duration_seconds": actual_duration,
            "model": resolved_model,
        }
    except Exception as e:
        return {"status": "error", "message": f"Music generation failed: {e!s}"}
