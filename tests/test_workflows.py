"""GitHub Actions workflow files must be valid YAML with the expected structure (a syntax error means no CI at all)."""
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("wf", sorted((ROOT / ".github" / "workflows").glob("*.yml")), ids=lambda p: p.name)
def test_workflow_parses(wf):
    d = yaml.safe_load(wf.read_text(encoding="utf-8"))
    assert d.get("name") and d.get("jobs"), wf.name
    on = d.get("on", d.get(True))  # PyYAML reads the bare key `on` as boolean True
    assert on, f"{wf.name}: no triggers"
    for job, spec in d["jobs"].items():
        assert spec.get("runs-on") and spec.get("steps"), f"{wf.name}:{job}"
        for step in spec["steps"]:
            assert isinstance(step, dict) and ("run" in step or "uses" in step), f"{wf.name}:{job}: {step}"
