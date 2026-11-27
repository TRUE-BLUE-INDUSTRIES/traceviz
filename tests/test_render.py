import json
import re

import pytest

from traceviz.model import Step, Trace
from traceviz.render import BudgetCaps, RenderError, render_html


def test_output_is_complete_document(trace):
    html = render_html(trace)
    assert html.startswith("<!DOCTYPE html>")
    assert "<html" in html and "</html>" in html
    assert "<style>" in html and "</style>" in html


def test_output_has_no_external_assets(trace):
    html = render_html(trace)
    assert "http://" not in html
    assert "https://" not in html
    assert "<script" not in html
    assert "<link" not in html
    assert "@import" not in html
    assert "url(" not in html


def test_metadata_is_rendered(trace):
    html = render_html(trace, title="My report")
    assert "My report" in html
    assert "run-1" in html
    assert "local-model" not in html  # trace says m1
    assert "m1" in html


def test_every_step_type_appears(trace):
    html = render_html(trace)
    for tag in ("t-user", "t-retrieval", "t-tool_call", "t-tool_result",
                "t-assistant", "t-usage"):
        assert tag in html


def test_span_anchor_and_citation_link(trace):
    html = render_html(trace)
    assert 'id="span-spec-01"' in html
    assert 'href="#span-spec-01"' in html
    assert "Unresolved" not in html


def test_unresolved_citation_is_flagged():
    t = Trace(steps=[Step(type="assistant", content="Claim", citations=["spec-99"])])
    html = render_html(t)
    assert "cite missing" in html
    assert "spec-99 ?" in html


def test_html_is_escaped():
    t = Trace(steps=[Step(type="user", content="<script>alert(1)</script>")])
    html = render_html(t)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_secrets_are_redacted_before_render():
    t = Trace(steps=[Step(type="user", content="mail dennis@example.com"),
                     Step(type="tool_call", name="x",
                          arguments={"token": "abcdefgh12345678"})])
    html = render_html(t)
    assert "dennis@example.com" not in html
    assert "abcdefgh12345678" not in html
    assert "[REDACTED:email]" in html
    assert "Redacted before rendering" in html


def test_no_redaction_flag_on_clean_trace(trace):
    html = render_html(trace)
    assert "Redacted before rendering" not in html


def test_budget_bars_without_caps(trace):
    html = render_html(trace)
    assert "Steps" in html and "Tokens" in html and "Latency" in html and "Cost" in html
    assert "width:0%" in html


def test_budget_bars_with_caps_under_limit(trace):
    caps = BudgetCaps(max_steps=20, max_tokens=8000,
                      max_latency_ms=30000, max_cost_usd=0.5)
    html = render_html(trace, caps=caps)
    assert "150 / 8000" in html
    assert "over" not in html.split("<h2>Budget</h2>")[1].split("</div></div>")[0]


def test_budget_bar_marks_over_limit():
    t = Trace(steps=[Step(type="usage", prompt_tokens=9000, latency_ms=40000)])
    caps = BudgetCaps(max_tokens=100, max_latency_ms=1000)
    html = render_html(t, caps=caps)
    assert "fill over" in html
    assert "(over)" in html


def test_budget_bar_warns_near_limit():
    t = Trace(steps=[Step(type="usage", prompt_tokens=90)])
    caps = BudgetCaps(max_tokens=100)
    html = render_html(t, caps=caps)
    assert "fill warn" in html


def test_caps_from_suite_dict():
    suite = {"gates": [
        {"id": "b", "type": "budget", "params": {"max_steps": 20, "max_tokens": 8000}},
        {"id": "s", "type": "max_steps", "params": {"count": 15}},
    ]}
    caps = BudgetCaps.from_suite(suite)
    assert caps.max_steps == 15  # max_steps gate wins
    assert caps.max_tokens == 8000


def test_caps_from_suite_json_string():
    caps = BudgetCaps.from_suite(json.dumps(
        {"gates": [{"type": "budget", "params": {"max_cost_usd": 0.25}}]}))
    assert caps.max_cost_usd == 0.25


def test_caps_disabled_gate_ignored():
    suite = {"gates": [{"type": "budget", "enabled": False,
                        "params": {"max_tokens": 1}}]}
    assert BudgetCaps.from_suite(suite).max_tokens is None


def test_caps_invalid_suite_raises():
    with pytest.raises(RenderError):
        BudgetCaps.from_suite("[]")


def test_caps_bad_json_raises():
    with pytest.raises(RenderError):
        BudgetCaps.from_suite("not json at all")


def test_render_requires_trace():
    with pytest.raises(RenderError):
        render_html("not a trace")


def test_empty_trace_renders(trace):
    html = render_html(Trace(steps=[]))
    assert "This trace has no steps." in html


def test_title_is_escaped():
    html = render_html(Trace(steps=[]), title="<b>bad</b>")
    assert "<b>bad</b>" not in html
    assert "&lt;b&gt;bad&lt;/b&gt;" in html


def test_arguments_render_as_json(trace):
    html = render_html(trace)
    assert "submittal deadline" in html
    assert "&quot;query&quot;" in html or "query" in html


def test_span_source_rendered(trace):
    html = render_html(trace)
    assert "Section 01 33 00" in html


def test_output_is_deterministic(trace):
    assert render_html(trace) == render_html(trace)


def test_no_trailing_remote_reference(trace):
    html = render_html(trace)
    assert not re.search(r'(?:src|href)\s*=\s*["\']https?:', html)


def test_wide_bar_is_clamped_to_100():
    t = Trace(steps=[Step(type="usage", prompt_tokens=999999)])
    html = render_html(t, caps=BudgetCaps(max_tokens=10))
    assert "width:100.0%" in html
