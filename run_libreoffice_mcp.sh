#!/bin/bash
# Run the LibreOffice MCP server for Claude Code / Claude Desktop
#
# Looks for a virtual environment in this order:
#   1. $LIBREOFFICE_MCP_VENV (if set)
#   2. .venv next to this script
#   3. venv next to this script

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

VENV_PATH=""
for candidate in "${LIBREOFFICE_MCP_VENV:-}" "$SCRIPT_DIR/.venv" "$SCRIPT_DIR/venv"; do
    if [ -n "$candidate" ] && [ -x "$candidate/bin/python" ]; then
        VENV_PATH="$candidate"
        break
    fi
done

if [ -z "$VENV_PATH" ]; then
    {
        echo "No virtual environment found."
        echo "Create one next to this script:"
        echo "  cd \"$SCRIPT_DIR\" && uv venv && uv pip install fastmcp httpx"
        echo "or point LIBREOFFICE_MCP_VENV at an existing one."
    } >&2
    exit 1
fi

exec "$VENV_PATH/bin/python" "$SCRIPT_DIR/libreoffice_mcp_server.py"
