"""Structured logging with a PHI / secret redaction filter."""

from __future__ import annotations

import contextvars
import json
import logging
import re
from collections.abc import Mapping
from typing import Any

request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)

REDACTED = "[REDACTED]"

SENSITIVE_KEYS = frozenset(
    {
        "medications",
        "medication",
        "conditions",
        "condition",
        "clinician_instructions",
        "password",
        "new_password",
        "password_hash",
        "token",
        "access_token",
        "refresh_token",
        "authorization",
        "api_key",
        "anthropic_api_key",
        "jwt_secret",
        "field_encryption_key",
        "conditions_enc",
        "medications_enc",
        "clinician_instructions_enc",
    }
)

_KEY_ALT = "|".join(sorted((re.escape(k) for k in SENSITIVE_KEYS), key=len, reverse=True))
# key=value, key: value, "key": "value", 'key': 'value'
_KV_PATTERN = re.compile(
    rf"""(?ix)
    (["']?(?:{_KEY_ALT})["']?\s*[:=]\s*)
    (
        "(?:[^"\\]|\\.)*"      # double quoted
      | '(?:[^'\\]|\\.)*'      # single quoted
      | \[[^\]]*\]             # list
      | [^\s,;}}&]+            # bare token
    )
    """
)
_BEARER_PATTERN = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+")
_JWT_PATTERN = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")


def redact_text(text: str) -> str:
    text = _BEARER_PATTERN.sub("Bearer " + REDACTED, text)
    text = _JWT_PATTERN.sub(REDACTED, text)
    return _KV_PATTERN.sub(lambda m: m.group(1) + REDACTED, text)


def redact_value(value: Any, depth: int = 0) -> Any:
    if depth > 6:
        return value
    if isinstance(value, Mapping):
        return {
            k: (REDACTED if str(k).lower() in SENSITIVE_KEYS else redact_value(v, depth + 1))
            for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return type(value)(redact_value(v, depth + 1) for v in value)
    if isinstance(value, str):
        return redact_text(value)
    return value


class RedactionFilter(logging.Filter):
    """Scrubs sensitive keys and token-like strings from every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        # Redact structured args first (keys), then the fully rendered message
        # (patterns), so placeholders and arguments can never leak around it.
        if isinstance(record.msg, Mapping):
            record.msg = redact_value(record.msg)
        if record.args:
            if isinstance(record.args, Mapping):
                record.args = redact_value(record.args)
            else:
                record.args = tuple(redact_value(a) for a in record.args)
        try:
            rendered = record.getMessage()
        except (TypeError, ValueError):
            rendered = str(record.msg)
        record.msg = redact_text(rendered)
        record.args = ()
        for key in list(vars(record)):
            if key.lower() in SENSITIVE_KEYS:
                setattr(record, key, REDACTED)
        return True


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "request_id": getattr(record, "request_id", None),
        }
        if record.exc_info:
            payload["exc_type"] = record.exc_info[0].__name__ if record.exc_info[0] else None
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if any(getattr(h, "_nutrisync", False) for h in root.handlers):
        return
    handler = logging.StreamHandler()
    handler._nutrisync = True  # type: ignore[attr-defined]
    handler.setFormatter(JsonFormatter())
    handler.addFilter(RequestIdFilter())
    handler.addFilter(RedactionFilter())
    root.addHandler(handler)
    root.setLevel(level)
