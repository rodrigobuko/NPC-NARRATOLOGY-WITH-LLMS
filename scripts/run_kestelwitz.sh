#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export NPC_LLM_PROVIDER="${NPC_LLM_PROVIDER:-none}"

if [[ $# -gt 1 || (${1:-} != "" && ${1:-} != "--live") ]]; then
  printf 'Uso: bash scripts/run_kestelwitz.sh [--live]\n' >&2
  exit 2
fi

if [[ -x .venv/bin/python ]] && .venv/bin/python -c 'import fastapi, langgraph, uvicorn' 2>/dev/null; then
  python_cmd=(.venv/bin/python)
else
  uv sync --locked
  python_cmd=(uv run --no-sync python)
fi

port="${NPC_TAVERN_PORT:-8000}"
if [[ ${1:-} == "--live" ]]; then
  runtime="${NPC_TAVERN_LLAMA_SERVER:-.kestelwitz/llama/llama-server}"
  model_file="${NPC_TAVERN_MODEL_FILE:-.kestelwitz/model.gguf}"
  model_port="${NPC_TAVERN_MODEL_PORT:-8089}"
  if [[ ! -x "$runtime" || ! -r "$model_file" ]]; then
    printf 'Informe o executável llama-server em NPC_TAVERN_LLAMA_SERVER e o modelo GGUF em NPC_TAVERN_MODEL_FILE.\n' >&2
    exit 1
  fi
  export NPC_TAVERN_LIVE_MODEL="${NPC_TAVERN_LIVE_MODEL:-kestelwitz-local}"
  export NPC_TAVERN_LIVE_URL="http://127.0.0.1:$model_port"
  model_log="${NPC_TAVERN_MODEL_LOG:-${TMPDIR:-/tmp}/kestelwitz-model-$model_port.log}"
  if curl --silent --fail --max-time 1 "$NPC_TAVERN_LIVE_URL/health" >/dev/null; then
    printf 'Já há um servidor de modelo na porta %s. Use NPC_TAVERN_MODEL_PORT para escolher outra porta.\n' "$model_port" >&2
    exit 1
  fi
  "$runtime" -m "$model_file" --alias "$NPC_TAVERN_LIVE_MODEL" --host 127.0.0.1 \
    --port "$model_port" -t 4 -ngl 0 -c 2048 >"$model_log" 2>&1 &
  model_pid=$!
  trap 'kill "$model_pid" 2>/dev/null || true' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  ready=false
  for ((attempt = 0; attempt < 60; attempt++)); do
    if ! kill -0 "$model_pid" 2>/dev/null; then break; fi
    if curl --silent --fail --max-time 1 "$NPC_TAVERN_LIVE_URL/health" >/dev/null; then
      ready=true
      break
    fi
    sleep 0.5
  done
  if [[ $ready != true ]]; then
    printf 'O modelo local não ficou pronto. Log: %s\n' "$model_log" >&2
    exit 1
  fi
  printf 'Modelo local pronto na porta %s.\n' "$model_port"
fi

printf 'Taverna Kestelwitz em http://localhost:%s/taverna/\n' "$port"
if [[ ${1:-} == "--live" ]]; then
  "${python_cmd[@]}" -m uvicorn npc_graph.api:app --host 127.0.0.1 --port "$port"
  exit
fi
exec "${python_cmd[@]}" -m uvicorn npc_graph.api:app --host 127.0.0.1 --port "$port"
