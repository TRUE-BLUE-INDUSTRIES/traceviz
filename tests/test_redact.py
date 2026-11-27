from traceviz.redact import REDACTIONS, find_pii, redact_text, redact_trace
from traceviz.model import Step, Trace


def test_email_redacted():
    assert "[REDACTED:email]" in redact_text("mail me at dennis@example.com please")


def test_ssn_redacted():
    assert "[REDACTED:ssn]" in redact_text("SSN 123-45-6789 on file")


def test_aws_key_redacted():
    assert "[REDACTED:aws_access_key]" in redact_text("key AKIAIOSFODNN7EXAMPLE")


def test_bearer_redacted():
    assert "[REDACTED:bearer_token]" in redact_text("Authorization: Bearer abcdefgh12345678")


def test_secret_assignment_redacted():
    assert "[REDACTED:secret_assignment]" in redact_text("api_key=supersecretvalue")


def test_ipv4_redacted():
    assert "[REDACTED:ipv4]" in redact_text("host 192.168.1.42 is down")


def test_credit_card_redacted():
    assert "[REDACTED:credit_card]" in redact_text("card 4111 1111 1111 1111")


def test_clean_text_unchanged():
    text = "Submittals are due 14 days before the work begins."
    assert redact_text(text) == text


def test_find_pii_never_returns_raw_secret():
    findings = find_pii("contact dennis@example.com ssn 123-45-6789")
    assert findings
    assert all(f["match"].startswith("[REDACTED:") for f in findings)
    assert "dennis@example.com" not in str(findings)
    assert "123-45-6789" not in str(findings)


def test_find_pii_empty_on_clean():
    assert find_pii("nothing sensitive here") == []


def test_redact_trace_does_not_mutate_input():
    original = Trace(steps=[Step(type="user", content="mail dennis@example.com")])
    redacted = redact_trace(original)
    assert original.steps[0].content == "mail dennis@example.com"
    assert "[REDACTED:email]" in redacted.steps[0].content
    assert redacted is not original


def test_redact_trace_preserves_span_ids_and_sources():
    t = Trace(steps=[Step(type="retrieval", spans=[
        {"id": "spec-01", "source": "Section 01 33 00", "text": "email dennis@example.com"},
    ])])
    r = redact_trace(t)
    span = r.steps[0].spans[0]
    assert span["id"] == "spec-01"
    assert span["source"] == "Section 01 33 00"
    assert "dennis@example.com" not in span["text"]


def test_redact_trace_arguments():
    t = Trace(steps=[Step(type="tool_call", name="send",
                          arguments={"token": "abcdefgh12345678"})])
    r = redact_trace(t)
    assert "abcdefgh12345678" not in str(r.steps[0].arguments)


def test_redact_trace_keeps_metadata():
    t = Trace(steps=[], run_id="r1", agent="a", model="m")
    r = redact_trace(t)
    assert (r.run_id, r.agent, r.model) == ("r1", "a", "m")


def test_reactions_have_names_and_patterns():
    assert REDACTIONS
    for name, pattern in REDACTIONS:
        assert isinstance(name, str) and name
        assert hasattr(pattern, "sub")


def test_non_string_input_is_coerced():
    # redact_text should tolerate a non-string rather than blowing up.
    assert redact_text(123) == "123"
    assert find_pii(None) == []
