#!/bin/bash
# TMPL-2 OCR Pipeline — Railway Deployment Script
# Usage: ./deploy.sh

set -e

echo "=== TMPL-2 OCR Pipeline → Railway ==="

# Check auth
if ! railway status &>/dev/null; then
  echo "Not logged in. Run: railway login"
  exit 1
fi

# Init (if not already linked)
if [ ! -f railway.json ]; then
  echo "Linking project..."
  railway init
fi

# Set env vars (replace with your keys)
echo "Setting environment variables..."
railway variables set DEBUG false
railway variables set MAX_FILE_SIZE_MB 10
railway variables set TESSERACT_LANG jpn+eng
railway variables set OPENAI_API_KEY "$OPENAI_API_KEY"
railway variables set TESSERACT_CMD tesseract

# Deploy
echo "Deploying..."
railway up

echo "Done. Check: railway status"
echo ""
echo "To test locally:"
echo "  docker compose up --build"
echo "  curl -F 'file=@sample_invoices/sample_invoice_001.pdf' http://localhost:8000/validate-invoice"