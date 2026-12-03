"""LLM provider abstraction: deterministic `MockLLM` (default) and `AnthropicLLM`.

Messages use the Anthropic Messages API block format (text / tool_use /
tool_result dicts) as the neutral format, so the same tool loop drives both.
The `anthropic` SDK is imported lazily so tests and mock mode never need it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.ai import mock
from app.core.config import get_settings
from app.core.errors import ProviderUnavailable

# USD per million tokens (input, output); first-party API list prices.
MODEL_PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: Usage) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens


@dataclass
class LLMResponse:
    assistant_content: list[dict[str, Any]]
    stop_reason: str
    usage: Usage = field(default_factory=Usage)

    @property
    def text(self) -> str:
        return "".join(b.get("text", "") for b in self.assistant_content if b.get("type") == "text")

    @property
    def tool_calls(self) -> list[ToolCall]:
        return [
            ToolCall(id=b["id"], name=b["name"], input=dict(b.get("input") or {}))
            for b in self.assistant_content
            if b.get("type") == "tool_use"
        ]


class LLMProvider(Protocol):
    name: str
    model: str

    def complete(self, *, system: str, messages: list[dict[str, Any]], tools: list[ToolSpec]) -> LLMResponse: ...


def estimate_cost_usd(model: str, usage: Usage) -> float:
    price_in, price_out = MODEL_PRICES.get(model, (0.0, 0.0))
    return round((usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000, 6)


# ------------------------------------------------------------------ mock


class MockLLM:
    """Deterministic rule-based stand-in for an LLM (dev and tests)."""

    name = "mock"
    model = "mock-deterministic-v1"

    def complete(self, *, system: str, messages: list[dict[str, Any]], tools: list[ToolSpec]) -> LLMResponse:
        content = messages[-1]["content"]
        usage = Usage(input_tokens=len(system) // 4 + 50, output_tokens=60)
        results = (
            [b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"]
            if isinstance(content, list)
            else []
        )
        if results:
            reply = mock.compose(self._last_tool(messages), mock.tool_payload(results[0]), messages)
        else:
            step = mock.plan(messages, {t.name for t in tools})
            if not isinstance(step, str):
                name, tool_input = step
                block = {"type": "tool_use", "id": "toolu_mock_1", "name": name, "input": tool_input}
                return LLMResponse([block], "tool_use", usage)
            reply = step
        body = json.dumps({"reply": reply[:4000], "proposed_actions": []})
        return LLMResponse([{"type": "text", "text": body}], "end_turn", usage)

    @staticmethod
    def _last_tool(messages: list[dict[str, Any]]) -> str:
        for msg in reversed(messages):
            if msg["role"] == "assistant" and isinstance(msg["content"], list):
                return next((b["name"] for b in msg["content"] if b.get("type") == "tool_use"), "")
        return ""


# ------------------------------------------------------------------ anthropic


class AnthropicLLM:
    name = "anthropic"

    def __init__(self, *, api_key: str | None, model: str, max_tokens: int, effort: str, server_fallback: bool) -> None:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise ProviderUnavailable("The anthropic package is not installed (pip install '.[ai]')") from exc
        self._anthropic = anthropic
        self._client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self.model = model
        self._max_tokens = max_tokens
        self._effort = effort
        self._server_fallback = server_fallback

    def complete(self, *, system: str, messages: list[dict[str, Any]], tools: list[ToolSpec]) -> LLMResponse:
        anthropic = self._anthropic
        params: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self._max_tokens,
            "system": system,
            "messages": messages,
            "output_config": {"effort": self._effort},
        }
        if tools:
            params["tools"] = [
                {"name": t.name, "description": t.description, "input_schema": t.input_schema} for t in tools
            ]
        try:
            if self._server_fallback:
                response = self._client.beta.messages.create(
                    **params, betas=["server-side-fallback-2026-07-01"], fallbacks="default"
                )
            else:
                response = self._client.messages.create(**params)
        except anthropic.RateLimitError as exc:
            raise ProviderUnavailable("AI assistant is busy; try again shortly") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderUnavailable("AI assistant request failed", {"status": exc.status_code}) from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderUnavailable("AI assistant is unreachable") from exc
        content = [block.model_dump(mode="json", exclude_none=True) for block in response.content]
        usage = Usage(
            input_tokens=getattr(response.usage, "input_tokens", 0) or 0,
            output_tokens=getattr(response.usage, "output_tokens", 0) or 0,
        )
        return LLMResponse(content, response.stop_reason or "end_turn", usage)


def get_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider == "anthropic":
        return AnthropicLLM(
            api_key=settings.anthropic_api_key,
            model=settings.llm_model,
            max_tokens=settings.llm_max_tokens,
            effort=settings.llm_effort,
            server_fallback=settings.llm_server_fallback,
        )
    return MockLLM()
