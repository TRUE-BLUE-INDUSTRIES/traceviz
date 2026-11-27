# Security

## Reporting a vulnerability

Open a private security advisory on the repository, or open an issue with a
minimal reproduction that contains no real secrets. Please do not paste
credentials, tokens, or customer data into a public issue.

## Scope

traceviz is an offline HTML renderer for trace JSONL. It does not run agents,
call models, open network connections, or execute code from a trace. Its
runtime has no third-party dependencies.

## What the redaction does and does not do

Before rendering, `render_html` pattern-redacts common secret shapes: email
addresses, US SSNs, IPv4 addresses, AWS-style access key ids, `api_key=` /
`token=` / `secret=` assignments, bearer tokens, and 16-digit card numbers.

**This is a safety net, not a security boundary.** It cannot catch every
encoding or a deliberately obfuscated secret. A trace is untrusted input: if it
contains something sensitive, treat the generated HTML with the same care as
the trace itself, and review it before publishing or attaching to a job.

The report HTML-escapes all text and contains no JavaScript, so a trace cannot
inject script into the document. It is intended to be opened as a standalone
file; do not embed fragments into a page that does not sanitize them.

## Trace integrity

traceviz renders the trace it is given. It cannot detect a forged, edited, or
maliciously produced trace. If that threat matters to you, protect traces at
the producer and verify them before rendering.
