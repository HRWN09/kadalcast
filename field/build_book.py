"""Render docs/book/*.md into a single printable PDF (docs/KadalCast_Book.pdf) via Chromium.

Usage: python field/build_book.py
"""
import re
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "docs" / "book"
chapters = sorted(BOOK.glob("[0-9][0-9]_*.md"))
parts = []
for i, ch in enumerate(chapters):
    md = ch.read_text(encoding="utf-8")
    # image paths are relative to docs/book; make them relative to docs/book as well (HTML lives there)
    html = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
    parts.append(f'<section class="chapter{" first" if i == 0 else ""}">{html}</section>')
css = """
@page { size: A4; margin: 16mm 15mm 18mm 15mm; }
body { font-family: "Noto Sans", "Noto Sans Kannada", system-ui, sans-serif; font-size: 10.5pt; line-height: 1.5; color: #191919; }
h1 { font-size: 22pt; color: #0e3d7e; margin: 0 0 6pt; } h2 { font-size: 14pt; color: #0e3d7e; margin-top: 16pt; }
h3 { font-size: 12pt; margin-top: 12pt; }
.chapter { page-break-before: always; } .chapter.first { page-break-before: avoid; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; margin: 8pt 0; page-break-inside: avoid; }
th, td { border-bottom: 1px solid #ddd; padding: 3pt 5pt; text-align: left; vertical-align: top; } th { background: #f2f4f7; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.8pt; background: #f4f4f4; padding: 0 2pt; border-radius: 2pt; }
pre { background: #f6f7f9; padding: 8pt; border-radius: 4pt; font-size: 8.2pt; line-height: 1.35; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
img { max-width: 100%; display: block; margin: 8pt auto; page-break-inside: avoid; }
blockquote { border-left: 3pt solid #84b9f3; margin: 6pt 0; padding: 2pt 8pt; color: #444; }
"""
html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>The KadalCast Book</title><style>{css}</style></head><body>{''.join(parts)}</body></html>"
out_html = BOOK / "_book.html"
out_html.write_text(html, encoding="utf-8")
js = f"""
const {{ chromium }} = require('playwright');
(async () => {{
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://{out_html}', {{ waitUntil: 'load' }});
  await p.pdf({{ path: '{ROOT / "docs" / "KadalCast_Book.pdf"}', format: 'A4', printBackground: true,
    displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font-size:8px;width:100%;text-align:center;color:#888">The KadalCast Book · <span class="pageNumber"></span> / <span class="totalPages"></span></div>',
    margin: {{ top: '16mm', bottom: '18mm', left: '15mm', right: '15mm' }} }});
  await b.close();
}})();
"""
subprocess.run(["node", "-e", js], check=True)
out_html.unlink()
words = sum(len(re.findall(r"\w+", c.read_text(encoding="utf-8"))) for c in chapters)
print(f"{len(chapters)} chapters, ~{words} words -> docs/KadalCast_Book.pdf")
