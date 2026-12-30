---
name: document-export
description: Create and export downloadable files in PDF, DOCX, XLS/XLSX, CSV, and HTML formats for reports, spreadsheets, and formatted documents.
---

# Document Export Skill

Use this skill whenever the user asks to generate, export, or save a **PDF**, **DOCX** (Word), **XLS/XLSX** (Excel), **CSV**, or **HTML** file.

## Output & Delivery

- Always save generated files using `save_artifact` (with the appropriate file extension such as `.pdf`, `.docx`, `.xlsx`, `.csv`, `.html`) so the user can preview or download them in the UI.
- For **HTML** and **CSV**, you can generate the content directly and pass it to `save_artifact`.
- For binary formats (**PDF**, **DOCX**, **XLSX**), generate the file using Python (via `workspace_write` + shell execution, or a helper script) and then save it as an artifact.

## Format Guidelines

### 1. CSV (`.csv`)
- Use UTF-8 with BOM (`\ufeff`) when the data contains non-ASCII text (e.g. Thai) so Excel opens it without garbled characters.
- Quote fields containing commas, quotes, or newlines.
- Include a clear header row.

### 2. HTML (`.html`)
- Produce a self-contained, single-file HTML5 document (`<!DOCTYPE html>`) with inline `<style>` (clean typography, responsive layout, print-friendly `@media print` rules).
- Use semantic HTML (`<header>`, `<main>`, `<section>`, `<table>` with `<thead>`/`<tbody>`).
- If charts are needed, embed a lightweight CDN library (e.g. Chart.js) or clean inline SVG.

### 3. Excel (`.xlsx` / `.xls`)
- Prefer **`.xlsx`** using `openpyxl` (`pip install openpyxl` if not installed).
- Format header rows (bold, subtle fill), set reasonable column widths, and apply number/currency/date formats (`#,##0.00`).
- Freeze the header row (`ws.freeze_panes = "A2"`) for multi-row tables.

### 4. Word (`.docx`)
- Use `python-docx` (`pip install python-docx` if not installed).
- Structure with `add_heading(..., level=1..3)`, `add_paragraph(...)`, and `add_table(...)` with styled headers.
- For non-ASCII scripts (e.g. Thai), set a compatible font (such as `Tahoma`, `TH Sarabun New`, or `Noto Sans Thai`).

### 5. PDF (`.pdf`)
- Use `weasyprint` (HTML/CSS → PDF) when rich layout, tables, and styling are needed, or `reportlab` for programmatic PDFs.
- Ensure embedded/system fonts support all characters in the document (e.g. Thai/Unicode).
- Include page margins, clear hierarchy, and page numbers for multi-page reports.
