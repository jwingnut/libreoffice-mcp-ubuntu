# LibreOffice MCP Server (Ubuntu)

FastMCP server that provides Claude Code with tools to control LibreOffice Writer through an HTTP API bridge.

## Architecture

```
Claude Code (Ubuntu VM)
    │
    └── LibreOffice MCP Server (this)
            │
            │ HTTP requests (localhost:8765)
            ▼
        LibreOffice Writer
            │
            └── MCP Extension (HTTP API)
```

## Components

### 1. MCP Server (`libreoffice_mcp_server.py`)

FastMCP server providing 9 consolidated tools for document manipulation:

| Tool | Actions | Description |
|------|---------|-------------|
| `document` | create, info, list, content, status | Document management |
| `structure` | outline, paragraph, range, count | Navigate document structure |
| `cursor` | goto_paragraph, goto_position, position, context | Cursor navigation |
| `selection` | paragraph, range, delete, replace | Text selection and manipulation |
| `search` | find, replace, replace_all | Find and replace (Track Changes aware) |
| `track_changes` | status, enable, disable, list, accept, reject, accept_all, reject_all | Revision tracking |
| `comments` | list, add | Comment management |
| `save` | save, export | Save and export documents |
| `text` | insert, format | Insert and format text |

### 2. LibreOffice Extension (`libreoffice-mcp-extension.oxt`)

LibreOffice extension that provides an HTTP API on `localhost:8765` for the MCP server to connect to.
Its source lives in `extension/`; rebuild the `.oxt` with `./build_extension.sh`.

Integration tests for all HTTP endpoints are in `tests/` (`make_test_doc.py`, `test_live_endpoints.py`); they need a running `soffice` with the extension installed.

## Requirements

- LibreOffice **from the Ubuntu/Debian packages** (`apt`), plus Python scripting support:
  ```bash
  sudo apt install libreoffice-writer libreoffice-script-provider-python
  ```
  > ⚠️ The **Snap** and **Flatpak** builds of LibreOffice are sandboxed and are known
  > not to work: the extension often can't be installed via `unopkg` and its Python
  > code/HTTP server may not run.
- [uv](https://docs.astral.sh/uv/) and Python 3.10+

## Setup

### 1. Install the LibreOffice Extension

Close LibreOffice first, then:

```bash
unopkg add --force libreoffice-mcp-extension.oxt
```

Or: Tools → Extension Manager → Add → Select the .oxt file

### 2. Create Virtual Environment

In the folder that contains `libreoffice_mcp_server.py`:

```bash
uv venv
uv pip install fastmcp httpx
```

`run_libreoffice_mcp.sh` looks for `.venv` or `venv` next to itself, or for the path
in `$LIBREOFFICE_MCP_VENV`.

### 3. Configure your MCP client

Use absolute paths (no `~`). Replace `/path/to/libreoffice-mcp-ubuntu` with where you cloned this repo.

**Claude Code** – add to `.mcp.json`, or run
`claude mcp add libreoffice -- /path/to/libreoffice-mcp-ubuntu/run_libreoffice_mcp.sh`:

```json
{
  "mcpServers": {
    "libreoffice": {
      "command": "/path/to/libreoffice-mcp-ubuntu/run_libreoffice_mcp.sh",
      "args": []
    }
  }
}
```

**Claude Desktop** – add the same `libreoffice` entry under `"mcpServers"` in
`~/.config/Claude/claude_desktop_config.json` (keep the existing keys in that file and
mind the commas), then fully quit and restart the app.

## Usage

1. **Start LibreOffice Writer.** The MCP server starts automatically.
   - To start it manually instead, set `LIBREOFFICE_MCP_NO_AUTOSTART=1` and use
     **MCP Server → Start MCP Server**.
   - **MCP Server → Show Server Status** shows whether it is running.
2. **Use Claude** with the LibreOffice tools.

## Troubleshooting

| Symptom | Check |
|---|---|
| Server doesn't start / no status | Run `libreoffice --writer` from a terminal and watch the log output. Make sure `libreoffice-script-provider-python` is installed and you are not using Snap/Flatpak. |
| Is the server running? | `ss -ltnp \| grep 8765` or `curl http://localhost:8765/health` |
| Claude says the command was not found | The path in your MCP config is wrong or the script is not executable (`chmod +x run_libreoffice_mcp.sh`). |
| MCP server exits immediately | Run `./run_libreoffice_mcp.sh` in a terminal to see the error (usually a missing venv). |
| Claude Desktop ignores the config | Validate the JSON: `python3 -m json.tool ~/.config/Claude/claude_desktop_config.json` |

## Security

The HTTP API listens on `localhost` only and has no authentication: any program running
under your user account can read and edit open documents and save files while the server
is running. Stop it (or set `LIBREOFFICE_MCP_NO_AUTOSTART=1`) if you don't need it.

### Example Commands

```python
# Check connection
document(action="status")

# Create new document
document(action="create", doc_type="writer")

# Get document content
document(action="content")

# Insert text at cursor
text(action="insert", content="Hello, World!")

# Find and replace
search(action="replace_all", old="foo", new="bar")

# Enable track changes
track_changes(action="enable")

# Save document
save(action="save", file_path="/path/to/document.odt")
```

## Integration with Zotero

This MCP server works alongside the [Zotero MCP server](https://github.com/jwingnut/zotero-mcp-ubuntu) for a complete academic writing workflow:

1. **LibreOffice MCP** - Document editing and formatting
2. **Zotero MCP** - Citation management with scannable cite markers
3. **Zotero ODF Plugin** - Converts markers to live citations

## Files

- `libreoffice_mcp_server.py` - MCP server (FastMCP)
- `libreoffice-mcp-extension.oxt` - LibreOffice extension (built from `extension/`)
- `extension/` - Source of the LibreOffice extension
- `build_extension.sh` - Builds the `.oxt` from `extension/`
- `run_libreoffice_mcp.sh` - Wrapper script for Claude Code / Claude Desktop
