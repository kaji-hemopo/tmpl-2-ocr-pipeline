"""FastAPI routes for OCR pipeline."""
import os
import json
import time
import shutil
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.models.schemas import OCRResponse, OCRResult
from app.services.ocr_service import get_ocr_service
from app.annotate import annotate_pdf_bytes


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.VERSION,
        description="Paper slip / receipt / form → structured JSON OCR pipeline",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    ocr_svc = get_ocr_service()
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)

    @app.post("/ocr", response_model=OCRResponse)
    async def ocr_file(
        file: UploadFile = File(...),
        extract_dates: bool = Form(True),
        extract_emails: bool = Form(True),
        extract_phones: bool = Form(True),
        extract_amounts: bool = Form(True),
        language: str = Form("jpn+eng"),
    ):
        """
        Upload a file (PDF, PNG, JPG, TIFF) → structured OCR result.

        Extracts:
        - Dates (Japanese + Western formats)
        - Email addresses
        - Phone numbers
        - Currency amounts
        """
        # Validate file size
        contents = await file.read()
        size_mb = len(contents) / (1024 * 1024)
        if size_mb > settings.MAX_FILE_SIZE_MB:
            raise HTTPException(400, f"File too large: {size_mb:.1f}MB (max {settings.MAX_FILE_SIZE_MB}MB)")

        # Save temp file
        suffix = Path(file.filename or "upload").suffix.lower()
        if suffix not in [".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif"]:
            raise HTTPException(400, f"Unsupported file type: {suffix}")

        temp_path = upload_dir / f"{int(time.time() * 1000)}_{file.filename or 'upload'}{suffix}"
        with open(temp_path, "wb") as f:
            f.write(contents)

        try:
            result = ocr_svc.process_file(
                str(temp_path),
                extract_dates=extract_dates,
                extract_emails=extract_emails,
                extract_phones=extract_phones,
                extract_amounts=extract_amounts,
                language=language,
            )
            return OCRResponse(success=True, result=result)
        except Exception as e:
            return OCRResponse(success=False, error=str(e))
        finally:
            # Cleanup temp file
            if temp_path.exists():
                temp_path.unlink()

    @app.post("/ocr/batch")
    async def ocr_batch(files: list[UploadFile] = File(...)):
        """Process multiple files in one request."""
        results = []
        for file in files[:10]:  # max 10 per batch
            try:
                contents = await file.read()
                suffix = Path(file.filename or "upload").suffix.lower()
                temp_path = upload_dir / f"{int(time.time() * 1000)}_{file.filename or 'upload'}{suffix}"
                with open(temp_path, "wb") as f:
                    f.write(contents)
                result = ocr_svc.process_file(str(temp_path))
                results.append(OCRResponse(success=True, result=result))
                temp_path.unlink()
            except Exception as e:
                results.append(OCRResponse(success=False, error=str(e)))

        succeeded = sum(1 for r in results if r.success)
        return JSONResponse({
            "total": len(files),
            "succeeded": succeeded,
            "failed": len(files) - succeeded,
            "results": [r.model_dump() for r in results],
        })

    @app.post("/annotate")
    async def annotate_pdf(
        file: UploadFile = File(...),
        validation_report: UploadFile = File(...),
    ):
        """
        Upload a PDF + its ValidationReport JSON → receive an annotated PDF.

        The annotated PDF highlights:
        - Registration number (yellow)
        - Issuer name (light blue)
        - Totals / amounts (green)
        - Tax amounts (orange)
        - Critical issues (red), warnings (amber), info (blue)

        Accepts two files in multipart/form-data:
          - file: the source PDF
          - validation_report: JSON file with ValidationReport object
        """
        # Validate PDF
        suffix = Path(file.filename or "upload").suffix.lower()
        if suffix != ".pdf":
            raise HTTPException(400, f"Expected PDF, got: {suffix}")

        # Read PDF bytes
        pdf_bytes = await file.read()
        size_mb = len(pdf_bytes) / (1024 * 1024)
        if size_mb > settings.MAX_FILE_SIZE_MB:
            raise HTTPException(400, f"PDF too large: {size_mb:.1f}MB")

        # Read ValidationReport JSON
        report_bytes = await validation_report.read()
        try:
            report_dict = json.loads(report_bytes)
        except json.JSONDecodeError as e:
            raise HTTPException(400, f"Invalid JSON in validation_report: {e}")

        # Import ValidationReport and build model instance
        from app.models import ValidationReport
        try:
            report = ValidationReport.model_validate(report_dict)
        except Exception as e:
            raise HTTPException(400, f"Invalid ValidationReport structure: {e}")

        # Produce annotated PDF (bytes, no disk I/O)
        try:
            annotated_bytes = annotate_pdf_bytes(pdf_bytes, report)
        except Exception as e:
            raise HTTPException(500, f"Annotation failed: {e}")

        # Save to temp file for streaming response
        out_name = Path(file.filename or "document").stem + ".annotated.pdf"
        out_path = upload_dir / out_name
        with open(out_path, "wb") as f:
            f.write(annotated_bytes)

        return FileResponse(
            out_path,
            media_type="application/pdf",
            filename=out_name,
            background=lambda: out_path.unlink(missing_ok=True),
        )

    @app.get("/health")
    async def health():
        return {"status": "ok", "version": settings.VERSION}

    return app


app = create_app()