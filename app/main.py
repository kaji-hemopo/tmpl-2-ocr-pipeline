"""
JP Invoice Validator + OCR Pipeline — unified FastAPI app.

Entry point: uvicorn app.main:app
Serves full API: /validate-invoice, /ocr, /ocr/batch, /annotate, /health
"""
import tempfile
import os

from fastapi import FastAPI, File, UploadFile, HTTPException

from app.api.routes import create_app
from app.models import ValidationReport


# Create the full app from routes.py (includes /ocr, /ocr/batch, /annotate)
app = create_app()


# Mount /validate-invoice on the unified app
@app.post("/validate-invoice", response_model=ValidationReport)
async def validate_invoice(file: UploadFile = File(...)):
    """Extract structured data from a 請求書 PDF using pdfplumber + LLM or regex fallback."""
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="PDF only")

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Max 10MB")

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    try:
        from app.extractor import extract_from_pdf
        report = extract_from_pdf(tmp_path)
        return report
    finally:
        os.unlink(tmp_path)
