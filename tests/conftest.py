import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pytest  # noqa: E402

from traceviz.model import Step, Trace  # noqa: E402

SAMPLE = """\
{"type":"meta","run_id":"run-1","agent":"test","model":"m1"}
{"type":"user","content":"When are submittals due?"}
{"type":"retrieval","content":"Retrieved 1 chunk","spans":[{"id":"spec-01","source":"Section 01 33 00","text":"Submittals shall be submitted 14 days prior to the work."}]}
{"type":"tool_call","name":"search_specs","arguments":{"query":"submittal deadline"}}
{"type":"tool_result","name":"search_specs","content":"Found spec-01"}
{"type":"assistant","content":"Submittals are due 14 days before work.","citations":["spec-01"]}
{"type":"usage","prompt_tokens":120,"completion_tokens":30,"latency_ms":800,"cost_usd":0.002}
"""


@pytest.fixture()
def trace():
    return Trace.from_jsonl(SAMPLE)
