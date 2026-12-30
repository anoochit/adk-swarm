#!/usr/bin/env python3
"""Export structured JSON data to a formatted .xlsx workbook."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


HEADER_FILL = PatternFill(start_color="E8EEF5", end_color="E8EEF5", fill_type="solid")
HEADER_FONT = Font(bold=True, size=11)
HEADER_BORDER = Border(bottom=Side(style="thin", color="B0BEC5"))
MAX_COL_WIDTH = 50


def build_workbook(payload: dict[str, Any], output_path: str | Path) -> Path:
    """Create a formatted .xlsx file from a JSON-compatible dictionary."""
    wb = Workbook()
    sheets = payload.get("sheets") or [payload]

    for idx, sheet_spec in enumerate(sheets):
        ws = wb.active if idx == 0 else wb.create_sheet()
        ws.title = str(sheet_spec.get("name", f"Sheet{idx + 1}"))[:31]

        headers: list[Any] = sheet_spec.get("headers") or []
        rows: list[list[Any]] = sheet_spec.get("rows") or []
        number_formats: dict[str, str] = sheet_spec.get("number_formats") or {}

        if headers:
            ws.append(headers)
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.font = HEADER_FONT
                cell.fill = HEADER_FILL
                cell.border = HEADER_BORDER
            ws.freeze_panes = "A2"

        for row in rows:
            ws.append(row)

        if number_formats:
            start_row = 2 if headers else 1
            for col_key, fmt in number_formats.items():
                col_idx = int(col_key) + 1  # 0-based index in JSON -> 1-based in openpyxl
                for r in range(start_row, ws.max_row + 1):
                    ws.cell(row=r, column=col_idx).number_format = fmt

        if headers and rows:
            ws.auto_filter.ref = ws.dimensions

        for col_idx in range(1, ws.max_column + 1):
            max_len = 0
            for r in range(1, ws.max_row + 1):
                val = ws.cell(row=r, column=col_idx).value
                if val is not None:
                    max_len = max(max_len, len(str(val)))
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, MAX_COL_WIDTH)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Export JSON data to a formatted .xlsx file.")
    parser.add_argument("--input", "-i", help="Path to JSON input file (defaults to stdin).")
    parser.add_argument("--output", "-o", required=True, help="Output .xlsx file path.")
    args = parser.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8") if args.input else sys.stdin.read()
    payload = json.loads(raw)
    out = build_workbook(payload, args.output)
    print(str(out))


if __name__ == "__main__":
    main()
