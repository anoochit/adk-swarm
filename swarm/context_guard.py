"""
Context size guardrails for ADK LlmAgents.

Prevents and gracefully handles Gemini 400 INVALID_ARGUMENT errors when
accumulated conversation history or large tool outputs exceed the model's
1,048,576-token input limit.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from google.adk.agents.context import Context
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

logger = logging.getLogger(__name__)

# Gemini 1M-token limit is 1,048,576 tokens. Using ~4 chars/token heuristic with
# headroom for system instructions, tool schemas, and multimodal/dense tokens.
MAX_INPUT_CHARS = 3_200_000
MAX_PART_CHARS = 40_000
KEEP_RECENT_TURNS = 6
TRUNCATION_MARKER = "\n... [truncated to fit context limit]"


def _estimate_part_chars(part: types.Part) -> int:
    """Estimate character length of a single genai Part."""
    total = 0
    if part.text:
        total += len(part.text)
    if part.function_call:
        total += len(part.function_call.name or "")
        if part.function_call.args:
            total += len(json.dumps(part.function_call.args, default=str))
    if part.function_response:
        total += len(part.function_response.name or "")
        if part.function_response.response:
            total += len(json.dumps(part.function_response.response, default=str))
    return total


def _estimate_content_chars(content: types.Content) -> int:
    """Estimate character length of a Content turn."""
    if not content.parts:
        return 0
    return sum(_estimate_part_chars(p) for p in content.parts)


def _estimate_request_chars(llm_request: LlmRequest) -> int:
    """Estimate total character length of an LlmRequest."""
    total = 0
    if llm_request.config and llm_request.config.system_instruction:
        si = llm_request.config.system_instruction
        if isinstance(si, str):
            total += len(si)
        elif isinstance(si, types.Content):
            total += _estimate_content_chars(si)
    for content in llm_request.contents or []:
        total += _estimate_content_chars(content)
    return total


def _truncate_part(part: types.Part, max_chars: int) -> None:
    """Truncate oversized text or function_response payload in-place."""
    if part.text and len(part.text) > max_chars:
        part.text = part.text[:max_chars] + TRUNCATION_MARKER
    if part.function_response and part.function_response.response:
        serialized = json.dumps(part.function_response.response, default=str)
        if len(serialized) > max_chars:
            part.function_response.response = {
                "result": serialized[:max_chars] + TRUNCATION_MARKER,
                "truncated": True,
            }


def before_model_guard(
    callback_context: Context,
    llm_request: LlmRequest,
) -> LlmResponse | None:
    """Trim oversized LlmRequest contents before sending to the model."""
    total_chars = _estimate_request_chars(llm_request)
    if total_chars <= MAX_INPUT_CHARS or not llm_request.contents:
        return None

    agent_name = getattr(callback_context, "agent_name", "unknown")
    logger.warning(
        "Agent '%s' request size (~%d chars) exceeds budget (%d chars); trimming context.",
        agent_name,
        total_chars,
        MAX_INPUT_CHARS,
    )

    contents = llm_request.contents
    recent_start = max(1, len(contents) - KEEP_RECENT_TURNS)

    # Pass 1: truncate oversized parts in older turns (keep recent turns intact).
    for content in contents[:recent_start]:
        for part in content.parts or []:
            _truncate_part(part, MAX_PART_CHARS)

    total_chars = _estimate_request_chars(llm_request)
    if total_chars <= MAX_INPUT_CHARS:
        return None

    # Pass 2: drop oldest middle turns (index 1..recent_start) until under budget.
    while len(contents) > KEEP_RECENT_TURNS + 1 and _estimate_request_chars(llm_request) > MAX_INPUT_CHARS:
        contents.pop(1)

    # Pass 3: if still over budget, truncate oversized parts in recent turns too.
    if _estimate_request_chars(llm_request) > MAX_INPUT_CHARS:
        for content in contents:
            for part in content.parts or []:
                _truncate_part(part, MAX_PART_CHARS)

    return None


def _is_token_limit_error(error: Exception) -> bool:
    """Return True if error is a 400 INVALID_ARGUMENT token-limit error."""
    msg = str(error).lower()
    is_token_msg = (
        "exceeds the maximum number of tokens" in msg
        or "input token count" in msg
        or "maximum number of tokens allowed" in msg
    )
    if not is_token_msg:
        return False

    code: Any = getattr(error, "code", None)
    if code is not None and int(code) != 400:
        return False
    return True


def on_model_error_guard(
    callback_context: Context,
    llm_request: LlmRequest,
    error: Exception,
) -> LlmResponse | None:
    """Return a graceful LlmResponse when the model rejects an oversized prompt."""
    if not _is_token_limit_error(error):
        return None

    agent_name = getattr(callback_context, "agent_name", "unknown")
    logger.error(
        "Agent '%s' hit model input token limit: %s",
        agent_name,
        error,
    )
    return LlmResponse(
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    text=(
                        "I could not complete this step because the conversation and tool "
                        "outputs exceeded the model's 1,048,576-token input limit. "
                        "Please start a new session or break the task into smaller steps."
                    )
                )
            ],
        )
    )
