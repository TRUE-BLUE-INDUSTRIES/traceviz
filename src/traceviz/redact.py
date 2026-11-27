"""Pattern-based redaction of secrets and PII before a trace is rendered.

This is a best-effort safety net, not a security boundary. It catches common
secret shapes; it cannot catch every encoding. Review output before publishing.
The renderer always redacts, and ``find_pii`` deliberately returns the marker
rather than the raw match, so secrets never appear in the report evidence.
"""
from __future__ import annotations

import copy
import re
from typing import Any

from .model import Trace

# (name, compiled pattern). Order matters: more specific shapes first.
REDACTIONS: list = [
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]{8,}=*", re.IGNORECASE)),
    ("secret_assignment", re.compile(
        r"\b(?:api[_-]?key|token|secret|password|passwd)\s*[=:]\s*[\"']?[^\s\"',;]{4,}",
        re.IGNORECASE)),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("credit_card", re.compile(r"\b(?:\d[ -]*?){13,19}\b")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("ipv4", re.compile(
        r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")),
]


def _marker(name: str) -> str:
    return f"[REDACTED:{name}]"


def redact_text(text: str) -> str:
    """Return *text* with every known secret shape replaced by a marker."""
    if not isinstance(text, str):
        text = str(text)
    for name, pattern in REDACTIONS:
        text = pattern.sub(_marker(name), text)
    return text


def find_pii(text: str) -> list:
    """Return ``[{'name', 'match'}]`` for distinct patterns found.

    ``match`` is always the redaction marker, never the raw secret.
    """
    if not isinstance(text, str):
        text = str(text)
    found = []
    for name, pattern in REDACTIONS:
        if pattern.search(text):
            found.append({"name": name, "match": _marker(name)})
    return found


_SECRET_KEYS = frozenset({
    "api_key", "apikey", "token", "secret", "password", "passwd",
    "authorization", "access_key", "secret_key", "private_key", "credential",
    "credentials", "auth", "bearer",
})


def _value_for_key(key: str, value: Any) -> Any:
    """A value under a secret-named key is sensitive regardless of its shape."""
    if isinstance(key, str) and key.lower().replace("-", "_") in _SECRET_KEYS:
        return _marker("secret_assignment")
    return _redact_value(value)


def _redact_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {k: _value_for_key(k, v) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_value(v) for v in value]
    return value


def redact_trace(trace: Trace) -> Trace:
    """Return a NEW Trace with text values redacted; never mutates *trace*.

    Span ``id`` and ``source`` fields are preserved so citations still resolve.
    """
    new = Trace(steps=copy.deepcopy(trace.steps),
                run_id=trace.run_id, agent=trace.agent, model=trace.model)
    for step in new.steps:
        step.content = redact_text(step.content)
        step.name = redact_text(step.name)
        step.arguments = _redact_value(step.arguments)
        for span in step.spans:
            if isinstance(span, dict):
                for key in ("text", "content", "snippet"):
                    if key in span:
                        span[key] = redact_text(str(span[key]))
        step.citations = [redact_text(c) for c in step.citations]
        step.raw = _redact_value(step.raw)
    return new
