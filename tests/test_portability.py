"""Windows safety: every text read/write must name UTF-8, because Windows defaults to cp1252 and the forecasts,
bulletins and web pages contain Kannada. (A plain grep can't see multi-line calls; this walks the syntax tree.)"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_all_text_io_is_explicit_utf8():
    offenders = []
    for folder in ("src", "dashboard", "field", "tests"):
        for f in (ROOT / folder).rglob("*.py"):
            for node in ast.walk(ast.parse(f.read_bytes())):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr in ("read_text", "write_text")
                        and not any(k.arg == "encoding" for k in node.keywords)):
                    offenders.append(f"{f.relative_to(ROOT)}:{node.lineno}")
    assert not offenders, offenders
