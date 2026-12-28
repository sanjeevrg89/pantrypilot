"""Shared pytest fixtures: isolated SQLite DB, telemetry reset, and FakeLlm."""

from __future__ import annotations

import os
from collections import deque
from collections.abc import AsyncGenerator, Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import PrivateAttr

from pantrypilot.config import Settings, reset_settings_cache
from pantrypilot.observability.telemetry import metrics_registry
from pantrypilot.store import PantryStore, reset_store_singleton

os.environ.setdefault("PANTRYPILOT_ENABLE_MCP", "false")
os.environ.setdefault("PANTRYPILOT_OTEL_EXPORTER", "none")
os.environ.setdefault("PANTRYPILOT_SESSION_BACKEND", "in_memory")


class ScriptedLlm(BaseLlm):
    """Deterministic offline BaseLlm returning queued or handler-generated responses."""

    model: str = "fake-gemini-2.5-flash"
    _handler: Callable[[LlmRequest], LlmResponse] | None = PrivateAttr(default=None)
    _queue: deque[LlmResponse] = PrivateAttr(default_factory=deque)
    _requests: list[LlmRequest] = PrivateAttr(default_factory=list)

    def __init__(
        self,
        responses: list[LlmResponse] | None = None,
        handler: Callable[[LlmRequest], LlmResponse] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._handler = handler
        self._queue = deque(responses or [])
        self._requests = []

    @property
    def requests(self) -> list[LlmRequest]:
        return self._requests

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"fake-.*"]

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        self._requests.append(llm_request)
        if self._handler is not None:
            response = self._handler(llm_request)
        elif self._queue:
            response = self._queue.popleft()
        else:
            response = text_response("No scripted response remaining.")
        yield response


def text_response(
    text: str,
    *,
    prompt_tokens: int = 12,
    output_tokens: int = 8,
) -> LlmResponse:
    """Create a synthetic model text response with token usage metadata."""
    return LlmResponse(
        content=types.Content(role="model", parts=[types.Part.from_text(text=text)]),
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=prompt_tokens,
            candidates_token_count=output_tokens,
            total_token_count=prompt_tokens + output_tokens,
        ),
    )


def function_call_response(
    name: str,
    args: dict[str, Any] | None = None,
    *,
    call_id: str | None = None,
) -> LlmResponse:
    """Create a synthetic model tool-call response."""
    part = types.Part.from_function_call(name=name, args=args or {})
    if call_id is not None and part.function_call is not None:
        part.function_call.id = call_id
    return LlmResponse(
        content=types.Content(role="model", parts=[part]),
        usage_metadata=types.GenerateContentResponseUsageMetadata(
            prompt_token_count=10,
            candidates_token_count=6,
            total_token_count=16,
        ),
    )


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Settings]:
    """Provide an isolated synthetic SQLite DB and fresh Settings per test."""
    db_path = tmp_path / "pantry.db"
    session_path = tmp_path / "sessions.db"
    monkeypatch.setenv("PANTRYPILOT_DB_PATH", str(db_path))
    monkeypatch.setenv("PANTRYPILOT_SESSION_BACKEND", "sqlite")
    monkeypatch.setenv("PANTRYPILOT_SESSION_DB_URL", f"sqlite:///{session_path}")
    monkeypatch.setenv("PANTRYPILOT_ENABLE_MCP", "false")
    monkeypatch.setenv("PANTRYPILOT_OTEL_EXPORTER", "none")
    monkeypatch.setenv("PANTRYPILOT_HITL_ORDER_THRESHOLD_USD", "35.0")
    monkeypatch.setenv("PANTRYPILOT_LOG_FORMAT", "text")
    reset_settings_cache()
    reset_store_singleton()
    metrics_registry.reset()

    store = PantryStore(db_path)
    store.seed_if_empty()
    settings = Settings()
    yield settings

    reset_settings_cache()
    reset_store_singleton()
    metrics_registry.reset()
