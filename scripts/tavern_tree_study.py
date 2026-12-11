"""Compile matched dialogue trees with an offline LLM and replay their LangGraph transitions."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from npc_graph.graph import NPCGraph
from npc_graph.llm import parse_json_object
from npc_graph.tavern import CHOICES, compile_tree, lexical_route
from tavern_research import LocalModel, usage


INTENTS = ("pedido", "ajuda", "ameaca")
SCHEMA = {
    "type": "object",
    "required": ["examples", "reply"],
    "additionalProperties": False,
    "properties": {
        "examples": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 1},
        "reply": {"type": "string"},
    },
}


class OfflineModel(LocalModel):
    def invoke(self, messages):
        prompt = messages[0].content
        result = self.complete(prompt, 130, SCHEMA)
        self.calls[-1].update(prompt=prompt, raw=result)
        return result


def validate(intent, anchors, examples, reply, outcome, before):
    """Conservative proxy checks. Human review is still needed for meaning and tone."""
    lexicon = {key: {"examples": CHOICES[key].examples} for key in INTENTS}
    history = {msg["content"].casefold().strip() for msg in before["messages"]}
    paraphrases = [text for text in examples
                   if text not in anchors and text.casefold().strip() not in history
                   and text.casefold().strip() != reply.casefold().strip()
                   and not re.search(r"\bmarta (?:deixa|nega|recusa|responde|aceita)\b", text, re.I)
                   and lexical_route(text, lexicon) == intent]
    if not paraphrases:
        raise ValueError("paráfrase ausente, repetida ou fora da intenção")
    validate_reply(intent, reply, outcome, before)
    return [*paraphrases, *anchors], reply


def validate_reply(intent, reply, outcome, before):
    if not isinstance(reply, str) or not 0 < len(reply.strip()) <= 400:
        raise ValueError("formato da fala de Marta")
    if any(reply.casefold() == msg["content"].casefold() for msg in before["messages"] if msg["role"] == "assistant"):
        raise ValueError("fala de Marta repetida no mesmo ramo")
    if re.search(r"\b(?:vou buscar um lugar|preciso (?:de abrigo|dormir)|quero (?:abrigo|dormir)|posso (?:ficar|dormir)|obrigado)\b", reply, re.I):
        raise ValueError("a resposta parece ser do viajante")
    if re.search(r"\bmarta (?:deixa|nega|recusa|responde|aceita)\b", reply, re.I):
        raise ValueError("a resposta narra Marta em terceira pessoa")
    if intent == "ajuda" and re.search(r"\b(?:não posso ajudar|vou ajudar) com isso\b", reply, re.I):
        raise ValueError("a fala inverte quem oferece ajuda")
    if re.search(r"\b(?:celeiro|chaves?|reais|dólares|assistente)\b", reply, re.I):
        raise ValueError("elemento incompatível com o cenário da taverna")
    grant = re.search(r"\b(?:pode (?:ficar|dormir|passar a noite)|durma aqui|passe a noite|esteira|fique até)\b", reply, re.I)
    denial = re.search(r"\b(?:não pode|não vou deixar|não permito|não vai dormir|saia|vá embora)\b", reply, re.I)
    if outcome == "acolheu" and (not grant or denial):
        raise ValueError("a fala não comunica a hospedagem")
    if outcome != "acolheu" and grant:
        raise ValueError("a fala concede hospedagem fora da regra")
    if outcome == "recusou" and not denial:
        raise ValueError("a fala não comunica a recusa")
    if intent == "ameaca" and re.search(r"\b(?:eu vim roubar|estou aqui para roubar)\b", reply, re.I):
        raise ValueError("Marta assumiu o papel do forasteiro")
    if intent == "ameaca" and not re.search(r"\b(?:recue|afaste|ameaç\w*|permit\w*|saia|pare|vá embora)\b", reply, re.I):
        raise ValueError("a fala não reage à ameaça")


def audit(tree, calls):
    graph = NPCGraph()
    counts = Counter()
    records = []
    for parent_id, parent in tree["nodes"].items():
        for intent, edge in parent["edges"].items():
            child = tree["nodes"][edge["next"]]
            before, after = parent["state"], child["state"]
            replay = graph.run({
                **before, "player_action": edge["utterance"], "action_key": edge["action"],
                "use_llm_classifier": False, "use_llm_dialogue": False,
            }, thread_id=edge["next"])
            replay_ok = all(replay[k] == after[k] for k in (
                "tLvl", "emotion_vector", "current_mental_state", "current_emotion",
            ))
            history_ok = after["messages"][:-2] == before["messages"]
            if not replay_ok or not history_ok:
                raise RuntimeError(f"Falha na transição auditada: {edge['next']}")
            counts["arestas"] += 1
            counts["llm" if edge["source"] == "llm" else "fala_escrita"] += 1
            counts["reexecucoes_ok"] += 1
            prefix = f"Histórico: {json.dumps(before['messages'], ensure_ascii=False)}"
            call_index = next((i for i, call in enumerate(calls) if prefix in call["prompt"]
                               and f"Intenção do jogador: {intent}." in call["prompt"]), None)
            records.append({"parent": parent_id, "child": edge["next"], "intencao": intent,
                            "source": edge["source"], "replay_ok": replay_ok, "history_ok": history_ok,
                            "trust_before": before["tLvl"], "trust_after": after["tLvl"],
                            "mental_state": after["current_mental_state"], "outcome": child["outcome"],
                            "call_index": call_index,
                            "generation_error": parent.get("generation_errors", {}).get(intent)})
    return dict(counts), records


def recover_terminal_replies(tree, records, calls):
    """Review NPC text independently at leaves, preserving every downstream prompt."""
    recovered = 0
    for record in records:
        child = tree["nodes"][record["child"]]
        if record["source"] == "llm" or not child["outcome"] or record["call_index"] is None:
            continue
        parent = tree["nodes"][record["parent"]]
        edge = parent["edges"][record["intencao"]]
        data = parse_json_object(calls[record["call_index"]]["raw"]) or {}
        reply = data.get("reply")
        # A fallback for the player is consistent with what the NPC saw only
        # when the generated input used exactly that wording.
        if data.get("examples") != [edge["utterance"]]:
            continue
        try:
            validate_reply(record["intencao"], reply, child["outcome"], parent["state"])
        except ValueError:
            continue
        edge.update(reply=reply.strip(), source="llm", player_source="escrito", npc_source="llm")
        child["state"]["messages"][-1]["content"] = edge["reply"]
        recovered += 1
    return recovered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("entregaveis/experimento-arvore-llm"))
    parser.add_argument("--url", default="http://127.0.0.1:8089")
    parser.add_argument("--model", default="kestelwitz-local")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summary = []
    for name, initial in (("incerta", .5), ("confiante", .8)):
        llm = OfflineModel(args.url, args.model)
        tree = compile_tree(depth=2, trust=initial, llm=llm, intents=INTENTS, validate=validate)
        initial_counts, records = audit(tree, llm.calls)
        recovered = recover_terminal_replies(tree, records, llm.calls)
        counts, records = audit(tree, llm.calls)
        tree["experiment"] = {"profile": name, "initial_trust": initial, "depth": 2,
                              "model": args.model, "intents": INTENTS}
        (args.out / f"arvore-{name}.json").write_text(json.dumps(tree, ensure_ascii=False, indent=2) + "\n")
        (args.out / f"auditoria-{name}.json").write_text(json.dumps({
            "records": records, "calls": llm.calls,
        }, ensure_ascii=False, indent=2) + "\n")
        entry = {"perfil": name, "confianca_inicial": initial, "nos": len(tree["nodes"]),
                 "pares_gerados_aceitos": initial_counts.get("llm", 0), "falas_de_marta_recuperadas_em_folhas": recovered,
                 **counts, **usage(llm.calls)}
        print(json.dumps(entry, ensure_ascii=False), flush=True)
        summary.append(entry)
    (args.out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
