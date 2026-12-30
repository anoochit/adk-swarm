#!/usr/bin/env python3
"""Export structured JSON content to a formatted .docx document with Unicode/Thai font support."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def _apply_font(run: Any, font_name: str) -> None:
    """Set font name across standard, complex-script (Thai), and East Asian XML attributes."""
    run.font.name = font_name
    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), font_name)


def build_document(payload: dict[str, Any], output_path: str | Path) -> Path:
    """Create a formatted .docx file from a JSON-compatible dictionary."""
    doc = Document()
    font_name = str(payload.get("font", "Tahoma"))

    normal_style = doc.styles["Normal"]
    normal_style.font.name = font_name

    if title := payload.get("title"):
        p = doc.add_heading(str(title), level=0)
        for run in p.runs:
            _apply_font(run, font_name)

    for block in payload.get("blocks", []):
        btype = block.get("type", "paragraph")
        if btype == "heading":
            p = doc.add_heading(str(block.get("text", "")), level=int(block.get("level", 1)))
            for run in p.runs:
                _apply_font(run, font_name)
        elif btype == "bullets":
            for item in block.get("items", []):
                p = doc.add_paragraph(style="List Bullet")
                run = p.add_run(str(item))
                _apply_font(run, font_name)
        elif btype == "table":
            headers = block.get("headers") or []
            rows = block.get("rows") or []
            cols = len(headers) or (len(rows[0]) if rows else 0)
            if cols == 0:
                continue
            table = doc.add_table(rows=0, cols=cols)
            table.style = "Table Grid"
            if headers:
                hdr_cells = table.add_row().cells
                for idx, val in enumerate(headers):
                    run = hdr_cells[idx].paragraphs[0].add_run(str(val))
                    run.bold = True
                    _apply_font(run, font_name)
            for row in rows:
                row_cells = table.add_row().cells
                for idx, val in enumerate(row[:cols]):
                    run = row_cells[idx].paragraphs[0].add_run(str(val))
                    _apply_font(run, font_name)
        else:
            p = doc.add_paragraph()
            run = p.add_run(str(block.get("text", "")))
            _apply_font(run, font_name)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Export JSON content to a formatted .docx file.")
    parser.add_argument("--input", "-i", help="Path to JSON input file (defaults to stdin).")
    parser.add_argument("--output", "-o", required=True, help="Output .docx file path.")
    args = parser.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    payload = json.loads(raw)
    out = build_document(payload, args.output)
    print(str(out))


if __name__ == "__main__":
    main()
