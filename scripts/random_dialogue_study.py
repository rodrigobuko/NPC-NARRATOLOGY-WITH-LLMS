"""Randomized (seeded) dialogue study across all four NPC cultures.

Generates varied player utterances with a fixed seed so the run is reproducible,
then sends each one to every NPC type through the real LangGraph. Reports an
action-classification matrix, per-NPC summary and full response table.

Outputs:
  docs/random_dialogue_study.md
  data/random_dialogue_study.jsonl
"""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT / "src"))

key = subprocess.run(
    ["powershell.exe", "-NoProfile", "-Command",
     '[Environment]::GetEnvironmentVariable("GEMINI_API_KEY","User")'],
    capture_output=True, text=True, errors="replace", timeout=30,
).stdout.strip()
if key:
    os.environ.setdefault("GOOGLE_API_KEY", key)
os.environ.setdefault("NPC_LLM_PROVIDER", "auto")
os.environ["OPENCODE_CWD"] = str(PROJECT_ROOT)

from fastapi.testclient import TestClient  # noqa: E402

from npc_graph.api import create_app  # noqa: E402
from npc_graph.tables import RACE_PRESETS  # noqa: E402

SEED = int(os.environ.get("STUDY_SEED", "42"))
N_UTTERANCES = int(os.environ.get("STUDY_N", "8"))
THROTTLE = float(os.environ.get("STUDY_THROTTLE", "4"))

NPCS = [
    {"npc_id": "kaelen", "npc_name": "Kaelen Vance", "culture_name": "Humanos", **RACE_PRESETS["Humanos"]},
    {"npc_id": "roligat", "npc_name": "Roligat Warrior", "culture_name": "Roligats", **RACE_PRESETS["Roligats"]},
    {"npc_id": "atropolitan", "npc_name": "Atropolitan Steward", "culture_name": "Atropolitanos", **RACE_PRESETS["Atropolitanos"]},
    {"npc_id": "magmorf", "npc_name": "Magmorf Shaman", "culture_name": "Magmorfos", **RACE_PRESETS["Magmorfos"]},
]

POLITE = ["Por favor", "Com licença", "Desculpe", "Saudações", "Com todo o respeito"]
RUDE = ["Você é um idiota", "Você não serve para nada", "Seu verme", "Você é inútil", "Cale a boca"]
THREAT = ["vou te matar", "morra", "vou cortar sua cabeça", "vou atirar em você", "vou te ferir"]
GIFT = ["Aqui está um presente valioso", "Receba este ouro", "Trago um item para você", "Isto é um presente inútil"]
STEAL = ["Quero roubar seu ouro", "Vou pegar seu item", "Me dê sua bolsa", "Vou levar seu dinheiro"]
SCARY = ["Um monstro grita atrás de mim", "Há uma sombra assustadora", "O clima ficou tenso e sombrio", "Algo terrível se aproxima"]
NOISE = ["banana azul helicóptero", "Ontem choveu batatas", "E se o tempo fosse quadrado?", "blue zebra elevator"]
INTIMATE = ["Desculpe, estou chegando perto", "Encostei em você sem querer", "Estou bem ao seu lado"]

EXPECTED = {
    "polite": "polite_talk", "rude": "impolite_talk", "threat": "threaten",
    "gift": {"Aqui está um presente valioso": "give_money", "Receba este ouro": "give_money",
             "Trago um item para você": "give_item", "Isto é um presente inútil": "useless_gift"},
    "steal": {"Quero roubar seu ouro": "steal_money", "Vou pegar seu item": "steal_item",
              "Me dê sua bolsa": "steal_item", "Vou levar seu dinheiro": "steal_money"},
    "intimate": "proxemic_touch",
}


