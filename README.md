# TMPL-2 — JP Tax Invoice OCR Pipeline

**Status:** ✅ Integration Tested | Deployment wiring added
**Pattern:** PDF invoice upload → OCR → LLM structured extraction → validation report + annotated PDF
**Jobs This Matches:** 消費税, 請求書, インボイス, PDF parsing, 自動化, 仕訳
**Est. Value:** ¥300k–¥2M/project or ¥50k–¥200k/mo retainer

---

## What It Does

Upload a JP 請求書/PDF → pdfplumber extracts text → GPT-4o extracts structured data → returns JSON validation report (適格請求書判定) + annotated PDF.

**Key endpoints:**
- `POST /validate-invoice` — PDF → JSON validation report
- `POST /ocr` — PDF → raw text
- `POST /ocr/batch` — Multiple PDFs → array of texts
- `POST /annotate` — PDF + ValidationReport → annotated PDF (highlighted fields)
- `GET /health` — Health check

---

## Stack

- **Framework:** FastAPI (uvicorn)
- **PDF text:** pdfplumber
- **OCR:** Tesseract (local Japanese) — fallback when GPT-4o can't parse
- **LLM:** GPT-4o (requires `OPENAI_API_KEY`)
- **Deployment:** Railway (Dockerfile provided)

---

## Quick Start (Local)

```bash
cd TMPL-2_ocr_pipeline

# Install deps
pip install -r requirements.txt

# Test with sample invoice
curl -F 'file=@sample_invoices/sample_invoice_001.pdf' http://localhost:8000/validate-invoice

# Or with Docker
docker compose up --build
```

---

## Deploy to Railway

```bash
cd TMPL-2_ocr_pipeline

# Login (one-time)
railway login

# Init project
railway init

# Set required env vars
railway variables set OPENAI_API_KEY <your-key>

# Deploy
railway up

# Or run the deploy script
chmod +x deploy.sh && ./deploy.sh
```

**Required env vars on Railway:**
- `OPENAI_API_KEY` — GPT-4o access (get from platform.openai.com)
- `TESSERACT_CMD` — defaults to `tesseract` (installed in Docker image)

**Optional env vars:**
- `DEBUG=false`
- `MAX_FILE_SIZE_MB=10`
- `TESSERACT_LANG=jpn+eng`

---

## Railway Config

`Railway.toml` is pre-configured for Docker deployment with port binding to `$PORT`.

---

## Test the Deployment

```bash
# Health check
curl https://<your-railway-url>/health

# Full validation flow
curl -F 'file=@sample_invoices/sample_invoice_001.pdf' https://<your-railway-url>/validate-invoice
```

---

## Build Log

| Date | Increment |
|------|-----------|
| 2026-04-13 08:38 | Scaffold created |
| 2026-04-13 10:26 | App wiring, models conflict resolved, integration tests passed |
| 2026-04-13 10:50 | Railway.toml added, docker-compose env vars expanded, deploy.sh updated |

---

## Next: Ready to Bid

TMPL-2 is deployment-ready. Next beat: scan for matching OCR/PDF/請求書 listings on Lancers/Freelance Market. When match found → use template to bid fast.

---

*Template owner: Odie | Investment: Jackson's time + ¥1.5M/mo target*