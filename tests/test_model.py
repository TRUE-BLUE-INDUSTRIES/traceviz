import json

import pytest

from traceviz.model import STEP_TYPES, Step, Trace, TraceError


def test_parse_sample(trace):
    assert trace.step_count == 6
    assert trace.run_id == "run-1"
    assert trace.agent == "test"
    assert trace.model == "m1"


def test_meta_line_is_not_a_step(trace):
    assert all(s.type != "meta" for s in trace.steps)


def test_round_trip(trace):
    restored = Trace.from_jsonl(trace.to_jsonl())
    assert restored.steps == trace.steps
    assert restored.run_id == trace.run_id
    assert restored.model == trace.model


def test_load_and_save(tmp_path, trace):
    path = tmp_path / "t.jsonl"
    trace.save(path)
    loaded = Trace.load(path)
    assert loaded.steps == trace.steps
    assert loaded.run_id == "run-1"


def test_from_jsonl_never_stats_raw_text(trace, monkeypatch):
    """Regression: raw JSONL text must never be probed as a path (POSIX ENAMETOOLONG)."""
    import pathlib
    calls = []
    original = pathlib.Path.is_file

    def spy(self, *a, **k):
        calls.append(str(self))
        return original(self, *a, **k)

    monkeypatch.setattr(pathlib.Path, "is_file", spy)
    Trace.from_jsonl(trace.to_jsonl())
    assert calls == []


def test_unknown_step_type_raises():
    with pytest.raises(TraceError):
        Step.from_dict({"type": "quantum"})


def test_missing_type_raises():
    with pytest.raises(TraceError):
        Step.from_dict({"content": "hi"})


def test_non_object_line_raises():
    with pytest.raises(TraceError):
        Trace.from_jsonl("[1,2,3]\n")


def test_invalid_json_line_raises():
    with pytest.raises(TraceError) as exc:
        Trace.from_jsonl('{"type":"user"}\nnot json\n')
    assert "line 2" in str(exc.value)


def test_bad_token_count_raises():
    with pytest.raises(TraceError):
        Step.from_dict({"type": "usage", "prompt_tokens": "many"})


def test_unknown_fields_preserved_in_raw():
    step = Step.from_dict({"type": "user", "content": "hi", "custom": {"a": 1}})
    assert step.raw == {"custom": {"a": 1}}
    assert step.to_dict()["custom"] == {"a": 1}


def test_to_dict_omits_empty_fields():
    d = Step(type="user", content="hi").to_dict()
    assert d == {"type": "user", "content": "hi"}


def test_empty_trace():
    t = Trace.from_jsonl("")
    assert t.step_count == 0
    assert t.to_jsonl() == ""


def test_blank_lines_are_skipped():
    t = Trace.from_jsonl("\n  \n" + '{"type":"user","content":"x"}\n' + "\n")
    assert t.step_count == 1


def test_properties(trace):
    assert [s.type for s in trace.tool_calls] == ["tool_call"]
    assert len(trace.assistant_steps) == 1
    assert [s["id"] for s in trace.retrieval_spans] == ["spec-01"]
    assert trace.total_tokens == 150
    assert trace.total_latency_ms == 800
    assert trace.total_cost_usd == pytest.approx(0.002)


def test_tool_call_arguments_and_citations(trace):
    assert trace.tool_calls[0].arguments == {"query": "submittal deadline"}
    assert trace.assistant_steps[0].citations == ["spec-01"]


def test_step_types_set():
    assert "assistant" in STEP_TYPES and "retrieval" in STEP_TYPES
    assert isinstance(STEP_TYPES, frozenset)


def test_step_from_dict_scalar_citation():
    s = Step.from_dict({"type": "assistant", "citations": "spec-01"})
    assert s.citations == ["spec-01"]


def test_load_missing_file_raises(tmp_path):
    with pytest.raises(TraceError):
        Trace.load(tmp_path / "nope.jsonl")


def test_jsonl_is_one_object_per_line(trace):
    for line in trace.to_jsonl().splitlines():
        assert isinstance(json.loads(line), dict)
