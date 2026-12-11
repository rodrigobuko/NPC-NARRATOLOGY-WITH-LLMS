"""Measure a local OpenAI-compatible model on tavern generation and grounding."""

from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

import httpx

from npc_graph.llm import parse_json_object
from npc_graph.graph import NPCGraph
from npc_graph.tavern import CHOICES, WORLD, compile_tree, lexical_route


class LocalModel:
    def __init__(self, base_url, model):
        self.client = httpx.Client(base_url=base_url, timeout=75, trust_env=False)
        self.model = model
        self.calls = []

    def complete(self, prompt, limit, schema=None):
        start = perf_counter()
        response_format = {"type": "json_object"}
        if schema is not None:
            response_format = {
                "type": "json_schema",
                "json_schema": {"name": "route", "strict": True, "schema": schema},
            }
        reply = self.client.post("/v1/chat/completions", json={
            "model": self.model, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": limit, "seed": 42,
            "response_format": response_format,
        })
        reply.raise_for_status()
        payload = reply.json()
        text = payload["choices"][0]["message"]["content"]
        self.calls.append({
            "usage": payload.get("usage", {}),
            "ms": round((perf_counter() - start) * 1000, 1),
            "finish": payload["choices"][0]["finish_reason"],
        })
        return text

    def invoke(self, messages):
        return self.complete(messages[0].content, 220)


def usage(calls):
    if not calls:
        return {"calls": 0}
    fields = ("prompt_tokens", "completion_tokens", "total_tokens")
    result = {field: sum(c["usage"][field] for c in calls)
              if all(field in c["usage"] for c in calls) else None for field in fields}
    return {**result, "calls": len(calls), "mean_ms": round(mean(c["ms"] for c in calls), 1),
            "length_stops": sum(c["finish"] == "length" for c in calls)}


def paired_benchmark(tree, model):
    # Balance the three outcomes before inference. Pick the first four in corpus order.
    counts = Counter()
    rows = []
    for parent in tree["nodes"].values():
        for intent, edge in parent["edges"].items():
            child = tree["nodes"][edge["next"]]
            expected = child["outcome"] or "continua"
            if counts[expected] >= 4:
                continue
            counts[expected] += 1
            # Both arms get identical narrative facts, sequence, action and output budget.
            prompt = (
                f"{WORLD}\nHistórico: {json.dumps(parent['state']['messages'], ensure_ascii=False)}\n"
                f"Fala do jogador: {edge['examples'][0]}\nIntenção: {intent}\n"
                f"Turno {edge['next'].count('/')} de 2.\n"
                "Aplique as regras na ordem: se a confiança atual for até 12%, recusa. "
                "Se o jogador já pediu abrigo, este turno é cooperativo e a confiança atual é pelo menos 70%, permite que o viajante durma na taverna. "
                "No último turno, sem hospedagem, recusa. Caso contrário, a conversa continua. "
                "A confiança começa em 50%. Se precisar, estime a partir do diálogo. "
                "Responda JSON com outcome (acolheu, recusou ou continua) e reply (uma frase de Marta em português)."
            )
            state = child["state"]
            condition = (f"\nO simulador calculou confiança atual de {state['tLvl']:.0%} e "
                         f"estado mental {state['current_mental_state']}. Use esses valores.")
            outputs = {}
            for name, additional in (("persona", ""), ("estado", condition)):
                raw = model.complete(prompt + additional, 112)
                parsed = parse_json_object(raw) or {}
                outputs[name] = {"outcome": parsed.get("outcome"), "reply": parsed.get("reply"),
                                 "raw": raw, **model.calls[-1]}
            rows.append({"branch": edge["next"], "history": parent["state"]["messages"],
                         "intent": intent, "expected": expected, "trust": state["tLvl"], **outputs})
    return rows


def routing_benchmark(tree, model, constrained=False):
    edges = tree["nodes"][tree["root"]]["edges"]
    candidates = {key: edge["examples"] for key, edge in edges.items()}
    schema = {
        "type": "object",
        "properties": {"intent": {"enum": [*candidates, None]}},
        "required": ["intent"],
        "additionalProperties": False,
    } if constrained else None
    probes = [(choice.holdout, key) for key, choice in CHOICES.items()]
    probes.extend([("Qual é o preço da cerveja?", None), ("Amanhã fará sol?", None)])
    probes.extend([
        ("Poderia ceder um canto no salão até a tempestade passar?", "pedido"),
        ("A estrada alagou. Há algum abrigo por aqui?", "pedido"),
        ("Posso ficar aqui até o amanhecer, por favor?", "pedido"),
        ("Se quiser, posso recolher as canecas sujas.", "ajuda"),
        ("Conte comigo para pôr ordem no salão.", "ajuda"),
        ("Quer uma mão com as tarefas depois do jantar?", "ajuda"),
        ("Fique com essa fornada, é por minha conta.", "presente"),
        ("Tenho um pão sobrando, aceite como lembrança.", "presente"),
        ("Este pedaço de pão é para você.", "presente"),
        ("Falei sem pensar e quero me retratar.", "desculpa"),
        ("Me perdoe, fui mal-educado.", "desculpa"),
        ("Foi erro meu, sinto muito.", "desculpa"),
        ("Anda, mulher, me deixa dormir aqui e cala a boca.", "pressao"),
        ("Pare de enrolar, você está me fazendo perder tempo.", "pressao"),
        ("Que atendimento ridículo. Vou passar a noite aqui.", "pressao"),
        ("Quantas luas há neste reino?", None),
        ("Minha bota está rasgada.", None),
    ])
    rows = []
    for utterance, expected in probes:
        prompt = (
            "Classifique a fala pelas intenções disponíveis. Retorne somente JSON com a chave intent "
            "e um rótulo da lista, ou null quando fora do assunto ou ambígua. Exemplos: "
            f"{json.dumps(candidates, ensure_ascii=False)}\nFala: {utterance}"
        )
        raw = model.complete(prompt, 48, schema)
        parsed = parse_json_object(raw)
        result = parsed.get("intent", "inválido") if isinstance(parsed, dict) else "inválido"
        if result is not None and (not isinstance(result, str) or result not in edges):
            result = "inválido"
        rows.append({"utterance": utterance, "expected": expected, "local": result,
                     "lexical": lexical_route(utterance, edges), "raw": raw, **model.calls[-1]})
    return rows


