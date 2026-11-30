#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv sync --extra test
uv run uvicorn npc_graph.api:app --app-dir src --host 127.0.0.1 --port 8000
