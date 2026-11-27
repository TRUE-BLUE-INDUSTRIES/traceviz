"""Render a trace into a single, self-contained HTML file.

The output has no external assets (no CDN, no remote fonts, no images), so it
can be attached to a CI run or opened with no network. All text is HTML-escaped
and all known secret shapes are redacted before rendering.

This is a reporting tool, not an evaluator: the optional budget caps only
decorate the report. Verdicts come from tracegate.
"""
from __future__ import annotations

import html
import json
from dataclasses import dataclass
from typing import Any, Optional

from .model import Trace
from .redact import redact_trace


class RenderError(Exception):
    """Raised when a report cannot be produced."""


@dataclass
class BudgetCaps:
    """Optional caps, used only to draw budget bars in the report."""
    max_steps: Optional[int] = None
    max_tokens: Optional[int] = None
    max_latency_ms: Optional[int] = None
    max_cost_usd: Optional[float] = None

    @classmethod
    def from_suite(cls, suite: Any) -> "BudgetCaps":
        """Extract budget caps from a tracegate suite dict (or its JSON path)."""
        if isinstance(suite, (str, bytes)) or hasattr(suite, "__fspath__"):
            import os
            from pathlib import Path
            if isinstance(suite, bytes):
                suite = suite.decode("utf-8")
            if hasattr(suite, "__fspath__"):
                suite = os.fspath(suite)
            # A short, newline-free string that names a file is a path.
            try:
                if "\n" not in suite and len(suite) <= 4096 and os.path.isfile(suite):
                    suite = json.loads(Path(suite).read_text(encoding="utf-8"))
                else:
                    suite = json.loads(suite)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                raise RenderError(f"cannot read suite: {exc}") from exc
        if not isinstance(suite, dict):
            raise RenderError("suite must be a JSON object")
        caps = cls()
        for gate in suite.get("gates", []):
            if not isinstance(gate, dict) or not gate.get("enabled", True):
                continue
            params = gate.get("params", {}) or {}
            if gate.get("type") == "budget":
                for key in ("max_steps", "max_tokens", "max_latency_ms", "max_cost_usd"):
                    if key in params and params[key] is not None:
                        setattr(caps, key, params[key])
            elif gate.get("type") == "max_steps" and params.get("count") is not None:
                caps.max_steps = params["count"]
        return caps


