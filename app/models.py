import uuid
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class LineItem(BaseModel):
    description: str
    quantity: float = 1.0
    unit_price: float
    amount: float
    tax_rate_category: str  # "10%標準|10%軽減|8%軽減|免税|不適用|unknown"
    tax_amount: float
    currency: str = "JPY"

class TaxBreakdown(BaseModel):
    standard_10pct: dict = Field(default_factory=lambda: {"taxable_amount": 0.0, "tax": 0.0})
    reduced_10pct:  dict = Field(default_factory=lambda: {"taxable_amount": 0.0, "tax": 0.0})
    reduced_8pct:   dict = Field(default_factory=lambda: {"taxable_amount": 0.0, "tax": 0.0})
    exempt:         dict = Field(default_factory=lambda: {"taxable_amount": 0.0, "tax": 0.0})
    no_tax:         dict = Field(default_factory=lambda: {"taxable_amount": 0.0, "tax": 0.0})

class ValidationIssue(BaseModel):
    field: str
    severity: str  # critical|warning|info
    message: str

class ValidationReport(BaseModel):
    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    processed_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "+09:00")
    filename: str = "unknown"
    pages: int = 1
    is_qualified_invoice: bool = False
    confidence: float = 0.0
    issuer: dict = Field(default_factory=lambda: {
        "name": None,
        "registration_number": None,
        "looks_registered": False,
        "registration_check": "not_verified_live"
    })
    line_items: list[LineItem] = Field(default_factory=list)
    tax_breakdown: TaxBreakdown = Field(default_factory=TaxBreakdown)
    total_amount: float = 0.0
    total_tax: float = 0.0
    gross_total: float = 0.0
    payment_terms: Optional[str] = None
    notes: Optional[str] = None
    validation_issues: list[ValidationIssue] = Field(default_factory=list)
    llm_model_used: Optional[str] = None
    processing_time_ms: int = 0
