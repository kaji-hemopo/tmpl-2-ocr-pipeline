"""
app/models/ — package for OCR pipeline Pydantic schemas.

Resolves naming conflict between:
  app/models/_core.py  (ValidationReport, LineItem, TaxBreakdown, ValidationIssue)
  app/models/schemas.py (OCRResponse, OCRResult, etc.)
"""
from app.models.schemas import (
    OCRRequest,
    OCRResultItem,
    OCRResult,
    OCRResponse,
    BatchOCRResponse,
)

from app.models._core import (
    ValidationReport,
    LineItem,
    TaxBreakdown,
    ValidationIssue,
)
