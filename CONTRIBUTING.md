# Contributing

Thanks for looking at traceviz.

## Ground rules

- `src/` uses **only the Python standard library**. No third-party imports in
  runtime code. pytest is used in `tests/` only.
- Rendered HTML must stay **self-contained**: no external CSS, JS, fonts, or
  images. Tests assert this.
- Every behavior change ships with a test. Run `python -m pytest tests -q`
  before opening a PR.
- Never emit a raw secret into a report. Redaction happens inside
  `render_html`; if you add a new field, make sure it goes through redaction.

## Setup

```bash
python -m venv .venv
./.venv/Scripts/python -m pip install -e ".[dev]"   # Windows
. .venv/bin/activate && pip install -e ".[dev]"      # POSIX
python -m pytest tests -q
python -m traceviz demo
```

## Adding a step type

Add it to `STEP_TYPES` in `src/traceviz/model.py`, give it a `.t-<type>::before`
colour in the CSS in `render.py`, and add a rendering test. Keep unknown fields
flowing into `Step.raw` so producers are not broken.

## Commit style

Short imperative subject, then a body explaining why. Note the platform and
Python version in the body when a fix is platform-specific.
