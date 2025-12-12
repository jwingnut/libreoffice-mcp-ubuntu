#!/bin/bash
# Run the LibreOffice MCP server for Claude Code

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Use the existing venv or create one
if [ -d "$SCRIPT_DIR/.venv" ]; then
    VENV_PATH="$SCRIPT_DIR/.venv"
elif [ -d "/home/vboxuser/mcp-libre-venv" ]; then
    VENV_PATH="/home/vboxuser/mcp-libre-venv"
else
    echo "No virtual environment found" >&2
    exit 1
fi

exec "$VENV_PATH/bin/python" "$SCRIPT_DIR/libreoffice_mcp_server.py"