_CSS = """
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
body { margin: 0; padding: 2rem 1.25rem 4rem; font-family: ui-monospace,
  SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  font-size: 14px; line-height: 1.55; background: #0f1115; color: #e6e8ec; }
.wrap { max-width: 980px; margin: 0 auto; }
h1 { font-size: 1.35rem; margin: 0 0 .25rem; letter-spacing: -.02em; }
.sub { color: #9aa1ad; margin: 0 0 1.5rem; font-size: .85rem; }
.card { border: 1px solid #2a2f3a; border-radius: 10px;
  background: #161a21; padding: 1rem 1.1rem; margin: 0 0 1.25rem; }
.card h2 { font-size: .8rem; text-transform: uppercase; letter-spacing: .12em;
  color: #9aa1ad; margin: 0 0 .85rem; font-weight: 600; }
.kv { display: flex; flex-wrap: wrap; gap: .4rem 1.75rem; }
.kv div { min-width: 130px; }
.kv .k { color: #9aa1ad; font-size: .75rem; display: block; }
.kv .v { font-size: 1rem; }
.bar { margin: .55rem 0; }
.bar .lab { display: flex; justify-content: space-between; font-size: .8rem;
  color: #9aa1ad; margin-bottom: .2rem; }
.bar .track { height: 7px; border-radius: 4px; background: #242a34; overflow: hidden; }
.bar .fill { height: 100%; background: #5b9dff; border-radius: 4px; }
.bar .fill.warn { background: #e0a53a; }
.bar .fill.over { background: #e05b5b; }
.step { border-left: 2px solid #2a2f3a; padding: .1rem 0 .9rem 1rem;
  margin-left: .35rem; position: relative; }
.step::before { content: ""; position: absolute; left: -5px; top: .45rem;
  width: 8px; height: 8px; border-radius: 50%; background: #5b9dff; }
.step .head { display: flex; gap: .6rem; align-items: baseline; flex-wrap: wrap; }
.step .tag { font-size: .7rem; text-transform: uppercase; letter-spacing: .08em;
  padding: .1rem .45rem; border-radius: 4px; background: #232a36; color: #b8c6e0; }
.step .idx { color: #6b7484; font-size: .75rem; }
.step .body { margin-top: .3rem; white-space: pre-wrap; word-break: break-word; }
.step .muted { color: #9aa1ad; }
.t-user::before { background: #8a8f9c; }
.t-retrieval::before { background: #57c98a; }
.t-tool_call::before { background: #e0a53a; }
.t-tool_result::before { background: #7ed0c0; }
.t-assistant::before { background: #5b9dff; }
.t-usage::before { background: #6b7484; }
.t-error::before { background: #e05b5b; }
pre { margin: .3rem 0 0; padding: .55rem .7rem; border-radius: 6px;
  background: #0d1016; border: 1px solid #242a36; overflow-x: auto;
  font-size: .8rem; white-space: pre-wrap; word-break: break-word; }
.span { border: 1px solid #2a2f3a; border-radius: 6px; padding: .5rem .65rem;
  margin: .35rem 0; background: #12161d; }
.span .sid { color: #57c98a; font-size: .78rem; }
.span .src { color: #6b7484; font-size: .72rem; margin-left: .5rem; }
.cite { display: inline-block; font-size: .72rem; padding: .05rem .4rem;
  margin: 0 .15rem; border-radius: 4px; background: #1d3a2a;
  border: 1px solid #2f6b48; color: #8fe0b0; text-decoration: none; }
.cite.missing { background: #3a1d1d; border-color: #6b2f2f; color: #e8a0a0; }
.flag { color: #e0a53a; font-size: .8rem; }
.foot { color: #6b7484; font-size: .75rem; margin-top: 2rem;
  border-top: 1px solid #2a2f3a; padding-top: 1rem; }
"""


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _bar(label: str, value: float, cap: Optional[float], fmt: str = "{}") -> str:
    text = fmt.format(value)
    if cap is None:
        return (
            f'<div class="bar"><div class="lab"><span>{_esc(label)}</span>'
            f'<span>{_esc(text)}</span></div>'
            f'<div class="track"><div class="fill" style="width:0%"></div></div></div>'
        )
    ratio = (value / cap * 100) if cap else 0.0
    width = min(ratio, 100.0)
    cls = "over" if ratio > 100 else ("warn" if ratio > 80 else "")
    return (
        f'<div class="bar"><div class="lab"><span>{_esc(label)}</span>'
        f'<span>{_esc(text)} / {_esc(fmt.format(cap))}'
        f'{" (over)" if ratio > 100 else ""}</span></div>'
        f'<div class="track"><div class="fill {cls}" style="width:{width:.1f}%">'
        f'</div></div></div>'
    )


def _render_step(step, index: int, span_ids: set) -> str:
    tag = step.type
    head = (
        f'<div class="head"><span class="idx">#{index}</span>'
        f'<span class="tag">{_esc(tag)}</span>'
        + (f'<span class="muted">{_esc(step.name)}</span>' if step.name else "")
        + "</div>"
    )
    parts = [f'<div class="step t-{_esc(tag)}">{head}']
    if step.content:
        parts.append(f'<div class="body">{_esc(step.content)}</div>')
    if step.arguments:
        parts.append("<pre>" + _esc(json.dumps(step.arguments, indent=2, ensure_ascii=False)) + "</pre>")
    if step.spans:
        for span in step.spans:
            if not isinstance(span, dict):
                continue
            sid = str(span.get("id", ""))
            anchor = _esc("span-" + sid)
            src = span.get("source", "")
            text = span.get("text", span.get("content", ""))
            parts.append(
                f'<div class="span" id="{anchor}">'
                f'<span class="sid">{_esc(sid)}</span>'
                + (f'<span class="src">{_esc(src)}</span>' if src else "")
                + f'<div class="body">{_esc(text)}</div></div>'
            )
    if step.citations:
        chips = []
        for cite in step.citations:
            ok = str(cite) in span_ids
            cls = "cite" if ok else "cite missing"
            title = "resolves to a retrieved span" if ok else "unresolved citation"
            chips.append(
                f'<a class="{cls}" href="#span-{_esc(cite)}" title="{title}">'
                f'{_esc(cite)}{"" if ok else " ?"}</a>'
            )
        parts.append('<div class="body">' + "".join(chips) + "</div>")
    usage_bits = []
    if step.prompt_tokens or step.completion_tokens:
        usage_bits.append(f"tokens {step.prompt_tokens}+{step.completion_tokens}")
    if step.latency_ms:
        usage_bits.append(f"{step.latency_ms} ms")
    if step.cost_usd:
        usage_bits.append(f"${step.cost_usd:.4f}")
    if usage_bits:
        parts.append(f'<div class="body muted">{" · ".join(_esc(b) for b in usage_bits)}</div>')
    parts.append("</div>")
    return "".join(parts)


