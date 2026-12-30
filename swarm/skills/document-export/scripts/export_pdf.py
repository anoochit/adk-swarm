#!/usr/bin/env python3
"""Export HTML content to a .pdf file using WeasyPrint (with ReportLab fallback)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


DEFAULT_PAGE_CSS = """
@page {
  size: A4;
  margin: 20mm 18mm;
  @bottom-right {
    content: counter(page) " / " counter(pages);
    font-size: 9pt;
    color: #666;
  }
}
"""


def html_to_pdf(html_content: str, output_path: str | Path, font_path: str | None = None) -> Path:
    """Render HTML to PDF via WeasyPrint, falling back to ReportLab plain-text rendering."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        from weasyprint import CSS, HTML  # type: ignore

        HTML(string=html_content).write_pdf(str(out), stylesheets=[CSS(string=DEFAULT_PAGE_CSS)])
        return out
    except ImportError:
        pass

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    font_name = "Helvetica"
    if font_path and Path(font_path).exists():
        font_name = "CustomUnicode"
        pdfmetrics.registerFont(TTFont(font_name, font_path))

    text = re.sub(r"<style[^>]*>.*?</style>", "", html_content, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "\n", text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    c = canvas.Canvas(str(out), pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont(font_name, 11)
    for line in lines:
        if y < 50:
            c.showPage()
            c.setFont(font_name, 11)
            y = height - 50
        c.drawString(50, y, line[:100])
        y -= 16
    c.save()
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Export HTML content to a .pdf file.")
    parser.add_argument("--input", "-i", help="Path to HTML input file (defaults to stdin).")
    parser.add_argument("--output", "-o", required=True, help="Output .pdf file path.")
    parser.add_argument("--font", help="Optional TrueType (.ttf) font path for ReportLab fallback.")
    args = parser.parse_args()

    html_content = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    out = html_to_pdf(html_content, args.output, font_path=args.font)
    print(str(out))


if __name__ == "__main__":
    main()
