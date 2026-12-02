#!/usr/bin/env bash
# Clean uninstaller for Traduttore PDF (preserves Input/ and Output/ PDFs)
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "==> Removing Python virtual environment, downloaded model, and build caches..."
rm -rf "$SCRIPT_DIR/.venv" \
       "$SCRIPT_DIR/models" \
       "$SCRIPT_DIR/build" \
       "$SCRIPT_DIR/dist" \
       "$SCRIPT_DIR/.pytest_cache"
find "$SCRIPT_DIR" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

echo ""
echo "Traduttore PDF uninstalled."
echo "Note: Your PDFs in Input/ and Output/ were preserved."
