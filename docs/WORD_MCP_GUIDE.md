# MS Word MCP Integration Guide (`llm_uum`)

`llm_uum` includes a standards-compliant **Model Context Protocol (MCP)** server (`uum-msword-mcp`, JSON-RPC 2.0 `2024-11-05` / `2025-03-26`) for inspecting and filling official Universiti Utara Malaysia (UUM) Microsoft Word (`.docx`) forms while preserving 100% of university logos, embedded fonts (`ArialNarrow`), headers, footers, styles, and OpenXML namespaces.

## Available MCP Tools

| Tool Name | Purpose |
| :--- | :--- |
| `word_list_fillable_forms` | Lists all `.docx` forms in UUM's catalog (curated deep-mapped & dynamically fillable). |
| `word_inspect_docx` | Inspects any `.docx` form's tables, nested tables, empty cells, and dotted/underscore blanks. |
| `word_get_form_schema` | Returns the full section/field schema and submission checklist for a form ID. |
| `word_fill_uum_form` | Fills an official UUM `.docx` form (auto-propagating shared fields across CV, Konflik Kepentingan, Bank Account, and safely auto-summing Grant Votes). |
| `word_edit_docx_elements` | Low-level Word editor for direct `(table_index, row_index, col_index)` cell writes and dotted-paragraph replacements. |

## Available MCP Resources
- `uum-word://forms/{doc_id}/schema` — JSON form schema & checklist.
- `uum-word://forms/{doc_id}/structure` — Live OpenXML structural anatomy of the `.docx`.

## 1. Local `stdio` Transport (Antigravity IDE, Claude Desktop, Cursor)

Add the following entry to your MCP host configuration (`mcp_config.json` / `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "uum-msword-mcp": {
      "command": "/home/abbas/llm_uum/venv/bin/python",
      "args": ["/home/abbas/llm_uum/scripts/word_mcp_server.py"],
      "cwd": "/home/abbas/llm_uum"
    }
  }
}
```

> **Security Safeguard (stdio)**: When saving to `output_path`, the server requires a `.docx` extension and blocks writing inside `circular_forms/` or overwriting any official source template. All logging and warnings are routed strictly to `stderr` so `stdout` carries only valid JSON-RPC 2.0 frames.

## 2. Streamable HTTP Transport (Web App, n8n, Remote MCP Clients)

The running Starlette web app exposes the same MCP server over HTTP:
- **JSON-RPC 2.0 Endpoint**: `POST http://127.0.0.1:8000/api/mcp/word` (or `http://llm-uum:8000/api/mcp/word` inside Docker)
- **Capabilities / Health**: `GET http://127.0.0.1:8000/api/mcp/word/info`

> **Security Safeguard (HTTP)**: `output_path` is strictly rejected (`-32602`) on HTTP transport. All HTTP MCP calls run purely in memory and return `docx_base64` and/or `sections_preview`.