def render_html(trace: Trace, caps: Optional[BudgetCaps] = None,
                title: str = "Agent trace report") -> str:
    """Return a complete, self-contained HTML document for *trace*."""
    if not isinstance(trace, Trace):
        raise RenderError("render_html expects a Trace")
    safe = redact_trace(trace)
    span_ids = {
        str(s.get("id", "")) for s in safe.retrieval_spans
        if isinstance(s, dict) and s.get("id")
    }
    # Report which patterns fired by comparing markers before/after redaction.
    # Reading the already-redacted text would miss them (markers no longer
    # match the raw secret patterns), and a user-typed marker should not be
    # reported as a redaction we performed.
    import re
    original_blob = json.dumps([s.to_dict() for s in trace.steps], ensure_ascii=False)
    safe_blob = json.dumps([s.to_dict() for s in safe.steps], ensure_ascii=False)
    marker_re = re.compile(r"\[REDACTED:([a-z_]+)\]")
    original_markers = set(marker_re.findall(original_blob))
    redaction_names = sorted(set(marker_re.findall(safe_blob)) - original_markers)

    meta_bits = []
    if safe.run_id:
        meta_bits.append(("Run", safe.run_id))
    if safe.agent:
        meta_bits.append(("Agent", safe.agent))
    if safe.model:
        meta_bits.append(("Model", safe.model))
    meta_bits.append(("Steps", str(safe.step_count)))
    meta_bits.append(("Tool calls", str(len(safe.tool_calls))))
    meta_bits.append(("Retrieved spans", str(len(safe.retrieval_spans))))
    kv = "".join(
        f"<div><span class=\"k\">{_esc(k)}</span><span class=\"v\">{_esc(v)}</span></div>"
        for k, v in meta_bits
    )

    caps = caps or BudgetCaps()
    bars = "".join([
        _bar("Steps", float(safe.step_count),
             float(caps.max_steps) if caps.max_steps is not None else None, "{:.0f}"),
        _bar("Tokens", float(safe.total_tokens),
             float(caps.max_tokens) if caps.max_tokens is not None else None, "{:.0f}"),
        _bar("Latency", float(safe.total_latency_ms),
             float(caps.max_latency_ms) if caps.max_latency_ms is not None else None, "{:.0f} ms"),
        _bar("Cost", safe.total_cost_usd,
             float(caps.max_cost_usd) if caps.max_cost_usd is not None else None, "${:.4f}"),
    ])

    flag = ""
    if redaction_names:
        flag = (f'<p class="flag">Redacted before rendering: '
                f'{_esc(", ".join(redaction_names))}.</p>')

    timeline = "".join(
        _render_step(step, i, span_ids)
        for i, step in enumerate(safe.steps, start=1)
    ) or '<p class="muted">This trace has no steps.</p>'

    return (
        "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{_esc(title)}</title><style>{_CSS}</style></head><body>"
        '<div class="wrap">'
        f"<h1>{_esc(title)}</h1>"
        '<p class="sub">Self-contained tracegate JSONL report · no external assets · '
        'secrets redacted</p>'
        f'<div class="card"><h2>Summary</h2><div class="kv">{kv}</div>{flag}</div>'
        f'<div class="card"><h2>Budget</h2>{bars}</div>'
        f'<div class="card"><h2>Timeline</h2>{timeline}</div>'
        '<p class="foot">Budget bars describe the trace; pass/fail verdicts come from '
        'tracegate. Redaction is pattern-based and not a security boundary — review '
        'before publishing. Generated by traceviz.</p>'
        "</div></body></html>\n"
    )
