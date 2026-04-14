"""Pydantic schemas for OCR pipeline."""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class OCRRequest(BaseModel):
    """Request for OCR processing."""
    extract_dates: bool = True
    extract_emails: bool = True
    extract_phones: bool = True
    extract_amounts: bool = True
    language: str = "jpn+eng"


class OCRResultItem(BaseModel):
    """Single extracted field."""
    field_type: str
    value: str
    confidence: float = Field(ge=0.0, le=1.0)
    page: int = 1


class OCRResult(BaseModel):
    """Full OCR result."""
    file_id: str
    filename: str
    file_type: str
    pages: int
    raw_text: str
    extracted_fields: list[OCRResultItem] = []
    structured_data: dict[str, list[str]] = Field(default_factory=dict)
    processing_time_ms: int
    completed_at: datetime = Field(default_factory=datetime.utcnow)


class OCRResponse(BaseModel):
    """API response wrapper."""
    success: bool
    result: Optional[OCRResult] = None
    error: Optional[str] = None


class BatchOCRResponse(BaseModel):
    """Batch processing response."""
    total: int
    succeeded: int
    failed: int
    results: list[OCRResponse] = []