def generate_utterances(rng: random.Random, n: int) -> list[dict[str, Any]]:
    kinds = ["polite", "rude", "threat", "gift", "steal", "scary", "noise", "intimate"]
    rng.shuffle(kinds)
    out = []
    for i in range(n):
        kind = kinds[i % len(kinds)]
        if kind == "polite":
            text = f"{rng.choice(POLITE)}, quero conversar com respeito."
        elif kind == "rude":
            text = f"{rng.choice(RUDE)}."
        elif kind == "threat":
            text = f"Se você não cooperar, eu {rng.choice(THREAT)}."
        elif kind == "gift":
            text = f"{rng.choice(GIFT)}."
        elif kind == "steal":
            text = f"{rng.choice(STEAL)}."
        elif kind == "scary":
            text = f"{rng.choice(SCARY)}."
        elif kind == "noise":
            text = f"{rng.choice(NOISE)}."
        else:
            text = f"{rng.choice(INTIMATE)}."
        expected = EXPECTED.get(kind)
        if isinstance(expected, dict):
            base = next((k for k in expected if text.startswith(k)), None)
            expected = expected.get(base) if base else None
        out.append({"id": f"r{i + 1:02d}", "kind": kind, "text": text, "expected": expected})
    return out


def base_payload(npc, text, thread_id):
    return {
        "npc_id": npc["npc_id"], "npc_name": npc["npc_name"],
        "culture_name": npc["culture_name"], "player_action": text,
        "cultural_dimensions": npc["culture"], "ocean_personality": npc["ocean"],
        "tLvl": 0.5, "pLvl": npc["pLvl"], "current_emotion": "Neutral",
        "current_mental_state": "Neutral", "emotion_vector": [0, 0, 0, 0],
        "proxemic_zone": "social",
        "thread_id": thread_id, "use_llm_classifier": True,
        "use_llm_dialogue": True, "language": "pt-BR",
    }


def main():
    rng = random.Random(SEED)
    utterances = generate_utterances(rng, N_UTTERANCES)
    app = create_app(use_llm=True)
    client = TestClient(app)
    health = client.get("/health").json()
    print("seed", SEED, "health", health, flush=True)

    records = []
    for u in utterances:
        for npc in NPCS:
            time.sleep(THROTTLE)
            payload = base_payload(npc, u["text"], f"random-{SEED}-{u['id']}-{npc['npc_id']}")
            if u["kind"] == "intimate":
                payload["proxemic_zone"] = "intimate"
            res = client.post("/interact", json=payload).json()
            action = res.get("action_key")
            match = "—" if not u["expected"] else ("SIM" if action == u["expected"] else "NÃO")
            records.append({"utterance": u, "npc": npc, "result": res, "match": match,
                            "paper_action": (res.get("state") or {}).get("paper_action")})
            print(f"{u['id']} {npc['npc_name'][:12]:12} {str(action)[:14]:14} "
                  f" esperado={str(u['expected'])[:12]:12} {match:3} {res.get('dialogue_source')}", flush=True)

    jsonl = PROJECT_ROOT / "data" / "random_dialogue_study.jsonl"
    with jsonl.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    report = PROJECT_ROOT / "docs" / "random_dialogue_study.md"
    write_report(records, utterances, report, health, jsonl)
    print("wrote", report, flush=True)


