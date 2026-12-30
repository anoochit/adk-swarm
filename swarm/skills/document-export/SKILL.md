---
name: document-export
description: Create and export downloadable files in PDF, DOCX, XLS/XLSX, CSV, and HTML formats for reports, spreadsheets, and formatted documents. Use whenever the user asks to generate, export, download, or save a PDF, Word document, Excel spreadsheet, CSV, or standalone HTML report.
---

# Document Export Skill

Use this skill whenever the user asks to generate, export, download, or save a **PDF**, **DOCX** (Word), **XLS/XLSX** (Excel), **CSV**, or **HTML** file.

## Output & Delivery

1. **Choose the right format** if the user didn't specify one:
   - Tabular data for analysis → **XLSX** (formatted) or **CSV** (raw/interchange).
   - Formatted report or printable document → **PDF** or **DOCX**.
   - Interactive/web-viewable report with charts → **HTML**.
2. **Deliver via `save_artifact`**:
   - Always save the final file using `save_artifact` with the matching extension (`.pdf`, `.docx`, `.xlsx`, `.csv`, `.html`) so the user can preview or download it in the UI.
   - **Text formats (`csv`, `html`)**: Generate the content directly and pass it to `save_artifact`.
   - **Binary formats (`pdf`, `docx`, `xlsx`)**: Prefer the bundled helper scripts in `scripts/` (`export_xlsx.py`, `export_docx.py`, `export_pdf.py`) via shell execution, or write a custom Python script (via `workspace_write` + shell execution) for bespoke layouts. Verify the output file exists and is non-empty, then save it with `save_artifact`.
3. **File naming**: Use clear, descriptive, lowercase-with-hyphens filenames (e.g., `q4-sales-report.pdf`, `customer-export.csv`).

## Format Guidelines

### 1. CSV (`.csv`)
- **Encoding**: Prefix with UTF-8 BOM (`\ufeff`) when data contains non-ASCII characters (e.g., Thai, CJK) so Excel opens it without garbled text. In Python, use `encoding="utf-8-sig"`.
- **Quoting**: Use standard CSV quoting (`csv.writer`) so fields with commas, quotes, or newlines are properly escaped.
- **Structure**: Include a clear, consistent header row; avoid trailing empty columns or ragged rows.

### 2. HTML (`.html`)
- **Self-contained**: Produce a single-file HTML5 document (`<!DOCTYPE html>`) with inline `<style>` and no external CSS/local asset dependencies.
- **Layout & Print**: Use clean typography, responsive containers (`max-width`, `overflow-x: auto` on tables), and `@media print` rules for clean printing/PDF-save.
- **Semantics**: Use `<header>`, `<main>`, `<section>`, and `<table>` with `<thead>`/`<tbody>`.
- **Charts**: Embed inline SVG or a lightweight CDN library (e.g., Chart.js) when visualizations are requested.

### 3. Excel (`.xlsx` / `.xls`)
- **Library**: Prefer **`.xlsx`** using `openpyxl` (`pip install openpyxl` if missing).
- **Styling**:
  - Bold header row with subtle background fill (`PatternFill`) and bottom border.
  - Freeze the header row (`ws.freeze_panes = "A2"`) and enable auto-filter (`ws.auto_filter.ref = ws.dimensions`) for multi-row tables.
  - Auto-fit column widths based on max content length + padding (cap at a reasonable max like `50`).
- **Formatting**: Apply explicit number/currency/date formats (e.g., `#,##0.00`, `yyyy-mm-dd`) rather than storing numbers as strings.
- **Multi-sheet**: Split distinct datasets or summary vs. raw data into clearly named worksheets.

### 4. Word (`.docx`)
- **Library**: Use `python-docx` (`pip install python-docx` if missing).
- **Structure**: Use `add_heading(..., level=1..3)`, `add_paragraph(...)`, bullet/numbered lists, and `add_table(...)` with styled header rows and readable cell padding.
- **Fonts & Non-ASCII (e.g., Thai)**: Set a Unicode-compatible font (`Tahoma`, `TH Sarabun New`, or `Noto Sans Thai`) on both the style/run (`run.font.name`) and, when needed for complex scripts, the XML `w:rFonts` (`w:cs` / `w:eastAsia`) so characters render cleanly in Word and LibreOffice.

### 5. PDF (`.pdf`)
- **Library choice**:
  - **`weasyprint`** (HTML/CSS → PDF): Best for rich layouts, modern typography, tables, and multi-script text (Thai/Unicode). Use `@page` CSS rules for margins, page size (`A4` / `Letter`), and running page numbers (`@bottom-right { content: counter(page) " / " counter(pages); }`).
  - **`reportlab`**: Best for programmatic PDFs or environments where `weasyprint` system dependencies (GTK/Pango/Cairo) are unavailable. Register a TrueType Unicode font (`TTFont`) if non-ASCII characters are present.
- **Quality**: Ensure sufficient page margins, clear visual hierarchy, no clipped tables, and page numbers on multi-page reports.

## Bundled Helper Scripts (`scripts/`)
- **`scripts/export_xlsx.py`**: Reads JSON (`{"sheets": [{"name", "headers", "rows", "number_formats"}]}`) from `--input` or stdin and writes a styled `.xlsx` to `--output`.
- **`scripts/export_docx.py`**: Reads JSON (`{"title", "font", "blocks": [...]}`) from `--input` or stdin and writes a `.docx` with Unicode/Thai `w:rFonts` XML attributes to `--output`.
- **`scripts/export_pdf.py`**: Reads HTML from `--input` or stdin and writes a `.pdf` to `--output` using `weasyprint` (with `reportlab` fallback).

## Pre-Delivery Checklist
- [ ] Non-ASCII / Thai characters render without garbling or missing-glyph boxes (`□□□`).
- [ ] File is saved via `save_artifact` with the correct extension.
- [ ] Binary files were verified non-empty on disk before saving as an artifact.
