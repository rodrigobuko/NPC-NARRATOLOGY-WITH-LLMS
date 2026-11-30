$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

# Remove any venv accidentally created by WSL/Linux on shared Windows Downloads.
Remove-Item -Recurse -Force .venv -ErrorAction SilentlyContinue

uv sync --extra test
uv run uvicorn npc_graph.api:app --app-dir src --host 127.0.0.1 --port 8000
