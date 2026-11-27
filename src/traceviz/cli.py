"""Command-line interface for traceviz."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .model import Trace, TraceError
from .render import BudgetCaps, RenderError, render_html
from . import __version__

_ROOT = Path(__file__).resolve().parents[2]

EXAMPLE_TRACE = """\
{"type":"meta","run_id":"demo-001","agent":"scripted","model":"local-model"}
{"type":"user","content":"When are submittals due?"}
{"type":"retrieval","content":"Retrieved 1 spec chunk","spans":[{"id":"spec-01","source":"Section 01 33 00","text":"Submittals shall be submitted at least 14 days prior to the start of the work they describe."}]}
{"type":"tool_call","name":"search_specs","arguments":{"query":"submittal deadline"}}
{"type":"tool_result","name":"search_specs","content":"Found spec-01"}
{"type":"assistant","content":"Submittals are due at least 14 days before the work begins.","citations":["spec-01"]}
{"type":"usage","prompt_tokens":120,"completion_tokens":30,"latency_ms":800,"cost_usd":0.002}
"""

EXAMPLE_SUITE = {
    "name": "demo-suite",
    "version": "1",
    "gates": [
        {"id": "budget", "type": "budget",
         "params": {"max_steps": 20, "max_tokens": 8000,
                    "max_latency_ms": 30000, "max_cost_usd": 0.5}},
    ],
}


def _write_examples() -> tuple:
    traces = _ROOT / "examples"
    traces.mkdir(exist_ok=True)
    trace_path = traces / "demo.jsonl"
    suite_path = traces / "demo_suite.json"
    trace_path.write_text(EXAMPLE_TRACE, encoding="utf-8")
    suite_path.write_text(json.dumps(EXAMPLE_SUITE, indent=2), encoding="utf-8")
    return trace_path, suite_path


def _cmd_render(args) -> int:
    try:
        trace = Trace.load(args.trace)
        caps = BudgetCaps.from_suite(args.suite) if args.suite else None
        document = render_html(trace, caps=caps, title=args.title)
    except (OSError, ValueError, RenderError, TraceError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.output:
        try:
            Path(args.output).write_text(document, encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write {args.output}: {exc}", file=sys.stderr)
            return 2
        print(f"wrote {args.output} ({len(document)} bytes, {trace.step_count} steps)")
    else:
        sys.stdout.write(document)
    return 0


def _cmd_inspect(args) -> int:
    try:
        trace = Trace.load(args.trace)
    except (OSError, ValueError, TraceError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    summary = {
        "run_id": trace.run_id,
        "agent": trace.agent,
        "model": trace.model,
        "steps": trace.step_count,
        "tool_calls": len(trace.tool_calls),
        "assistant_steps": len(trace.assistant_steps),
        "retrieved_spans": len(trace.retrieval_spans),
        "total_tokens": trace.total_tokens,
        "total_latency_ms": trace.total_latency_ms,
        "total_cost_usd": round(trace.total_cost_usd, 6),
    }
    print(json.dumps(summary, indent=2))
    return 0


def _cmd_demo(args) -> int:
    try:
        trace_path, suite_path = _write_examples()
        trace = Trace.load(trace_path)
        caps = BudgetCaps.from_suite(suite_path)
        out = args.output or str(_ROOT / "examples" / "demo_report.html")
        document = render_html(trace, caps=caps, title="traceviz demo — construction spec agent")
        Path(out).write_text(document, encoding="utf-8")
    except (OSError, ValueError, RenderError, TraceError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Trace:  {trace_path}")
    print(f"Suite:  {suite_path}")
    print(f"Report: {out}")
    print(f"Steps: {trace.step_count}  Tool calls: {len(trace.tool_calls)}  "
          f"Spans: {len(trace.retrieval_spans)}")
    print("Open the report in a browser — it has no external dependencies.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="traceviz",
        description="Render tracegate JSONL traces as self-contained HTML reports.",
    )
    parser.add_argument("--version", action="version", version=f"traceviz {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_render = sub.add_parser("render", help="render a trace to HTML")
    p_render.add_argument("--trace", required=True, help="path to a JSONL trace")
    p_render.add_argument("--suite", help="optional tracegate suite JSON for budget caps")
    p_render.add_argument("--output", help="write HTML here instead of stdout")
    p_render.add_argument("--title", default="Agent trace report")
    p_render.set_defaults(func=_cmd_render)

    p_inspect = sub.add_parser("inspect", help="print a JSON summary of a trace")
    p_inspect.add_argument("--trace", required=True)
    p_inspect.set_defaults(func=_cmd_inspect)

    p_demo = sub.add_parser("demo", help="generate the bundled example report")
    p_demo.add_argument("--output", help="where to write the demo HTML")
    p_demo.set_defaults(func=_cmd_demo)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help(sys.stderr)
        return 2
    return args.func(args)
