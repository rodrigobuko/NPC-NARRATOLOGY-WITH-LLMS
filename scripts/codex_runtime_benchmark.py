"""Measure equivalent starting states and player inputs through the actual game API."""
import argparse
import csv
import json
from pathlib import Path
from time import perf_counter

import httpx

ROOT = Path("entregaveis/experimento-codex-offline")
SCENARIOS = {
    "cooperacao": ["Posso dormir no salão perto do fogo?", "Posso ajudar a secar a lenha."],
    "conflito": ["Eu vim roubar o dinheiro.", "Desculpe a ameaça.", "Posso dormir no salão perto do fogo?"],
    "presente": ["Trouxe um pão para você.", "Posso dormir no salão perto do fogo?"],
}


def run(url):
    results = []
    with httpx.Client(base_url=url, timeout=75, trust_env=False) as client:
        for scenario, texts in SCENARIOS.items():
            for mode in ("live", "tree", "qwen"):
                state = client.get("/api/taverna").raise_for_status().json()
                history = [state["reply"]]
                for index, text in enumerate(texts):
                    if state["outcome"] or not state["choices"]:
                        results.append({"scenario": scenario, "mode": mode, "turn": index + 1,
                                        "text": text, "skipped": "árvore encerrou"})
                        continue
                    before = state
                    request = {"mode": mode, "text": text, "node": state["node"], "history": history}
                    start = perf_counter()
                    state = client.post("/api/taverna", json=request).raise_for_status().json()
                    results.append({"scenario": scenario, "mode": mode, "turn": index + 1,
                                    "text": text, "before": before, "state": state,
                                    "http_ms": (perf_counter() - start) * 1000})
                    history = [*history, text, state["reply"]]
    return results


def write_turns(rows, output):
    fields = [
        "cenario", "modo", "turno", "fala", "intencao", "no_anterior", "no_resultante",
        "confianca_antes", "confianca_depois", "desfecho", "origem", "classificacao_ms",
        "geracao_ms", "total_api_ms", "http_ms", "classificacao_chamadas", "geracao_chamadas",
        "tokens_entrada", "tokens_saida", "erro_classificacao", "motivo_substituicao",
    ]
    with output.open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        for row in rows:
            state, before = row["state"], row["before"]
            telemetry = state["telemetry"]
            usage = (telemetry["classification_usage"], telemetry["generation_usage"])
            tokens = [sum(arm.get(key, 0) or 0 for arm in usage)
                      for key in ("prompt_tokens", "completion_tokens")]
            writer.writerow([
                row["scenario"], row["mode"], row["turn"], row["text"], state["intent"], before["node"],
                state["node"], before["trust"], state["trust"], state["outcome"], state["source"],
                telemetry["classification_ms"], telemetry["generation_ms"], telemetry["total_ms"],
                row["http_ms"], telemetry["classification_calls"], telemetry["generation_calls"],
                *tokens, (state.get("classification") or {}).get("error"), state.get("fallback_reason"),
            ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8120")
    args = parser.parse_args()
    results = run(args.url)
    (ROOT / "desempenho.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    executed = [r for r in results if not r.get("skipped")]
    assert all(r["state"]["telemetry"]["generation_calls"] == 0 for r in executed if r["mode"] != "live")
    write_turns(executed, ROOT / "turnos.csv")
    print(len(executed), "turnos medidos")
