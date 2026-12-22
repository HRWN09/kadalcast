"""Every source, test, dashboard, web and workflow file must be tracked by git (not swallowed by .gitignore).

A broad `data/` ignore rule once hid the `src/kadalcast/data/` package: tests passed locally, but a fresh clone
could not import it. This test fails locally the moment that happens again.
"""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WATCHED = ["src", "tests", "dashboard", "field", ".github", "docs/book", "showcase/src", "showcase/public", "scripts"]


@pytest.mark.skipif(not shutil.which("git") or not (ROOT / ".git").exists(), reason="not a git checkout")
def test_no_project_file_is_gitignored():
    def generated(p: Path) -> bool:  # build/install by-products that *should* be ignored
        return "__pycache__" in p.parts or p.suffix == ".pyc" or any(x.endswith(".egg-info") for x in p.parts)

    files = [p for d in WATCHED for p in (ROOT / d).rglob("*") if p.is_file() and not generated(p)]
    rel = [p.relative_to(ROOT).as_posix() for p in files]
    # -z: NUL-separated in and out, so no quoting/CRLF differences between Linux and Windows
    r = subprocess.run(["git", "check-ignore", "--no-index", "-z", "--stdin"], cwd=ROOT,
                       input="\0".join(rel).encode("utf-8"), capture_output=True)
    ignored = [x for x in r.stdout.decode("utf-8").split("\0") if x]
    assert not ignored, f"ignored by .gitignore: {ignored}"
