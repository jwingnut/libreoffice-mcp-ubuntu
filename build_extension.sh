#!/bin/bash
# Build libreoffice-mcp-extension.oxt from the sources in extension/
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$SCRIPT_DIR/libreoffice-mcp-extension.oxt"

rm -f "$OUT"
cd "$SCRIPT_DIR/extension"
zip -q -r -X "$OUT" . -x '*/__pycache__/*' '*.pyc'
echo "Built $OUT"
echo "Install with: unopkg add --force \"$OUT\"  (close LibreOffice first)"
