"""
annotate.py — PDF annotation with pymupdf.

Takes a PDF path + ValidationReport → returns path to annotated PDF.
Highlights:
  - Registration number (yellow)
  - Issuer name (light blue)
  - Amounts / totals (green)
  - Tax amounts (orange)
  - Critical validation issues (red)
  - Warning validation issues (orange)
  - Info issues (blue)
"""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Optional

import pymupdf

from app.models import ValidationReport


# Color palette: (r, g, b) in 0–1
COLOR_REG_NUMBER   = (1.0, 0.95, 0.0)   # yellow
COLOR_ISSUER       = (0.6, 0.8, 1.0)    # light blue
COLOR_TOTAL        = (0.4, 0.9, 0.4)    # green
COLOR_TAX          = (1.0, 0.6, 0.0)    # orange
COLOR_CRITICAL     = (1.0, 0.2, 0.2)    # red
COLOR_WARNING      = (1.0, 0.7, 0.2)    # amber
COLOR_INFO         = (0.3, 0.6, 1.0)    # blue
COLOR_LINE_ITEM    = (0.7, 1.0, 0.7)    # pale green

# How many characters around the match to also highlight
SURROUND = 10


def annotate_pdf(pdf_path: str, report: ValidationReport, output_path: Optional[str] = None) -> str:
    """
    Open pdf_path, draw colored highlights for each extracted field,
    save to output_path (or <pdf_path>.annotated.pdf) and return the saved path.
    """
    doc = pymupdf.open(pdf_path)
    if doc.page_count == 0:
        raise ValueError(f"PDF has no pages: {pdf_path}")

    # Collect all page texts so we can find field positions
    page_texts: list[str] = []
    for page in doc:
        page_texts.append(page.get_text())

    # ---------- registration number ----------
    reg_num = report.issuer.get("registration_number")
    if reg_num:
        _highlight_pattern(doc, page_texts, reg_num, COLOR_REG_NUMBER, width=2)

    # ---------- issuer name ----------
    issuer_name = report.issuer.get("name")
    if issuer_name:
        _highlight_pattern(doc, page_texts, issuer_name, COLOR_ISSUER, width=1.5)

    # ---------- amounts ----------
    if report.total_amount:
        # Try to find the exact formatted string in text
        _highlight_number(doc, page_texts, report.total_amount, COLOR_TOTAL, width=1.5)

    if report.total_tax:
        _highlight_number(doc, page_texts, report.total_tax, COLOR_TAX, width=1.5)

    if report.gross_total:
        _highlight_number(doc, page_texts, report.gross_total, COLOR_TOTAL, width=1.5)

    # ---------- line items ----------
    for item in report.line_items:
        if item.description:
            _highlight_pattern(doc, page_texts, item.description[:30], COLOR_LINE_ITEM, width=1)
        if item.amount:
            _highlight_number(doc, page_texts, item.amount, COLOR_LINE_ITEM, width=1)

    # ---------- validation issues (highlight the field mentioned) ----------
    for issue in report.validation_issues:
        color = _issue_color(issue.severity)
        field_value = _extract_field_value_from_issue(issue, report)
        if field_value:
            _highlight_pattern(doc, page_texts, str(field_value)[:40], color, width=2)

    # ---------- save ----------
    if output_path is None:
        output_path = str(pdf_path).replace(".pdf", ".annotated.pdf")

    doc.save(output_path, garbage=4, deflate=True)
    doc.close()
    return output_path


def annotate_pdf_bytes(pdf_bytes: bytes, report: ValidationReport) -> bytes:
    """Return annotated PDF as bytes (no disk I/O)."""
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")

    page_texts: list[str] = []
    for page in doc:
        page_texts.append(page.get_text())

    reg_num = report.issuer.get("registration_number")
    if reg_num:
        _highlight_pattern(doc, page_texts, reg_num, COLOR_REG_NUMBER, width=2)

    issuer_name = report.issuer.get("name")
    if issuer_name:
        _highlight_pattern(doc, page_texts, issuer_name, COLOR_ISSUER, width=1.5)

    if report.total_amount:
        _highlight_number(doc, page_texts, report.total_amount, COLOR_TOTAL, width=1.5)
    if report.total_tax:
        _highlight_number(doc, page_texts, report.total_tax, COLOR_TAX, width=1.5)
    if report.gross_total:
        _highlight_number(doc, page_texts, report.gross_total, COLOR_TOTAL, width=1.5)

    for item in report.line_items:
        if item.description:
            _highlight_pattern(doc, page_texts, item.description[:30], COLOR_LINE_ITEM, width=1)
        if item.amount:
            _highlight_number(doc, page_texts, item.amount, COLOR_LINE_ITEM, width=1)

    for issue in report.validation_issues:
        color = _issue_color(issue.severity)
        field_value = _extract_field_value_from_issue(issue, report)
        if field_value:
            _highlight_pattern(doc, page_texts, str(field_value)[:40], color, width=2)

    buf = io.BytesIO()
    doc.save(buf, garbage=4, deflate=True)
    doc.close()
    buf.seek(0)
    return buf.read()


