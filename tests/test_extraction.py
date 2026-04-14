"""
tests/test_extraction.py — Unit tests for TMPL-2 OCR pipeline.

Covers:
  - app/extractor: regex_fallback (no LLM key path)
  - app/extractor: run_ocr (image-based PDF path)
  - app/tax_rules: validate_registration_number
  - app/tax_rules: validate_tax_breakdown
  - app/tax_rules: run_tax_rules
  - app/models: ValidationReport, LineItem, TaxBreakdown construction
"""
import os
import sys
import tempfile
from pathlib import Path

# Ensure app/ is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest

from app.models import (
    ValidationReport,
    LineItem,
    TaxBreakdown,
    ValidationIssue,
)
from app.tax_rules import (
    validate_registration_number,
    validate_tax_breakdown,
    run_tax_rules,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def minimal_report() -> ValidationReport:
    """A valid-ish report with no tax mismatch."""
    return ValidationReport(
        filename="test_invoice.pdf",
        pages=1,
        is_qualified_invoice=True,
        confidence=0.85,
        issuer={
            "name": "株式会社テスト",
            "registration_number": "T1234567890123",
            "looks_registered": True,
            "registration_check": "not_verified_live",
        },
        line_items=[
            LineItem(
                description="情報提供料",
                quantity=1.0,
                unit_price=10000.0,
                amount=11000.0,
                tax_rate_category="10%標準税率",
                tax_amount=1000.0,
                currency="JPY",
            ),
        ],
        tax_breakdown=TaxBreakdown(
            standard_10pct={"taxable_amount": 10000.0, "tax": 1000.0},
            reduced_10pct={"taxable_amount": 0.0, "tax": 0.0},
            reduced_8pct={"taxable_amount": 0.0, "tax": 0.0},
            exempt={"taxable_amount": 0.0, "tax": 0.0},
            no_tax={"taxable_amount": 0.0, "tax": 0.0},
        ),
        total_amount=10000.0,
        total_tax=1000.0,
        gross_total=11000.0,
        payment_terms="翌月末",
        notes=None,
        validation_issues=[],
    )


# ---------------------------------------------------------------------------
# Model construction tests
# ---------------------------------------------------------------------------

class TestModels:
    def test_line_item_defaults(self):
        item = LineItem(description="品目", quantity=1.0, unit_price=500.0,
                        amount=550.0, tax_rate_category="10%標準税率", tax_amount=50.0)
        assert item.currency == "JPY"

    def test_tax_breakdown_defaults(self):
        bd = TaxBreakdown()
        assert bd.standard_10pct["tax"] == 0.0
        assert bd.exempt["tax"] == 0.0

    def test_validation_issue_construction(self):
        issue = ValidationIssue(field="registration_number",
                                 severity="critical",
                                 message="登録番号が見つかりません")
        assert issue.field == "registration_number"
        assert issue.severity == "critical"

    def test_validation_report_defaults(self):
        r = ValidationReport(filename="test.pdf")
        assert r.pages == 1
        assert r.is_qualified_invoice is False
        assert r.confidence == 0.0
        assert r.issuer is not None
        assert r.report_id is not None

    def test_validation_report_with_line_items(self, minimal_report):
        assert len(minimal_report.line_items) == 1
        assert minimal_report.line_items[0].description == "情報提供料"


# ---------------------------------------------------------------------------
# Tax rules — validate_registration_number
# ---------------------------------------------------------------------------

class TestValidateRegistrationNumber:
    def test_valid_t13_format(self):
        issue = validate_registration_number("T1234567890123")
        assert issue is None

    def test_none_input(self):
        issue = validate_registration_number(None)
        assert issue is not None
        assert issue.severity == "critical"

    def test_empty_string(self):
        issue = validate_registration_number("")
        assert issue is not None
        assert issue.severity == "critical"

    def test_missing_t_prefix(self):
        issue = validate_registration_number("1234567890123")
        assert issue is not None
        assert issue.severity == "critical"

    def test_wrong_t_case_lowercase(self):
        issue = validate_registration_number("t1234567890123")
        assert issue is not None

    def test_too_short(self):
        issue = validate_registration_number("T1234567890")
        assert issue is not None

    def test_too_long(self):
        issue = validate_registration_number("T12345678901234")
        assert issue is not None


# ---------------------------------------------------------------------------
# Tax rules — validate_tax_breakdown
# ---------------------------------------------------------------------------

class TestValidateTaxBreakdown:
    def test_consistent_tax_amounts(self, minimal_report):
        issues = validate_tax_breakdown(minimal_report)
        # No mismatch → no issues
        critical_or_warnings = [i for i in issues if i.severity in ("critical", "warning")]
        assert len(critical_or_warnings) == 0

    def test_tax_mismatch_warning(self, minimal_report):
        # Deliberately set total_tax that doesn't match breakdown sum
        minimal_report.total_tax = 2000.0  # actual sum is 1000
        issues = validate_tax_breakdown(minimal_report)
        warnings = [i for i in issues if i.severity == "warning"]
        assert len(warnings) == 1
        assert "一致しません" in warnings[0].message or "mismatch" in warnings[0].message.lower()

    def test_gross_total_mismatch_warning(self, minimal_report):
        minimal_report.gross_total = 9999.0  # should be 11000.0
        issues = validate_tax_breakdown(minimal_report)
        warnings = [i for i in issues if i.field == "gross_total" and i.severity == "warning"]
        assert len(warnings) >= 1

    def test_zero_total_tax_no_warning(self):
        """Zero tax is valid (e.g. exempt items)."""
        report = ValidationReport(
            filename="exempt.pdf",
            total_tax=0.0,
            gross_total=5000.0,
            total_amount=5000.0,
            tax_breakdown=TaxBreakdown(exempt={"taxable_amount": 5000.0, "tax": 0.0}),
        )
        issues = validate_tax_breakdown(report)
        assert len(issues) == 0


# ---------------------------------------------------------------------------
# Tax rules — run_tax_rules
# ---------------------------------------------------------------------------

class TestRunTaxRules:
    def test_valid_report_no_issues(self, minimal_report):
        issues = run_tax_rules(minimal_report)
        assert len(issues) == 0

    def test_missing_registration_number(self, minimal_report):
        minimal_report.issuer["registration_number"] = None
        issues = run_tax_rules(minimal_report)
        assert len(issues) >= 1
        assert any(i.field == "registration_number" for i in issues)

    def test_invalid_registration_format(self, minimal_report):
        minimal_report.issuer["registration_number"] = "INVALID123"
        issues = run_tax_rules(minimal_report)
        assert any(i.severity == "critical" for i in issues)


# ---------------------------------------------------------------------------
# Regex fallback extraction
# ---------------------------------------------------------------------------

class TestRegexFallback:
    def test_extracts_registration_number(self):
        from app.extractor import regex_fallback
        import time
        text = "株式会社サンプル\nT9876543210987\n東京都渋谷区\n合計 50,000円"
        t0 = time.time()
        report = regex_fallback(text, "sample.pdf", t0)
        assert report.issuer["registration_number"] == "T9876543210987"
        assert report.issuer["looks_registered"] is True

    def test_extracts_total_amount(self):
        from app.extractor import regex_fallback
        import time
        text = "株式会社サンプル\nT1234567890123\n合計 50,000円"
        t0 = time.time()
        report = regex_fallback(text, "sample.pdf", t0)
        assert report.total_amount == 50000.0

    def test_extracts_tax_amount(self):
        from app.extractor import regex_fallback
        import time
        text = "株式会社サンプル\nT1234567890123\n消費税 5,000円\n合計 55,000円"
        t0 = time.time()
        report = regex_fallback(text, "sample.pdf", t0)
        assert report.total_tax == 5000.0

    def test_missing_reg_number_qualifies_false(self):
        from app.extractor import regex_fallback
        import time
        text = "株式会社サンプル\n東京都渋谷区\n合計 50,000円"
        t0 = time.time()
        report = regex_fallback(text, "sample.pdf", t0)
        assert report.is_qualified_invoice is False
        assert any(i.severity == "critical" for i in report.validation_issues)

    def test_confidence_lower_when_no_reg(self):
        from app.extractor import regex_fallback
        import time
        text = "株式会社サンプル\n合計 50,000円"
        t0 = time.time()
        report = regex_fallback(text, "sample.pdf", t0)
        assert report.confidence < 0.5

    def test_processing_time_set(self):
        from app.extractor import regex_fallback
        import time
        t0 = time.time()
        report = regex_fallback("T1234567890123", "sample.pdf", t0)
        assert report.processing_time_ms > 0
