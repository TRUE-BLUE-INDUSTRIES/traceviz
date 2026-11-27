"""traceviz — dependency-free, self-contained HTML reports for agent traces.

Reads the tracegate JSONL trace format (one step per line) and renders a
single HTML file with no external assets, so it can be attached to a CI run
or opened offline. The runtime uses only the Python standard library.
"""
from __future__ import annotations

from .model import STEP_TYPES, Step, Trace, TraceError
from .redact import REDACTIONS, find_pii, redact_text, redact_trace
from .render import BudgetCaps, RenderError, render_html

__version__ = "0.1.0"

__all__ = [
    "STEP_TYPES", "Step", "Trace", "TraceError",
    "REDACTIONS", "find_pii", "redact_text", "redact_trace",
    "BudgetCaps", "RenderError", "render_html",
    "__version__",
]
