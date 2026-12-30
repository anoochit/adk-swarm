"""
Tests for swarm.context_guard (proactive trimming and 400 token-limit error handling).
"""
import asyncio
from types import SimpleNamespace

from google.adk.agents import Agent
from google.adk.models import BaseLlm, LlmRequest, LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types
from google.genai.errors import ClientError

from swarm.context_guard import (
    MAX_INPUT_CHARS,
    TRUNCATION_MARKER,
    before_model_guard,
    on_model_error_guard,
)


class TokenLimitLlm(BaseLlm):
    """Mock LLM that raises a 400 INVALID_ARGUMENT token-limit ClientError."""

    model: str = "token-limit-model"

    async def generate_content_async(self, request: LlmRequest, stream: bool = False):
        raise ClientError(
            400,
            {
                "error": {
                    "code": 400,
                    "message": (
                        "The input token count exceeds the maximum number of tokens "
                        "allowed (1048576); input token count: 1062224."
                    ),
                    "status": "INVALID_ARGUMENT",
                }
            },
        )
        yield


def _ctx(agent_name: str = "test_agent") -> SimpleNamespace:
    return SimpleNamespace(agent_name=agent_name)


def test_before_model_guard_leaves_normal_request_untouched():
    req = LlmRequest(
        contents=[
            types.Content(role="user", parts=[types.Part(text="Hello")]),
            types.Content(role="model", parts=[types.Part(text="Hi there")]),
        ]
    )
    result = before_model_guard(_ctx(), req)
    assert result is None
    assert len(req.contents) == 2
    assert req.contents[0].parts[0].text == "Hello"
    assert req.contents[1].parts[0].text == "Hi there"


def test_before_model_guard_trims_oversized_request():
    huge_text = "x" * (MAX_INPUT_CHARS // 2 + 200_000)
    contents = [
        types.Content(role="user", parts=[types.Part(text="Initial prompt")]),
        types.Content(role="model", parts=[types.Part(text=huge_text)]),
        types.Content(role="user", parts=[types.Part(text=huge_text)]),
    ]
    # Add 6 recent turns that should be preserved
    for i in range(6):
        contents.append(
            types.Content(role="user", parts=[types.Part(text=f"recent-{i}")])
        )

    req = LlmRequest(contents=contents)
    result = before_model_guard(_ctx(), req)

    assert result is None
    assert req.contents[0].parts[0].text == "Initial prompt"
    assert TRUNCATION_MARKER in req.contents[1].parts[0].text
    assert req.contents[-1].parts[0].text == "recent-5"


def test_on_model_error_guard_handles_token_limit_client_error():
    err = ClientError(
        400,
        {
            "error": {
                "code": 400,
                "message": (
                    "The input token count exceeds the maximum number of tokens "
                    "allowed (1048576); input token count: 1062224."
                ),
                "status": "INVALID_ARGUMENT",
            }
        },
    )
    resp = on_model_error_guard(_ctx(), LlmRequest(), err)
    assert isinstance(resp, LlmResponse)
    assert resp.content is not None
    assert "1,048,576-token input limit" in resp.content.parts[0].text


def test_on_model_error_guard_ignores_other_errors():
    rate_limit = ClientError(
        429,
        {"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}},
    )
    assert on_model_error_guard(_ctx(), LlmRequest(), rate_limit) is None
    assert on_model_error_guard(_ctx(), LlmRequest(), ValueError("unrelated")) is None


def test_agent_with_guards_recovers_from_token_limit_error():
    async def _run() -> str:
        agent = Agent(
            name="guarded_agent",
            model=TokenLimitLlm(),
            instruction="Test",
            before_model_callback=before_model_guard,
            on_model_error_callback=on_model_error_guard,
        )
        runner = InMemoryRunner(agent=agent, app_name="test_context_guard")
        session = await runner.session_service.create_session(
            app_name="test_context_guard", user_id="u1"
        )
        final_text = ""
        async for event in runner.run_async(
            user_id="u1",
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text="hi")]),
        ):
            if event.content and event.content.parts:
                for p in event.content.parts:
                    if p.text:
                        final_text += p.text
        return final_text

    text = asyncio.run(_run())
    assert "1,048,576-token input limit" in text
