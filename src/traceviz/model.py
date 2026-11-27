"""Trace model: the tracegate JSONL format, parsed without third-party code.

A trace is one JSON object per line. Steps have a ``type`` and a small set of
optional fields; unknown keys are preserved in ``raw`` rather than rejected,
so a producer can add metadata without breaking consumers.

This module deliberately never calls ``os.stat``/``Path.is_file`` on a raw
JSONL string. On POSIX, stat-ing a multi-line string raises OSError
(ENAMETOOLONG) instead of returning False; treating text as a possible path
corrupts valid traces. Text parsing and file loading are separate entry
points.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Union


class TraceError(Exception):
    """Raised when a trace cannot be parsed or is structurally invalid."""


STEP_TYPES = frozenset({
    "user", "retrieval", "tool_call", "tool_result", "assistant",
    "usage", "meta", "error",
})

_KNOWN_FIELDS = frozenset({
    "type", "content", "name", "arguments", "spans", "citations",
    "prompt_tokens", "completion_tokens", "latency_ms", "cost_usd",
})


@dataclass
class Step:
    type: str
    content: str = ""
    name: str = ""
    arguments: dict = field(default_factory=dict)
    spans: list = field(default_factory=list)
    citations: list = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0
    raw: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.type not in STEP_TYPES:
            raise TraceError(f"invalid step type: {self.type!r}")

    def to_dict(self) -> dict:
        out: dict = {"type": self.type}
        if self.content:
            out["content"] = self.content
        if self.name:
            out["name"] = self.name
        if self.arguments:
            out["arguments"] = self.arguments
        if self.spans:
            out["spans"] = self.spans
        if self.citations:
            out["citations"] = self.citations
        for key in ("prompt_tokens", "completion_tokens", "latency_ms", "cost_usd"):
            value = getattr(self, key)
            if value:
                out[key] = value
        out.update(self.raw)
        return out

    @classmethod
    def from_dict(cls, data: Any) -> "Step":
        if not isinstance(data, dict):
            raise TraceError("each step must be a JSON object")
        if "type" not in data or not isinstance(data["type"], str):
            raise TraceError("step is missing a string 'type'")
        raw = {k: v for k, v in data.items() if k not in _KNOWN_FIELDS}
        kwargs: dict = {"type": data["type"], "raw": raw}
        if "content" in data:
            kwargs["content"] = str(data["content"])
        if "name" in data:
            kwargs["name"] = str(data["name"])
        if "arguments" in data:
            value = data["arguments"]
            kwargs["arguments"] = dict(value) if isinstance(value, dict) else {"value": value}
        if "spans" in data:
            value = data["spans"]
            kwargs["spans"] = list(value) if isinstance(value, list) else [value]
        if "citations" in data:
            value = data["citations"]
            if isinstance(value, list):
                kwargs["citations"] = [str(v) for v in value]
            elif value:
                kwargs["citations"] = [str(value)]
        for key in ("prompt_tokens", "completion_tokens", "latency_ms"):
            if key in data:
                try:
                    kwargs[key] = int(data[key] or 0)
                except (TypeError, ValueError):
                    raise TraceError(f"step field {key!r} is not an integer") from None
        if "cost_usd" in data:
            try:
                kwargs["cost_usd"] = float(data["cost_usd"] or 0.0)
            except (TypeError, ValueError):
                raise TraceError("step field 'cost_usd' is not a number") from None
        return cls(**kwargs)


@dataclass
class Trace:
    steps: list = field(default_factory=list)
    run_id: str = ""
    agent: str = ""
    model: str = ""

    @classmethod
    def from_jsonl(cls, text: str) -> "Trace":
        """Parse JSONL *text*. Never treats the text as a filesystem path."""
        steps: list = []
        meta: dict = {}
        for lineno, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                data = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise TraceError(f"line {lineno}: invalid JSON: {exc}") from exc
            if not isinstance(data, dict):
                raise TraceError(f"line {lineno}: step must be a JSON object")
            if data.get("type") == "meta":
                for key in ("run_id", "agent", "model"):
                    if key in data:
                        meta[key] = str(data[key])
                continue
            try:
                steps.append(Step.from_dict(data))
            except TraceError as exc:
                raise TraceError(f"line {lineno}: {exc}") from exc
        return cls(steps=steps, **meta)

    @classmethod
    def load(cls, path: Union[str, os.PathLike]) -> "Trace":
        try:
            text = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            raise TraceError(f"cannot read trace file {path}: {exc}") from exc
        return cls.from_jsonl(text)

    def to_jsonl(self) -> str:
        lines = []
        meta = {}
        for key in ("run_id", "agent", "model"):
            value = getattr(self, key)
            if value:
                meta[key] = value
        if meta:
            lines.append(json.dumps({"type": "meta", **meta}, ensure_ascii=False))
        lines.extend(json.dumps(s.to_dict(), ensure_ascii=False) for s in self.steps)
        return "\n".join(lines) + ("\n" if lines else "")

    def save(self, path: Union[str, os.PathLike]) -> None:
        Path(path).write_text(self.to_jsonl(), encoding="utf-8")

    @property
    def step_count(self) -> int:
        return len(self.steps)

    @property
    def tool_calls(self) -> list:
        return [s for s in self.steps if s.type == "tool_call"]

    @property
    def assistant_steps(self) -> list:
        return [s for s in self.steps if s.type == "assistant"]

    @property
    def retrieval_spans(self) -> list:
        spans = []
        for step in self.steps:
            if step.type == "retrieval":
                spans.extend(step.spans)
        return spans

    @property
    def total_tokens(self) -> int:
        return sum(s.prompt_tokens + s.completion_tokens for s in self.steps)

    @property
    def total_latency_ms(self) -> int:
        return sum(s.latency_ms for s in self.steps)

    @property
    def total_cost_usd(self) -> float:
        return sum(s.cost_usd for s in self.steps)
