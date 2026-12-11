"""Batch exchange with the Codex session. No API calls or fabricated usage."""

import argparse
from collections import Counter
import json
from pathlib import Path
import unicodedata

from npc_graph.graph import NPCGraph
from npc_graph.tavern import CHOICES, WORLD, compile_tree, lexical_route, snapshot
from tavern_tree_study import validate, validate_reply

ROOT = Path("entregaveis/experimento-codex-offline")
PROFILES = {
    "pareado-50": (2, .5, {}, {}, ("pedido", "ajuda", "ameaca")),
    "pareado-80": (2, .8, {}, {}, ("pedido", "ajuda", "ameaca")),
    "expansao": (3, .5, {}, {}, tuple(CHOICES)),
    "controle": (1, .5, {}, {}, ("pedido", "presente")),
    "cultura": (1, .5, {"politeness": .05}, {}, ("pedido", "presente")),
    "ocean": (1, .5, {}, {"N": .95}, ("pedido", "presente")),
}


def read(name):
    return json.loads((ROOT / name).read_text())


def write(name, value):
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def key(text):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                            if not unicodedata.combining(c) and (c.isalnum() or c.isspace())).split())


def select(profile, parent, intent):
    if profile != "expansao" or parent == "inicio":
        return True
    return f"{parent}/{intent}" in {
        "inicio/pedido/presente", "inicio/pedido/ajuda", "inicio/pedido/pressao",
        "inicio/ajuda/pedido", "inicio/presente/pedido", "inicio/desculpa/pedido",
        "inicio/pressao/desculpa", "inicio/ameaca/desculpa", "inicio/ameaca/ameaca",
        "inicio/pressao/desculpa/pedido", "inicio/ameaca/desculpa/pedido",
        "inicio/pedido/pressao/desculpa", "inicio/pedido/pressao/ameaca",
    }


def state_plan():
    trees = {}
    for name, (depth, trust, culture, ocean, intents) in PROFILES.items():
        tree = compile_tree(depth=depth, trust=trust, culture=culture, ocean=ocean, intents=intents)
        nodes = tree["nodes"]
        keep = {"inicio"}
        for parent, node in nodes.items():
            if parent not in keep:
                continue
            node["edges"] = {k: v for k, v in node["edges"].items() if select(name, parent, k)}
            keep.update(edge["next"] for edge in node["edges"].values())
        tree["nodes"] = {k: v for k, v in nodes.items() if k in keep}
        tree["experiment"] = {"profile": name, "generator": "Codex (sessão)", "initial_trust": trust}
        trees[name] = tree
    return trees


def prepare(depth):
    trees = read(f"estado-{depth-1}.json") if depth > 1 else state_plan()
    players = read("falas-jogador-brutas.json")
    proposals = players["propostas"]
    graph = NPCGraph()
    batch = {}
    for profile, tree in trees.items():
        for parent, node in tree["nodes"].items():
            if parent.count("/") != depth - 1:
                continue
            before = node["state"]
            for intent, edge in node["edges"].items():
                child = edge["next"]
                path = f"{profile}:{child}"
                authored = proposals.get(path, []) + players["variantes"][intent]
                anchors = {key(x) for x in CHOICES[intent].examples}
                variants = list(dict.fromkeys(x for x in authored if key(x) not in anchors))
                allowed = {k: {"examples": c.examples} for k, c in CHOICES.items() if k in node["edges"]}
                # The historical lexical gate requires at least one passing paraphrase.
                passing = [x for x in variants if lexical_route(x, allowed) == intent]
                if not passing:
                    raise ValueError(f"Paráfrase lexical mínima ausente: {path}: {variants}")
                text = passing[0]
                research = graph.run({**before, "player_action": text, "action_key": edge["action"],
                                      "use_llm_classifier": False, "use_llm_dialogue": False},
                                     thread_id=path)
                after = snapshot(research)
                target = tree["nodes"][child]
                expected = target["state"]
                assert all(after[k] == expected[k] for k in ("tLvl", "emotion_vector", "current_mental_state"))
                target["state"] = after
                edge.update(utterance=text, examples=[text, *[x for x in variants if x != text]], trace=research["trace"])
                batch[path] = {"profile": profile, "parent": parent, "child": child, "intent": intent,
                               "action": edge["action"], "variants": variants, "lexical_passing": passing,
                               "utterance": text, "before": before, "after": after,
                               "outcome": target["outcome"], "narrative": edge["narrative"]}
    write(f"lote-npc-{depth}.json", batch)
    write(f"pendente-{depth}.json", trees)
    for k, r in batch.items():
        print(k, r["utterance"], r["before"]["tLvl"], "→", r["after"]["tLvl"],
              r["after"]["current_mental_state"], r["outcome"])


