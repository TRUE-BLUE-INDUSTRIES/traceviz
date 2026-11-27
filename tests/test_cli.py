import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


def _run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, "-m", "traceviz", *args],
        cwd=str(cwd or ROOT), capture_output=True, text=True,
        env=None,  # inherit full env; Windows needs SYSTEMROOT to init Python
    )


@pytest.fixture()
def trace_file(tmp_path):
    p = tmp_path / "t.jsonl"
    p.write_text(
        '{"type":"user","content":"hi"}\n'
        '{"type":"assistant","content":"hello","citations":["s1"]}\n',
        encoding="utf-8")
    return p


def test_version():
    r = _run("--version")
    assert r.returncode == 0
    assert "0.1.0" in r.stdout


def test_no_args_returns_2():
    r = _run()
    assert r.returncode == 2


def test_render_to_stdout(trace_file):
    r = _run("render", "--trace", str(trace_file))
    assert r.returncode == 0
    assert "<!DOCTYPE html>" in r.stdout


def test_render_to_file(trace_file, tmp_path):
    out = tmp_path / "report.html"
    r = _run("render", "--trace", str(trace_file), "--output", str(out))
    assert r.returncode == 0
    assert out.exists()
    assert "<!DOCTYPE html>" in out.read_text(encoding="utf-8")
    assert "wrote" in r.stdout


def test_render_title(trace_file):
    r = _run("render", "--trace", str(trace_file), "--title", "Custom Title")
    assert "Custom Title" in r.stdout


def test_render_with_suite(trace_file, tmp_path):
    suite = tmp_path / "suite.json"
    suite.write_text(json.dumps({"gates": [
        {"type": "budget", "params": {"max_steps": 20}}]}), encoding="utf-8")
    r = _run("render", "--trace", str(trace_file), "--suite", str(suite))
    assert r.returncode == 0
    assert "20" in r.stdout


def test_render_missing_trace_returns_2(tmp_path):
    r = _run("render", "--trace", str(tmp_path / "nope.jsonl"))
    assert r.returncode == 2
    assert "error:" in r.stderr


def test_render_bad_suite_returns_2(trace_file, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("not json", encoding="utf-8")
    r = _run("render", "--trace", str(trace_file), "--suite", str(bad))
    assert r.returncode == 2


def test_inspect(trace_file):
    r = _run("inspect", "--trace", str(trace_file))
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["steps"] == 2
    assert data["assistant_steps"] == 1


def test_inspect_missing_returns_2(tmp_path):
    r = _run("inspect", "--trace", str(tmp_path / "nope.jsonl"))
    assert r.returncode == 2


def test_demo(tmp_path):
    out = tmp_path / "demo.html"
    r = _run("demo", "--output", str(out))
    assert r.returncode == 0, r.stderr
    assert out.exists()
    text = out.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in text
    assert "spec-01" in text
    assert "Report:" in r.stdout


def test_demo_generates_example_files():
    r = _run("demo")
    assert r.returncode == 0, r.stderr
    assert (ROOT / "examples" / "demo.jsonl").exists()
    assert (ROOT / "examples" / "demo_suite.json").exists()


def test_main_importable():
    from traceviz.cli import main
    assert callable(main)


def test_render_returns_zero_on_unresolved_citation(trace_file):
    # Reporting is not evaluating: an unresolved citation still renders.
    r = _run("render", "--trace", str(trace_file))
    assert r.returncode == 0
    assert "cite missing" in r.stdout
