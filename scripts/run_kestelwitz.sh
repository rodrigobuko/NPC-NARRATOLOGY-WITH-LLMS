#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export NPC_LLM_PROVIDER="${NPC_LLM_PROVIDER:-none}"

if [[ -x .venv/bin/python ]] && .venv/bin/python -c 'import fastapi, langgraph, uvicorn' 2>/dev/null; then
  python_cmd=(.venv/bin/python)
else
  uv sync --locked
  python_cmd=(uv run --no-sync python)
fi

port="${NPC_TAVERN_PORT:-8000}"
printf 'Taverna Kestelwitz em http://localhost:%s/taverna/\n' "$port"
exec "${python_cmd[@]}" -m uvicorn npc_graph.api:app --host 127.0.0.1 --port "$port"