def accept(depth):
    trees = read(f"pendente-{depth}.json")
    batch = read(f"lote-npc-{depth}.json")
    raw = read(f"falas-npc-brutas-{depth}.json")
    if set(batch) != set(raw):
        raise ValueError(f"Chaves diferentes: {set(batch)^set(raw)}")
    records = []
    for path, row in batch.items():
        tree = trees[row["profile"]]
        edge = tree["nodes"][row["parent"]]["edges"][row["intent"]]
        reply = raw[path]
        validation = {"structural": "passed", "semantic": "Codex auto-revisão", "automatic_proxy": "passed",
                      "reason": None, "attempts": 1}
        try:
            validate_reply(row["intent"], reply, row["outcome"], row["before"])
            if row["profile"].startswith("pareado"):
                validate(row["intent"], CHOICES[row["intent"]].examples, row["variants"],
                         reply, row["outcome"], row["before"])
            if key(reply) in {key(m["content"]) for m in row["before"]["messages"]} or key(reply) == key(row["utterance"]):
                raise ValueError("repetição normalizada")
        except ValueError as error:
            validation.update(automatic_proxy="rejected", reason=str(error), semantic="não aprovado")
        accepted = validation["reason"] is None
        if accepted:
            edge.update(reply=reply, source="codex_offline", player_source="codex_offline")
        else:
            edge.update(source="escrito", player_source="codex_offline")
        edge["validation"] = validation
        after = tree["nodes"][row["child"]]["state"]
        after["messages"] = [*row["before"]["messages"], {"role": "user", "content": edge["utterance"]},
                             {"role": "assistant", "content": edge["reply"]}]
        records.append({**row, "tree_id": row["profile"], "after": after, "reply_raw": reply,
                        "reply_served": edge["reply"], "origin": edge["source"], "model": "Codex (sessão)",
                        "validation": validation})
    write(f"estado-{depth}.json", trees)
    write(f"validacao-{depth}.json", records)
    print(dict(Counter(r["origin"] for r in records)))


def export():
    trees = read("estado-3.json")
    records = [r for depth in range(1, 4) for r in read(f"validacao-{depth}.json")]
    graph = NPCGraph()
    for row in records:
        before, after = row["before"], row["after"]
        for field in ("cultural_dimensions", "ocean_personality", "npc_id"):
            assert before[field] == after[field]
        assert after["messages"][:-2] == before["messages"]
        assert after["messages"][-2]["content"] == row["utterance"]
        assert after["messages"][-1]["content"] == row["reply_served"]
        replay = graph.run({**before, "player_action": row["utterance"], "action_key": row["action"],
                            "use_llm_classifier": False, "use_llm_dialogue": False},
                           thread_id=f"{row['tree_id']}:{row['child']}")
        for field in ("tLvl", "emotion_vector", "current_emotion", "current_mental_state"):
            assert replay[field] == after[field]
        assert 0 <= after["tLvl"] <= 1 and all(-1 <= v <= 1 for v in after["emotion_vector"])
        row["validation"]["deterministic_replay"] = True
    reference = ROOT.parent / "experimento-arvore-llm"
    for new, old in (("pareado-50", "incerta"), ("pareado-80", "confiante")):
        historic = json.loads((reference / f"arvore-{old}.json").read_text())
        nodes = trees[new]["nodes"]
        assert nodes.keys() == historic["nodes"].keys()
        for k, node in nodes.items():
            old_node = historic["nodes"][k]
            assert node["outcome"] == old_node["outcome"] and node["edges"].keys() == old_node["edges"].keys()
            assert all(node["state"][field] == old_node["state"][field] for field in
                       ("tLvl", "emotion_vector", "current_mental_state", "cultural_dimensions", "ocean_personality"))
    for profile, tree in trees.items():
        write(f"arvore-{profile}.json", tree)
    with (ROOT / "corpus.jsonl").open("w") as out:
        for row in records:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    write("geracao.json", {"origin": "Codex na sessão", "api_calls": None, "tokens": None, "monetary_cost": None,
                          "nodes": {k: len(v["nodes"]) for k, v in trees.items()},
                          "counts": dict(Counter(f"{r['tree_id']}:{r['origin']}" for r in records))})
    print(len(records), "transições auditadas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("prepare", "accept", "export"))
    parser.add_argument("depth", type=int, nargs="?", default=1)
    args = parser.parse_args()
    if args.operation == "export":
        export()
    else:
        {"prepare": prepare, "accept": accept}[args.operation](args.depth)
