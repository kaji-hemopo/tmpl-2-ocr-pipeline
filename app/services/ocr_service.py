"""OCR service — pdfplumber + Tesseract pipeline for paper slip → structured data."""
import re
import time
import uuid
import hashlib
from pathlib import Path
from typing import Optional

import pdfplumber
from PIL import Image
import pytesseract

from app.core.config import get_settings
from app.models.schemas import OCRResult, OCRResultItem, OCRResponse


class OCRService:
    """Handles OCR from paper slips, receipts, forms → structured JSON."""

    def __init__(self):
        self.settings = get_settings()

    def process_file(self, filepath: str, extract_dates=True, extract_emails=True,
                     extract_phones=True, extract_amounts=True,
                     language: str = "jpn+eng") -> OCRResult:
        """
        Full pipeline: upload → OCR → structured extraction.
        Works with PDF, PNG, JPG, JPEG, TIFF.
        """
        start = time.time()
        file_id = hashlib.md5(filepath.encode()).hexdigest()[:8]
        path = Path(filepath)
        suffix = path.suffix.lower()

        # 1. Extract raw text from file
        if suffix == ".pdf":
            raw_text = self._extract_from_pdf(filepath)
        elif suffix in [".png", ".jpg", ".jpeg", ".tiff", ".tif"]:
            raw_text = self._extract_from_image(filepath, lang=language)
        else:
            raise ValueError(f"Unsupported file type: {suffix}")

        # 2. Extract structured fields
        extracted_fields: list[OCRResultItem] = []
        structured: dict[str, list[str]] = {}

        if extract_dates:
            dates = self._extract_dates(raw_text)
            for d in dates:
                extracted_fields.append(OCRResultItem(field_type="date", value=d, confidence=0.85))
            structured["dates"] = dates

        if extract_emails:
            emails = self._extract_emails(raw_text)
            for e in emails:
                extracted_fields.append(OCRResultItem(field_type="email", value=e, confidence=0.95))
            structured["emails"] = emails

        if extract_phones:
            phones = self._extract_phones(raw_text)
            for p in phones:
                extracted_fields.append(OCRResultItem(field_type="phone", value=p, confidence=0.80))
            structured["phones"] = phones

        if extract_amounts:
            amounts = self._extract_amounts(raw_text)
            for a in amounts:
                extracted_fields.append(OCRResultItem(field_type="amount", value=a, confidence=0.75))
            structured["amounts"] = amounts

        elapsed_ms = int((time.time() - start) * 1000)

        return OCRResult(
            file_id=file_id,
            filename=path.name,
            file_type=suffix[1:],
            pages=self._count_pages(filepath),
            raw_text=raw_text,
            extracted_fields=extracted_fields,
            structured_data=structured,
            processing_time_ms=elapsed_ms,
        )

    def _extract_from_pdf(self, filepath: str) -> str:
        """Extract text from PDF using pdfplumber (preserves Japanese)."""
        texts = []
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    texts.append(text)
        return "\n\n".join(texts)

    def _extract_from_image(self, filepath: str, lang: str = "jpn+eng") -> str:
        """Extract text from image using Tesseract OCR."""
        config = self.settings.TESSERACT_CONFIG
        try:
            text = pytesseract.image_to_string(Image.open(filepath), lang=lang, config=config)
        except Exception:
            # Fallback to English if Japanese fails
            text = pytesseract.image_to_string(Image.open(filepath), lang="eng", config=config)
        return text

    def _count_pages(self, filepath: str) -> int:
        """Count pages in a PDF or 1 for images."""
        suffix = Path(filepath).suffix.lower()
        if suffix == ".pdf":
            try:
                with pdfplumber.open(filepath) as pdf:
                    return len(pdf.pages)
            except Exception:
                return 1
        return 1

    def _extract_dates(self, text: str) -> list[str]:
        """Extract dates matching common Japanese/Western patterns."""
        dates = []
        for pattern in self.settings.DATE_PATTERNS:
            matches = re.findall(pattern, text)
            dates.extend(matches)
        return list(dict.fromkeys(dates))  # deduplicate preserving order

    def _extract_emails(self, text: str) -> list[str]:
        """Extract email addresses."""
        pattern = self.settings.EMAIL_PATTERN
        emails = re.findall(pattern, text)
        return list(dict.fromkeys(emails))

    def _extract_phones(self, text: str) -> list[str]:
        """Extract phone numbers."""
        phones = []
        for pattern in self.settings.PHONE_PATTERNS:
            matches = re.findall(pattern, text)
            phones.extend(matches)
        return list(dict.fromkeys(phones))

    def _extract_amounts(self, text: str) -> list[str]:
        """Extract currency amounts."""
        amounts = re.findall(self.settings.CURRENCY_PATTERN, text)
        cleaned = []
        for a in amounts:
            # Normalize: remove spaces, normalize yen symbol
            normalized = a.replace(" ", "").replace("　", "")
            if normalized not in cleaned:
                cleaned.append(normalized)
        return cleaned[:20]  # cap at 20


def get_ocr_service() -> OCRService:
    return OCRService()
