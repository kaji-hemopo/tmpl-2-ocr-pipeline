import re
import pdfplumber
from app.models import ValidationReport, LineItem, TaxBreakdown, ValidationIssue
import time

def extract_from_pdf(pdf_path: str) -> ValidationReport:
    """Extract text from PDF, decide on OCR, return structured report."""
    t0 = time.time()
    report = ValidationReport()

    with pdfplumber.open(pdf_path) as pdf:
        report.pages = len(pdf.pages)
        text = ""
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            text += page_text

    # Heuristic: if text is sparse, OCR would help
    if len(text.strip()) < 50:
        text = run_ocr(pdf_path)

    report = call_llm_extraction(text, pdf_path, t0)
    return report

def run_ocr(pdf_path: str) -> str:
    """Run Tesseract OCR on PDF pages (image-based PDFs)."""
    import pytesseract
    import pymupdf
    text = ""
    doc = pymupdf.open(pdf_path)
    for page in doc:
        pix = page.get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")
        import io
        img = io.BytesIO(img_bytes)
        text += pytesseract.image_to_string(img, lang="jpn+eng") or ""
        text += "\n"
    return text

def call_llm_extraction(text: str, pdf_path: str, t0) -> ValidationReport:
    """Send extracted text to LLM for structured extraction."""
    import os
    import httpx
    from app.models import ValidationReport

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        # Fallback: regex-based extraction for demo
        return regex_fallback(text, pdf_path, t0)

    import json
    prompt = build_extraction_prompt(text)

    try:
        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": "gpt-4o",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                "response_format": {"type": "json_object"}
            },
            timeout=30.0
        )
        response.raise_for_status()
        result = response.json()
        content = result["choices"][0]["message"]["content"]
        data = json.loads(content)

        report = ValidationReport(**data)
        report.processing_time_ms = int((time.time() - t0) * 1000)
        return report
    except Exception as e:
        print(f"LLM extraction failed: {e}, falling back to regex")
        return regex_fallback(text, pdf_path, t0)

SYSTEM_PROMPT = """You are a JP consumption tax expert analyzing a 請求書 (invoice) for インボイス制度 compliance.

A valid 適格請求書 (Qualified Invoice) must contain ALL of the following fields:
1. 登録番号 (Registration Number): T + 13 digits (e.g., T1234567890123)
2. 請求書発行者の氏名または名称 (Issuer name)
3. 取引日 (Transaction date): YYYY-MM-DD or JP date format
4. 取引内容 (Description of goods/services)
5. 税率区分 (Tax rate category): 10%軽減税率, 10%標準税率, 8%軽減税率, 免税, 不適用
6. 税额 (Tax amount) — per rate category
7. 合計金額 (Total amount)

Respond ONLY with valid JSON matching this schema:
{
  "is_qualified_invoice": true/false,
  "confidence": 0.0-1.0,
  "filename": "string",
  "pages": number,
  "issuer": {
    "name": "string or null",
    "registration_number": "T... or null",
    "looks_registered": true/false,
    "registration_check": "not_verified_live"
  },
  "line_items": [{"description": "string", "quantity": number, "unit_price": number, "amount": number, "tax_rate_category": "string", "tax_amount": number, "currency": "JPY"}],
  "tax_breakdown": {
    "standard_10pct": {"taxable_amount": number, "tax": number},
    "reduced_10pct": {"taxable_amount": number, "tax": number},
    "reduced_8pct": {"taxable_amount": number, "tax": number},
    "exempt": {"taxable_amount": number, "tax": 0},
    "no_tax": {"taxable_amount": number, "tax": 0}
  },
  "total_amount": number,
  "total_tax": number,
  "gross_total": number,
  "payment_terms": "string or null",
  "notes": "string or null",
  "validation_issues": [{"field": "string", "severity": "critical|warning|info", "message": "string"}]
}"""

def build_extraction_prompt(text: str) -> str:
    return f"""Extract and classify all invoice data from the following PDF text.

PDF TEXT:
---
{text}
---

Respond with valid JSON only."""

def regex_fallback(text: str, pdf_path: str, t0) -> ValidationReport:
    """Minimal regex extraction when no LLM API key available."""
    import re
    import os

    report = ValidationReport()
    report.filename = os.path.basename(pdf_path)

    reg_match = re.search(r'T[0-9]{13}', text)
    if reg_match:
        report.issuer["registration_number"] = reg_match.group()
        report.issuer["looks_registered"] = True

    name_candidates = re.findall(r'(?:株式会社|有限会社|本合同會社)[^\s]{0,50}', text)
    if name_candidates:
        report.issuer["name"] = name_candidates[0]

    tax_matches = re.findall(r'(?:消費税|税額)\s*[:：]?\s*([0-9,]+)', text)
    if tax_matches:
        try:
            report.total_tax = float(tax_matches[-1].replace(",", ""))
        except ValueError:
            pass

    total_matches = re.findall(r'(?:合計|総計|請求金額)\s*[:：]?\s*([0-9,]+)', text)
    if total_matches:
        try:
            report.total_amount = float(total_matches[-1].replace(",", ""))
            report.gross_total = report.total_amount
        except ValueError:
            pass

    report.is_qualified_invoice = bool(reg_match)
    report.confidence = 0.5 if reg_match else 0.3
    report.processing_time_ms = int((time.time() - t0) * 1000)

    if not reg_match:
        report.validation_issues.append(ValidationIssue(
            field="registration_number",
            severity="critical",
            message="登録番号（T+13桁）が見つかりません。適格請求書として認定できません。"
        ))

    return report