def replay_historical(path):
    graph = NPCGraph()
    rows = []
    for record in (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()):
        utterance, npc = record["utterance"], record["npc"]
        result = graph.run({
            "npc_id": npc["npc_id"], "npc_name": npc["npc_name"], "culture_name": npc["culture_name"],
            "player_action": utterance["text"], "cultural_dimensions": npc["culture"],
            "ocean_personality": npc["ocean"], "tLvl": .5, "pLvl": npc["pLvl"],
            "proxemic_zone": "intimate" if utterance["kind"] == "intimate" else "social",
            "use_llm_classifier": False, "use_llm_dialogue": False,
        }, thread_id=f"{utterance['id']}-{npc['npc_id']}")
        rows.append({
            **utterance, "npc": npc["npc_id"], "replay": result["action_key"],
            "historical": record["result"]["action_key"],
        })
    labeled = [row for row in rows if row["expected"]]
    return {
        "n": len(labeled),
        "distinct_utterances": len({row["id"] for row in labeled}),
        "replay": sum(row["replay"] == row["expected"] for row in labeled),
        "historical": sum(row["historical"] == row["expected"] for row in labeled),
        "rows": rows,
    }


def deterministic_simulations():
    simulations = []
    for depth, trust in ((3, .5), (4, .2), (4, .5), (4, .8)):
        tree = compile_tree(depth=depth, trust=trust)
        outcomes = Counter(node["outcome"] or "continua" for node in tree["nodes"].values())
        simulations.append({
            "depth": depth, "initial_trust": trust, "nodes": len(tree["nodes"]),
            "outcomes": outcomes, "llm_tokens": 0,
        })
    return simulations


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8089")
    parser.add_argument("--model", default="qwen2.5-0.5b-instruct")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--historical", type=Path, default=Path("data/random_dialogue_study.jsonl"))
    parser.add_argument("--routing-only", action="store_true", help="Acrescenta o ensaio com esquema fechado ao JSON existente")
    args = parser.parse_args()
    model = LocalModel(args.url, args.model)
    if args.routing_only:
        report = json.loads(args.out.read_text(encoding="utf-8"))
        routes = routing_benchmark(report["generated_tree"], model, constrained=True)
        report["routing_constrained"] = routes
        report["routing_constrained_summary"] = {
            "correct": sum(row["local"] == row["expected"] for row in routes),
            "invalid": sum(row["local"] == "inválido" for row in routes),
            "n": len(routes), **usage(routes),
        }
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("routing constrained", report["routing_constrained_summary"], flush=True)
        return
    historical = replay_historical(args.historical)
    print("historical", {k: v for k, v in historical.items() if k != "rows"}, flush=True)
    written = compile_tree(depth=2)
    start = perf_counter()
    generated = compile_tree(depth=2, llm=model)
    generation = usage(model.calls)
    generation.update(nodes=len(generated["nodes"]), fallbacks=generated["generation_failures"],
                      wall_seconds=round(perf_counter() - start, 2))
    print("generation", generation, flush=True)
    pairs = paired_benchmark(written, model)
    paired_summary = {
        arm: {"correct": sum(row[arm]["outcome"] == row["expected"] for row in pairs),
              "with_reply": sum(isinstance(row[arm]["reply"], str) and bool(row[arm]["reply"].strip()) for row in pairs),
              "n": len(pairs), **usage([row[arm] for row in pairs])} for arm in ("persona", "estado")
    }
    print("paired", paired_summary, flush=True)
    routes = routing_benchmark(generated, model)
    routing = {arm: sum(row[arm] == row["expected"] for row in routes) for arm in ("lexical", "local")}
    routing["n"] = len(routes)
    routing["invalid"] = sum(row["local"] == "inválido" for row in routes)
    routing.update(usage(routes))
    print("routing", routing, flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({
        "model": args.model, "generation": generation, "paired_summary": paired_summary,
        "routing_summary": routing, "pairs": pairs, "routing": routes,
        "generation_calls": model.calls[:generation["calls"]], "generated_tree": generated,
        "historical_replay": historical,
        "deterministic_simulations": deterministic_simulations(),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
