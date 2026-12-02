"""LLM provider abstraction: deterministic `MockLLM` (default) and `AnthropicLLM`.

Messages use the Anthropic Messages API block format (text / tool_use /
tool_result dicts) as the neutral format, so the same tool loop drives both.
The `anthropic` SDK is imported lazily so tests and mock mode never need it.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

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

_UNTRUSTED = re.compile(r"<untrusted[^>]*>(.*?)</untrusted>", re.DOTALL)


def _tool_payload(block: dict[str, Any]) -> Any:
    content = block.get("content")
    text = content if isinstance(content, str) else "".join(c.get("text", "") for c in content or [])
    m = _UNTRUSTED.search(text)
    try:
        return json.loads(m.group(1) if m else text)
    except (json.JSONDecodeError, TypeError):
        return {}


class MockLLM:
    """Deterministic keyword-driven stand-in for an LLM (dev and tests)."""

    name = "mock"
    model = "mock-deterministic-v1"

    ROUTES: tuple[tuple[tuple[str, ...], str], ...] = (
        (("i ate", "i had", "log ", "drank", "just had", "i've had"), "draft_food_log"),
        (("safe", "allerg", "can i eat"), "check_food_safety"),
        (("suggest", "recommend", "what should i eat", "what to eat", "ideas"), "get_recommendations"),
        (("remaining", "left", "how much", "today", "calories", "protein"), "get_daily_ledger"),
        (("find", "search", "nutrition of", "how many calories in"), "search_foods"),
        (("my profile", "my goal", "my diet"), "get_profile_summary"),
    )

    def complete(self, *, system: str, messages: list[dict[str, Any]], tools: list[ToolSpec]) -> LLMResponse:
        last = messages[-1]
        content = last["content"]
        results = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"] if isinstance(
            content, list
        ) else []
        usage = Usage(input_tokens=len(system) // 4 + 50, output_tokens=60)
        if results:
            names = self._tool_names(messages)
            reply = self._compose(names, [_tool_payload(r) for r in results])
            return LLMResponse([{"type": "text", "text": json.dumps(reply)}], "end_turn", usage)

        text = content if isinstance(content, str) else " ".join(
            b.get("text", "") for b in content if isinstance(b, dict)
        )
        lowered = f" {text.lower()} "
        available = {t.name for t in tools}
        for keywords, tool in self.ROUTES:
            if tool in available and any(k in lowered for k in keywords):
                return LLMResponse(
                    [{"type": "tool_use", "id": "toolu_mock_1", "name": tool, "input": self._input_for(tool, text)}],
                    "tool_use",
                    usage,
                )
        reply = {
            "reply": "I can show what's left in today's targets, suggest meals, check a food against your "
            "allergies, or draft a food log from what you ate.",
            "proposed_actions": [],
        }
        return LLMResponse([{"type": "text", "text": json.dumps(reply)}], "end_turn", usage)

    @staticmethod
    def _tool_names(messages: list[dict[str, Any]]) -> list[str]:
        for msg in reversed(messages):
            if msg["role"] == "assistant" and isinstance(msg["content"], list):
                return [b["name"] for b in msg["content"] if b.get("type") == "tool_use"]
        return []

    @staticmethod
    def _input_for(tool: str, text: str) -> dict[str, Any]:
        if tool == "draft_food_log":
            return {"text": re.sub(r"(?i)^.*?\b(i ate|i had|log|drank|just had|i've had)\b", "", text).strip() or text}
        if tool in ("check_food_safety", "search_foods"):
            words = re.sub(r"(?i)\b(is|are|safe|for|me|can|i|eat|find|search|the|nutrition|of|how|many|calories|in)\b",
                           " ", text)
            query = " ".join(re.sub(r"[^\w\s]", " ", words).split())
            return {"food_name": query} if tool == "check_food_safety" else {"query": query}
        if tool == "get_recommendations":
            return {"limit": 3}
        return {}

    @staticmethod
    def _compose(names: list[str], payloads: list[Any]) -> dict[str, Any]:
        name = names[0] if names else ""
        data = payloads[0] if payloads else {}
        if not isinstance(data, dict):
            data = {}
        if "error" in data:
            reply = f"I couldn't complete that: {data['error']}"
        elif name == "get_daily_ledger":
            rem = data.get("remaining") or {}
            if rem.get("kcal") is None:
                reply = "You don't have targets yet. Complete onboarding to see what's left today."
            else:
                reply = (f"You have about {rem.get('kcal', 0):.0f} kcal and {rem.get('protein_g', 0):.0f} g protein "
                         "left in today's estimated targets.")
        elif name == "get_recommendations":
            items = data.get("items") or []
            if items:
                listed = ", ".join(f"{i['name']} (~{(i.get('kcal') or 0):.0f} kcal)" for i in items)
                reply = f"Some options for {data.get('meal_period', 'your next meal')}: {listed}."
            else:
                reply = "I couldn't find a suitable option right now; consider asking a dietitian."
        elif name == "draft_food_log":
            drafts = data.get("drafts") or []
            reply = (f"I drafted {len(drafts)} item(s): " + ", ".join(d["name"] for d in drafts)
                     + ". Please confirm to log them.") if drafts else "I couldn't match those foods."
        elif name == "check_food_safety":
            reply = data.get("summary") or "I couldn't find that food."
        elif name == "search_foods":
            foods = data.get("foods") or []
            reply = ("I found: " + ", ".join(f["name"] for f in foods) + ".") if foods else "No matching foods."
        elif name == "get_profile_summary":
            reply = f"Your goal is {data.get('goal') or 'not set'} and your diet is {data.get('diet_type') or 'not set'}."
        else:
            reply = "Done."
        return {"reply": reply, "proposed_actions": []}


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
