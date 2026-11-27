# Changelog

## v0.1.0

Initial release.

- Parse the tracegate JSONL trace format with no third-party dependencies;
  unknown fields are preserved and `meta` lines supply run/agent/model.
- Render a single self-contained HTML report: summary, budget bars, step
  timeline, retrieved spans, and resolvable citation chips.
- Pattern-based redaction of common secret shapes before rendering; all text
  is HTML-escaped and output contains no external assets or JavaScript.
- Optional budget caps read from a tracegate suite's `budget` / `max_steps`
  gates.
- CLI: `render`, `inspect`, `demo`, `--version`.
- CI matrix on Ubuntu and Windows across Python 3.10-3.13.
