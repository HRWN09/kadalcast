"""Every source, test, dashboard, web and workflow file must be tracked by git (not swallowed by .gitignore).

A broad `data/` ignore rule once hid the `src/kadalcast/data/` package: tests passed locally, but a fresh clone
could not import it. This test fails locally the moment that happens again.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WATCHED = ["src", "tests", "dashboard", "field", ".github", "docs/book"]


@pytest.mark.skipif(not shutil.which("git") or not (ROOT / ".git").exists(), reason="not a git checkout")
def test_no_project_file_is_gitignored():
    files = [p for d in WATCHED for p in (ROOT / d).rglob("*")
             if p.is_file() and "__pycache__" not in p.parts and p.suffix not in (".pyc",)]
    rel = [str(p.relative_to(ROOT)) for p in files]
    r = subprocess.run(["git", "check-ignore", "--no-index", "--stdin"], cwd=ROOT, input="\n".join(rel),
                       capture_output=True, text=True, encoding="utf-8")
    ignored = [line for line in r.stdout.splitlines() if line.strip()]
    assert not ignored, f"ignored by .gitignore: {ignored}"
