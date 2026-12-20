"""Smoke test: the Streamlit dashboard script runs end to end (all tabs render) without exceptions."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_runs_without_errors():
    testing = pytest.importorskip("streamlit.testing.v1")
    at = testing.AppTest.from_file(str(ROOT / "dashboard" / "app.py"), default_timeout=120)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("KadalCast" in t.value for t in at.title)
