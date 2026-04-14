import re
from app.models import ValidationReport, ValidationIssue

def validate_registration_number(reg_num: str) -> ValidationIssue | None:
    """Validate T+13 digit format."""
    if not reg_num:
        return ValidationIssue(
            field="registration_number",
            severity="critical",
            message="登録番号が記載されていません。"
        )
    if not re.match(r'^T[0-9]{13}$', reg_num):
        return ValidationIssue(
            field="registration_number",
            severity="critical",
            message=f"登録番号の形式が正しくありません。T+13桁で入力してください: {reg_num}"
        )
    return None

def validate_tax_breakdown(report: ValidationReport) -> list[ValidationIssue]:
    """Cross-check tax amounts match rate categories."""
    issues = []
    bd = report.tax_breakdown

    total_calc = (
        bd.standard_10pct["tax"] +
        bd.reduced_10pct["tax"] +
        bd.reduced_8pct["tax"]
    )

    if report.total_tax and total_calc > 0:
        diff = abs(total_calc - report.total_tax)
        if diff > 10:
            issues.append(ValidationIssue(
                field="tax_breakdown",
                severity="warning",
                message=f"税額合計が一致しません。計算値: {total_calc}, 記載値: {report.total_tax}"
            ))

    if report.gross_total and report.total_amount:
        diff = abs(report.gross_total - report.total_amount)
        if diff > 10:
            issues.append(ValidationIssue(
                field="gross_total",
                severity="warning",
                message="総額と（税抜＋税額）の合計が一致しません。"
            ))

    return issues

def run_tax_rules(report: ValidationReport) -> list[ValidationIssue]:
    """Run all tax validation rules."""
    issues = []

    reg_issue = validate_registration_number(report.issuer.get("registration_number"))
    if reg_issue:
        issues.append(reg_issue)

    issues.extend(validate_tax_breakdown(report))
    return issues
