# traceviz

One HTML file from any agent trace. No dependencies, no network, no build step.

![CI](https://img.shields.io/github/actions/workflow/status/TRUE-BLUE-INDUSTRIES/traceviz/ci.yml?branch=main)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)

## Why this exists

When an agent run fails in CI, a wall of JSONL is not a useful artifact.
traceviz turns a [tracegate](https://github.com/TRUE-BLUE-INDUSTRIES/tracegate)
trace into a single self-contained HTML report you can attach to a job or open
offline: a timeline of steps, the retrieved spans with resolvable citation
links, tool arguments, and budget bars against your suite's caps.

Everything is inline. No CDN, no remote fonts, no JavaScript, no external
images. The file works on a laptop with no network, which matters when the
system you are integrating into is air-gapped.

## How it works

```mermaid
flowchart LR
    T[tracegate JSONL trace] --> R[traceviz]
    S[suite.json<br/>optional budget caps] --> R
    R --> H[Single self-contained HTML]
    H --> C[CI artifact / offline review]
```

The renderer HTML-escapes all text and pattern-redacts common secret shapes
(emails, SSNs, API keys, bearer tokens, card numbers, IPs) before anything is
written. That is a safety net, not a security boundary.

## Quickstart

```bash
pip install -e .

# Generate the bundled example report
python -m traceviz demo

# Render your own trace
python -m traceviz render --trace examples/traces/passing.jsonl \
  --suite examples/suite.json --output build/report.html --title "Nightly eval"

# Print HTML to stdout instead
python -m traceviz render --trace run.jsonl

# JSON summary without rendering
python -m traceviz inspect --trace run.jsonl
```

`demo` writes `examples/demo.jsonl`, `examples/demo_suite.json`, and
`examples/demo_report.html`. Open the HTML directly in a browser.

## What's in the report

| Section | Contents |
|---|---|
| Summary | run id, agent, model, step/tool/span counts, redaction notice |
| Budget | steps, tokens, latency, and cost against optional caps, with over-limit bars |
| Timeline | one card per step, with type, name, content and usage |
| Spans | retrieved chunks with ids and sources, as citation link targets |
| Citations | clickable chips; unresolved ones are flagged `?` in red |

Budget caps are read from a tracegate suite's `budget` and `max_steps` gates.
They only decorate the report — **verdicts come from tracegate**, not from
traceviz.

## Trace format

One JSON object per line. Steps use the tracegate types: `user`, `retrieval`,
`tool_call`, `tool_result`, `assistant`, `usage`, `meta`, `error`. Useful fields:

```json
{"type":"retrieval","spans":[{"id":"spec-01","source":"Section 01 33 00","text":"Submittals are due 14 days before work."}]}
{"type":"assistant","content":"Submittals are due 14 days before work.","citations":["spec-01"]}
```

Unknown fields are preserved in a step's `raw` dict rather than rejected, so a
producer can add metadata without breaking the report. A leading `meta` line
supplies `run_id`, `agent`, and `model`.

## Limitations

Read these before relying on a report:

- **This is a renderer, not an evaluator.** A green-looking page means nothing
  was over budget; it does not mean the agent behaved well. Use tracegate for
  pass/fail.
- **Redaction is pattern-based.** It catches common secret shapes, not every
  encoding. Review reports before publishing them.
- **Trace integrity depends on the producer.** traceviz renders what it is
  given; it cannot detect a forged or edited trace.
- **No JavaScript, intentionally.** The report is static, which also means no
  interactive filtering or collapsing.
- **Escaped, not sanitized for embedding.** Output is safe as a standalone
  document; do not inject fragments into an unsanitized page.

## Roadmap

- Optional plain-text and Markdown renderers for terminal-native CI logs.
- A `traceviz diff` command comparing two runs side by side.
- A JSON Schema for the trace format.

These are directions, not commitments or delivery dates.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). `src/` stays stdlib-only, every
behavior change ships with tests, and rendered output must remain free of
external assets.

## The stack

These repos are one body of work joined by a shared JSONL trace format. An agent runs against tools, retrieves from documents, gets evaluated and gated, has its commitments notarized, and produces a reviewable artifact.

- [tracegate](https://github.com/TRUE-BLUE-INDUSTRIES/tracegate) — eval + governance gates
- [traceviz](https://github.com/TRUE-BLUE-INDUSTRIES/traceviz) — self-contained HTML trace reports
- [mcp-rail](https://github.com/TRUE-BLUE-INDUSTRIES/mcp-rail) — MCP client + tool-calling agent loop
- [specground](https://github.com/TRUE-BLUE-INDUSTRIES/specground) — grounded retrieval with enforced citations
- [hungry-hippa](https://github.com/TRUE-BLUE-INDUSTRIES/hungry-hippa) — local-first MCP memory runtime
- [stableboy](https://github.com/TRUE-BLUE-INDUSTRIES/stableboy) — offline tamper-evident receipts for economic commitments
- [specclerk](https://github.com/TRUE-BLUE-INDUSTRIES/specclerk) — as-of-date authority resolution for versioned construction documents
- [changewake](https://github.com/TRUE-BLUE-INDUSTRIES/changewake) — deterministic revision-impact and decision-revalidation engine

## License

MIT. See [LICENSE](LICENSE). Copyright (c) 2026 Dennis Rotherham / True Blue Industries.
