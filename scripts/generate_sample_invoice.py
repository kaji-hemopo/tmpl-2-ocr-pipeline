#!/usr/bin/env python3
"""Generate a synthetic Japanese invoice PDF for testing the OCR pipeline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pymupdf


def create_sample_invoice(output_path: Path) -> None:
    """Create a synthetic 請求書-style invoice PDF."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)  # A4

    # ── Drawing/text helpers ────────────────────────────────────────
    def filled_rect(x0, y0, x1, y1, fill=None, fill_opacity=1.0):
        r = pymupdf.Rect(x0, y0, x1, y1)
        if fill:
            page.draw_rect(r, color=None, fill=fill, fill_opacity=fill_opacity, width=0)
        return r

    def text(x, y, size, string, color=(0, 0, 0)):
        """Insert plain text at position."""
        page.insert_text((x, y), string, fontsize=size, color=color)

    def textbox(x, y, w, h, size, string, color=(0, 0, 0), align=0):
        """Insert text in a bounding box."""
        r = pymupdf.Rect(x, y - size - 2, x + w, y + 2)
        page.insert_textbox(r, string, fontsize=size, color=color, align=align)

    def header_text(x, y, size, string, color=(1, 1, 1)):
        r = filled_rect(x - 3, y - size - 4, 565, y + 4, fill=(0.2, 0.2, 0.45))
        page.insert_text((x, y), string, fontsize=size, color=color)
        return y

    # ── Header ───────────────────────────────────────────────────────
    header_text(40, 62, 22, "請  求  書")
    text(380, 52, 8, "INV-2026-0413")
    text(380, 63, 8, "2026年4月13日")
    text(380, 74, 8, "支払期限: 2026年4月28日")

    # ── Issuer block ─────────────────────────────────────────────────
    text(40, 115, 9, "【発行者】")
    text(40, 128, 9, "株式会社サンプルエンタテインメント")
    text(40, 139, 8, "T1234567890123  (適格請求書発行事業者登録番号)")
    text(40, 150, 8, "〒100-0001  東京都千代田区千代田1-1-1")
    text(40, 161, 8, "TEL: 03-1234-5678   billing@sample-ent.co.jp")

    # ── Buyer block ─────────────────────────────────────────────────
    text(320, 115, 9, "【請求先】")
    text(320, 128, 9, "杰克テスト株式会社")
    text(320, 139, 8, "T9876543210987")
    text(320, 150, 8, "〒530-0001  大阪府大阪市北区梅田1-1-1")
    text(320, 161, 8, "TEL: 06-9876-5432")

    # ── Divider ──────────────────────────────────────────────────────
    page.draw_line(pymupdf.Point(30, 178), pymupdf.Point(565, 178),
                   color=(0.5, 0.5, 0.6), width=0.8)

    # ── Table header ─────────────────────────────────────────────────
    col_specs = [
        (30, 183, 380, "品目 / 事項"),
        (380, 183, 440, "数量"),
        (440, 183, 510, "単価"),
        (510, 183, 565, "金額"),
    ]
    for x0, y0, x1, label in col_specs:
        r = filled_rect(x0, y0, x1, y0 + 18, fill=(0.75, 0.80, 0.92), fill_opacity=1.0)
        page.insert_text((x0 + 3, y0 + 12), label, fontsize=8, color=(0.1, 0.1, 0.35))

    # ── Line items ───────────────────────────────────────────────────
    items = [
        ("LINE Bot 開発 / メッセージング機能設計・実装", "1", "420,000", "\\420,000"),
        ("FastAPI ダッシュボード設計・開発", "1", "180,000", "\\180,000"),
        ("インフラ設計・Terraform IaC テンプレート", "1", "60,000", "\\60,000"),
    ]

    y = 205
    for i, (desc, qty, unit, amount) in enumerate(items):
        row_h = 24
        fill_c = (0.93, 0.95, 1.0) if i % 2 == 0 else (1, 1, 1)
        filled_rect(30, y, 565, y + row_h, fill=fill_c)
        page.draw_rect(pymupdf.Rect(30, y, 565, y + row_h),
                       color=(0.8, 0.8, 0.9), fill=None, width=0.3)
        page.insert_text((35, y + 13), desc, fontsize=7.5)
        page.insert_text((390, y + 13), qty, fontsize=8)
        page.insert_text((445, y + 13), unit, fontsize=8)
        page.insert_text((515, y + 13), amount, fontsize=8)
        y += row_h

    # ── Totals ───────────────────────────────────────────────────────
    y += 8
    page.draw_line(pymupdf.Point(350, y), pymupdf.Point(565, y),
                   color=(0.5, 0.5, 0.6), width=0.5)

    y += 16
    page.insert_text((355, y), "小計:", fontsize=9)
    page.insert_text((485, y), "\\660,000", fontsize=9)

    y += 16
    page.insert_text((355, y), "消費税 (10%):", fontsize=9)
    page.insert_text((485, y), "\\66,000", fontsize=9)

    y += 16
    filled_rect(345, y - 13, 565, y + 4, fill=(0.97, 0.90, 0.90))
    page.insert_text((355, y), "請求合計:", fontsize=11)
    page.insert_text((470, y), "\\726,000", fontsize=11, color=(0.7, 0.05, 0.05))

    y += 20
    page.insert_text((355, y), "registration_number: T1234567890123", fontsize=7.5,
                     color=(0.45, 0.45, 0.45))
    y += 11
    page.insert_text((355, y), "payment_terms: 翌月末払い / 銀行振込", fontsize=7.5,
                     color=(0.45, 0.45, 0.45))

    # ── Footer ──────────────────────────────────────────────────────
    page.draw_line(pymupdf.Point(30, 785), pymupdf.Point(565, 785),
                   color=(0.7, 0.7, 0.7), width=0.3)
    page.insert_text((30, 796), "本請求書に関するお問い合わせ: billing@sample-ent.co.jp / TEL 03-1234-5678",
                    fontsize=7, color=(0.4, 0.4, 0.4))
    page.insert_text((30, 808), "株式会社サンプルエンタテインメント | 東京都千代田区千代田1-1-1 | 適格請求書発行事業者 T1234567890123",
                    fontsize=7, color=(0.4, 0.4, 0.4))

    doc.save(str(output_path), garbage=4, deflate=True)
    doc.close()
    print(f"Created: {output_path}  ({output_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    out = Path(__file__).parent.parent / "sample_invoices" / "sample_invoice_001.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    create_sample_invoice(out)