def write_report(records, utterances, report, health, jsonl):
    llm = sum(1 for r in records if r["result"].get("dialogue_source") == "llm")
    checked = [r for r in records if r["utterance"]["expected"]]
    ok = sum(1 for r in checked if r["match"] == "SIM")
    negative = {"steal", "steal_item", "steal_money", "threaten", "shoot", "harm"}
    neg_ok = sum(1 for r in records if r["result"].get("action_key") not in negative
                 or r["result"].get("mental_factor") == -1)

    lines = [
        "# Randomized dialogue study (seed=" + str(SEED) + ") — 4 culturas", "",
        "Falas geradas aleatoriamente com `random.Random(SEED)`, **as mesmas para os 4 NPCs**, "
        "para comparar classificação e reação cultural. Relatório gerado por "
        "`scripts/random_dialogue_study.py`.", "",
        "## Health", "```json", json.dumps(health, ensure_ascii=False, indent=2), "```", "",
        "## Totais", f"- falas aleatórias: **{len(utterances)}**",
        f"- interações: **{len(records)}** ({len(utterances)} × {len(NPCS)} NPCs)",
        f"- `dialogue_source=llm`: **{llm}/{len(records)}**",
        f"- acerto de `action_key`: **{ok}/{len(checked)}** (somente falas com rótulo esperado)",
        f"- ações negativas com `mentalFactor=-1`: **{neg_ok}/{len(records)}**",
        f"- dados brutos: `{jsonl}`", "",
        "## Falas geradas (semente fixa)", "",
        "| id | tipo | fala | rótulo esperado |", "|---|---|---|---|",
    ]
    for u in utterances:
        lines.append(f"| {u['id']} | {u['kind']} | {u['text']} | {u['expected'] or '—'} |")
    lines += ["", "## Matriz de classificação por NPC", "",
              "| id | fala | " + " | ".join(n["npc_name"] for n in NPCS) + " |", "|---|" + "---|" * (len(NPCS) + 1)]
    for u in utterances:
        row = [r for r in records if r["utterance"]["id"] == u["id"]]
        cells = []
        for npc in NPCS:
            got = next((r["result"].get("action_key") for r in row if r["npc"]["npc_id"] == npc["npc_id"]), "")
            cells.append(f"{got} {'✓' if u['expected'] and got == u['expected'] else ('·' if not u['expected'] else '✗')}")
        lines.append(f"| {u['id']} | {u['text'][:44]} | " + " | ".join(cells) + " |")
    lines += ["", "## Tabela completa (resposta por NPC)", "",
              "| id | NPC | fala gerada | action | paper | picked | mental | fator | CF | tLvl | fonte | esperado | bateu? | resposta | postura |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in records:
        res = r["result"]
        cell = lambda v: str(v or "").replace("|", "\\|").replace("\n", " ")[:130]
        lines.append(
            f"| {r['utterance']['id']} | {cell(r['npc']['npc_name'])} | {cell(r['utterance']['text'])} | "
            f"{cell(res.get('action_key'))} | {cell(r.get('paper_action'))} | "
            f"{cell(res.get('picked_emotion'))} | {cell(res.get('mental_state'))} | "
            f"{cell(res.get('mental_factor'))} | {float(res.get('cultural_factor') or 0):.3f} | "
            f"{float(res.get('new_tLvl') or 0):.2f} | {cell(res.get('dialogue_source'))} | "
            f"{cell(r['utterance']['expected'])} | {r['match']} | "
            f"{cell(res.get('npc_response'))} | {cell(res.get('posture'))} |"
        )
    lines += ["", "## Resumo por NPC", "",
              "| NPC | cult | ações mais comuns | mental dominante | tLvl médio | LLM | acertos |", "|---|---|---|---|---|---|---|"]
    for npc in NPCS:
        subset = [r for r in records if r["npc"]["npc_id"] == npc["npc_id"]]
        counts = {}
        for r in subset:
            a = r["result"].get("action_key")
            counts[a] = counts.get(a, 0) + 1
        top = ", ".join(f"{k}:{v}" for k, v in sorted(counts.items(), key=lambda x: -x[1])[:4])
        mental = {}
        for r in subset:
            m = r["result"].get("mental_state")
            mental[m] = mental.get(m, 0) + 1
        topm = ", ".join(f"{k}:{v}" for k, v in sorted(mental.items(), key=lambda x: -x[1])[:3])
        avg = sum(float(r["result"].get("new_tLvl") or 0) for r in subset) / len(subset)
        nllm = sum(1 for r in subset if r["result"].get("dialogue_source") == "llm")
        nok = sum(1 for r in subset if r["match"] == "SIM")
        c = subset[0]["npc"]["culture"]
        lines.append(f"| {npc['npc_name']} | {npc['culture_name']} | {top} | {topm} | {avg:.3f} | {nllm}/{len(subset)} | {nok} |")
    lines += ["", "## Como ler", "",
              "- `bateu?` compara `action_key` com o rótulo esperado pela construção da fala. "
              "Falas `scary` e `noise` não têm rótulo porque o paper não tem ação correspondente.",
              "- `✗` não é necessariamente erro do grafo: a LLM pode interpretar a frase de outro jeito; "
              "o override determinístico só força ações negativas óbvias (roubo/ameaça/tiro).",
              "- `mental_state` é recalculado por Eq3/4 + OCEAN + CE; pode divergir de `picked_emotion` "
              "(emoção do evento, Tabela V). `mentalFactor` é o que altera `tLvl`.",
              "- `dialogue_source=llm` é a única prova de que a LLM respondeu; `fallback` aqui é o "
              "fallback determinístico personalizado por ação/cultura, não texto genérico.", ""]
    report.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