# ------------------------------------------------------------------
# Internal helpers
# ------------------------------------------------------------------

def _highlight_pattern(doc: pymupdf.Document, page_texts: list[str], pattern: str,
                       color: tuple[float, float, float], width: float = 1.5) -> None:
    """Highlight all occurrences of `pattern` on the correct page."""
    if not pattern or len(pattern) < 2:
        return
    # Escape special regex chars in the pattern string
    escaped = re.escape(pattern)
    for page_idx, page_text in enumerate(page_texts):
        for m in re.finditer(escaped, page_text):
            start = m.start()
            # Approximate bounding box: find character positions in the raw pymupdf text
            _add_rect_highlight(doc[page_idx], page_text, start, len(pattern), color, width)


def _highlight_number(doc: pymupdf.Document, page_texts: list[str], value: float,
                      color: tuple[float, float, float], width: float = 1.5) -> None:
    """Highlight a numeric value formatted as it might appear in the PDF."""
    # Try integer first, then formatted with commas
    for fmt in [str(int(value)), f"{int(value):,}", str(value)]:
        if fmt in "".join(page_texts):
            _highlight_pattern(doc, page_texts, fmt, color, width)
            break


def _add_rect_highlight(page: pymupdf.Page, page_text: str, char_start: int,
                        char_len: int, color: tuple[float, float, float],
                        stroke_width: float = 1.5) -> None:
    """
    Approximate a text rectangle from character offsets.
    Uses pymupdf's text recording to find the span containing char_start.
    """
    # pymupdf doesn't give direct char-level bboxes via plain text.
    # Use search with the text snippet to get the first match's rect.
    # We search for a short slice of text around char_start.
    snippet_start = max(0, char_start - SURROUND)
    snippet_end   = min(len(page_text), char_start + char_len + SURROUND)
    snippet = page_text[snippet_start:snippet_end].strip()

    if not snippet:
        return

    # Get the FIRST match on this page's visual representation
    # We need the exact text — retrieve using text_page with dict flag
    clip = None
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:  # not text block
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                span_text = span["text"]
                if snippet[:10].strip() in span_text or span_text.startswith(snippet[:5]):
                    # Found the span — use its bounding box
                    x0 = span["bbox"][0]
                    y0 = span["bbox"][1]
                    x1 = span["bbox"][2]
                    y1 = span["bbox"][3]
                    rect = pymupdf.Rect(x0 - 2, y0 - 2, x1 + 2, y1 + 2)
                    page.draw_rect(rect, color=color, fill=color, fill_opacity=0.2,
                                   stroke_opacity=0.8, width=stroke_width)
                    return

    # Fallback: do a plain text search for snippet
    hits = page.search_for(snippet[:20].strip(), quads=False)
    if hits:
        r = hits[0]
        # Expand the rect slightly
        r.x0 -= 3; r.y0 -= 3; r.x1 += 3; r.y1 += 3
        page.draw_rect(r, color=color, fill=color, fill_opacity=0.2,
                       stroke_opacity=0.8, width=stroke_width)


def _issue_color(severity: str) -> tuple[float, float, float]:
    if severity == "critical":
        return COLOR_CRITICAL
    elif severity == "warning":
        return COLOR_WARNING
    else:
        return COLOR_INFO


def _extract_field_value_from_issue(issue, report: ValidationReport):
    """Pull the relevant field value from the report based on issue.field name."""
    field_map = {
        "registration_number": report.issuer.get("registration_number"),
        "name": report.issuer.get("name"),
        "total_amount": report.total_amount,
        "total_tax": report.total_tax,
        "gross_total": report.gross_total,
    }
    return field_map.get(issue.field)
