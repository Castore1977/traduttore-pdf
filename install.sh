#!/usr/bin/env bash
# Installer for Traduttore PDF Offline (Linux / macOS)
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "==> Creating virtual environment (.venv) and installing dependencies..."
if command -v uv >/dev/null 2>&1; then
    uv venv .venv --python 3.11 || uv venv .venv
    uv pip install --python .venv/bin/python -r requirements.txt
else
    python3 -m venv .venv
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -r requirements.txt
fi

mkdir -p Input Output models

echo "==> Downloading and converting offline model (Helsinki-NLP/opus-mt-en-it -> CTranslate2 int8)..."
.venv/bin/python setup_model.py

chmod +x "$SCRIPT_DIR/uninstall.sh" 2>/dev/null || true

echo ""
echo "Traduttore PDF installed successfully!"
echo "Launch the desktop GUI:"
echo "  .venv/bin/python gui_app.py"
echo "Or translate via CLI:"
echo "  .venv/bin/python translate_pdf.py --input Input/document.pdf --output Output/document_it.pdf"
