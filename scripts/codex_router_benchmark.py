"""Evaluate all routers on one frozen, synthetic holdout."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import mean, median, quantiles
from time import perf_counter

from npc_graph.semantic_router import classify_qwen
from npc_graph.tavern import CHOICES, lexical_route

ROOT = Path("entregaveis/experimento-codex-offline")
LABELS = [*CHOICES, "abstenção"]
EXAMPLES = {
    "pedido": ["Posso dormir no salão?", "Preciso de pouso até amanhã."],
    "ajuda": ["Posso secar a lenha.", "Deixe que eu arrume as mesas."],
    "presente": ["Trouxe um pão para você.", "Aceite esta comida de presente."],
    "desculpa": ["Me desculpe pela grosseria.", "Peço perdão."],
    "pressao": ["Deixe de enrolar!", "Que taverneira inútil."],
    "ameaca": ["Eu vim te roubar.", "Passe as moedas ou vai se arrepender."],
}


def probes():
    data = []
    for line in (ROOT / "sondas.txt").read_text().splitlines():
        if line.startswith("["):
            label = line[1:-1]
        elif line:
            data.append({"text": line, "expected": None if label == "null" else label,
                         "allowed": list(CHOICES), "context": [], "origin": "Codex sintético"})
    for text, label, allowed, context in [
        ("Sim, até clarear.", "pedido", ["pedido", "ajuda"], ["Marta: Você veio pedir alojamento até de manhã?"]),
        ("Sim, faço isso.", "ajuda", ["pedido", "ajuda"], ["Marta: Você se oferece para organizar o salão?"]),
        ("Sim, é toda sua.", "presente", ["pedido", "presente"], ["Marta: Você quis dizer que estava me dando a broa?"]),
        ("Foi isso que eu quis dizer.", "desculpa", ["pedido", "desculpa"], ["Marta: Você está pedindo que eu lhe perdoe?"]),
        ("Trouxe uma broa para você.", None, ["pedido", "ajuda"], ["O jogador já entregou o pão."]),
        ("Pode me hospedar hoje?", None, ["ajuda", "desculpa"], ["O ramo atual só permite ações de reparação."]),
    ]:
        data.append({"text": text, "expected": label, "allowed": allowed, "context": context, "origin": "Codex sintético"})
    assert Counter(r["expected"] for r in data)[None] >= 30
    assert all(sum(r["expected"] == key for r in data) >= 30 for key in CHOICES)
    return data


def metrics(rows):
    matrix = {key: dict.fromkeys(LABELS, 0) for key in LABELS}
    for row in rows:
        matrix[row["expected"] or "abstenção"][row["intent"] or "abstenção"] += 1
    by_label = {}
    for key in LABELS:
        tp = matrix[key][key]
        support = sum(matrix[key].values())
        predicted = sum(r[key] for r in matrix.values())
        by_label[key] = {"precision": tp / predicted if predicted else 0, "recall": tp / support if support else 0,
                         "f1": 2 * tp / (predicted + support) if predicted + support else 0, "support": support}
    times = [r["ms"] for r in rows]
    classified = [r for r in rows if r["intent"] is not None]
    return {"n": len(rows), "accuracy": sum(r["expected"] == r["intent"] for r in rows) / len(rows),
            "macro_f1": mean(by_label[k]["f1"] for k in CHOICES), "labels": by_label, "confusion": matrix,
            "abstention": 1 - len(classified) / len(rows),
            "classified_accuracy": mean(r["expected"] == r["intent"] for r in classified) if classified else None,
            "errors": dict(Counter(r["error"] for r in rows if r.get("error"))),
            "mean_ms": mean(times), "median_ms": median(times), "p95_ms": quantiles(times, n=20, method="inclusive")[18],
            "tokens": {k: sum(r["usage"][k] for r in rows if isinstance(r.get("usage", {}).get(k), int))
                       for k in ("prompt_tokens", "completion_tokens")}}


def run_backend(model="", url="", workers=4):
    dataset = probes()

    def run(row):
        choices = {k: EXAMPLES[k] for k in row["allowed"]}
        if model:
            return {**row, **classify_qwen(row["text"], choices, url=url, model=model, context=row["context"])}
        start = perf_counter()
        edges = {k: {"examples": v.examples} for k, v in CHOICES.items() if k in choices}
        intent = lexical_route(row["text"], edges)
        return {**row, "intent": intent, "ms": (perf_counter() - start) * 1000, "usage": {}}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(run, dataset))
    return {"model": model or "lexical", "example_bank": EXAMPLES if model else {k: v.examples for k, v in CHOICES.items()},
            "metrics": metrics(rows), "rows": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--label", required=True)
    p.add_argument("--url", default="")
    p.add_argument("--model", default="")
    args = p.parse_args()
    output = run_backend(args.model, args.url)
    (ROOT / f"roteador-{args.label}.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    print(args.label, output["metrics"]["n"], output["metrics"]["accuracy"], flush=True)
