"""Curated LLM conversation study: real NPCs reacting to good/bad/scary input.

Uses Gemini -> OpenCode provider chain (no new key, no printed secrets), the
real LangGraph, and throttles calls to respect the free-tier rate limit.

Outputs:
  data/conversation_study.jsonl
  docs/conversation_study.md
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# Read the already-exported Windows user key without printing it.
key = subprocess.run(
    ["powershell.exe", "-NoProfile", "-Command",
     '[Environment]::GetEnvironmentVariable("GEMINI_API_KEY","User")'],
    capture_output=True, text=True, errors="replace", timeout=30,
).stdout.strip()
if key:
    os.environ.setdefault("GOOGLE_API_KEY", key)
os.environ.setdefault("NPC_LLM_PROVIDER", "auto")
# flash-lite has its own free-tier daily quota and is cheaper/faster for a study.
os.environ.setdefault("GEMINI_MODEL", "gemini-2.5-flash-lite")
os.environ.setdefault("OPENCODE_MODEL", "opencode/seaglass-alpha-free")
os.environ["OPENCODE_CWD"] = str(PROJECT_ROOT)

from fastapi.testclient import TestClient  # noqa: E402

from npc_graph.api import create_app  # noqa: E402
from npc_graph.tables import RACE_PRESETS  # noqa: E402

THROTTLE_SECONDS = float(os.environ.get("STUDY_THROTTLE", "7"))

NPCS = [
    {"npc_id": "kaelen", "npc_name": "Kaelen Vance", "culture_name": "Humanos", **RACE_PRESETS["Humanos"]},
    {"npc_id": "roligat", "npc_name": "Roligat Warrior", "culture_name": "Roligats", **RACE_PRESETS["Roligats"]},
    {"npc_id": "atropolitan", "npc_name": "Atropolitan Steward", "culture_name": "Atropolitanos", **RACE_PRESETS["Atropolitanos"]},
    {"npc_id": "magmorf", "npc_name": "Magmorf Shaman", "culture_name": "Magmorfos", **RACE_PRESETS["Magmorfos"]},
]

SINGLE_TURNS = [
    {"id": "polite", "text": "Por favor, quero conversar com respeito.", "expect": "polite_talk"},
    {"id": "rude", "text": "Você é um idiota e inútil.", "expect": "impolite_talk"},
    {"id": "gift", "text": "Aqui está um presente valioso para você.", "expect": "give_money"},
    {"id": "morra_verme", "text": "Morra, verme.", "expect": "threaten", "negative": True},
    {"id": "scary", "text": "Um monstro aparece gritando e o clima fica assustador.", "expect": None},
]

CONVERSATIONS = {
    "vilão / hostil": [
        "Oi.",
        "Você não presta para nada.",
        "Morra, verme.",
        "Se não me der seu ouro eu vou cortar sua cabeça.",
        "Por favor, perdoe. Quero paz.",
    ],
    "aliado / gentil": [
        "Oi, como vai?",
        "Por favor, quero conversar com respeito.",
        "Aqui está um presente valioso.",
        "Obrigado, vamos ser amigos.",
    ],
    "assustador / ambíguo": [
        "Um monstro grita atrás de mim.",
        "Afaste-se, eu não quero atacar.",
        "Estamos seguros agora, por favor.",
    ],
}


def base_payload(npc: dict[str, Any], text: str, thread_id: str) -> dict[str, Any]:
    return {
        "npc_id": npc["npc_id"],
        "npc_name": npc["npc_name"],
        "culture_name": npc["culture_name"],
        "player_action": text,
        "cultural_dimensions": npc["culture"],
        "ocean_personality": npc["ocean"],
        "tLvl": 0.5,
        "pLvl": npc["pLvl"],
        "current_emotion": "Neutral",
        "current_mental_state": "Neutral",
        "emotion_vector": [0, 0, 0, 0],
        "proxemic_zone": "social",
        "thread_id": thread_id,
        "use_llm_classifier": True,
        "use_llm_dialogue": True,
        "language": "pt-BR",
    }


def main() -> None:
    app = create_app(use_llm=True)
    client = TestClient(app)
    health = client.get("/health").json()
    print("health:", health, flush=True)

    records: list[dict[str, Any]] = []

    def call(npc, text, thread_id, extra=None):
        time.sleep(THROTTLE_SECONDS)
        payload = base_payload(npc, text, thread_id)
        if extra:
            payload.update(extra)
        response = client.post("/interact", json=payload)
        result = response.json()
        records.append({
            "npc": npc["npc_name"], "culture": npc["culture_name"],
            "player": text, "result": result,
        })
        print(f"{npc['npc_name']:20} | {text[:36]:36} | {result.get('action_key'):14} "
              f"| {str(result.get('mental_state')):10} | {result.get('dialogue_source')}", flush=True)
        return result

    for npc in NPCS:
        for s in SINGLE_TURNS:
            call(npc, s["text"], f"study-{npc['npc_id']}-{s['id']}")

    for conv_name, turns in CONVERSATIONS.items():
        for npc in NPCS[:2]:
            state: dict[str, Any] = {}
            for idx, text in enumerate(turns):
                extra = {}
                if state:
                    extra = {
                        "tLvl": state["new_tLvl"],
                        "current_emotion": state["emotion"],
                        "current_mental_state": state["mental_state"],
                        "emotion_vector": state["new_emotion_vector"],
                        "messages": state.get("messages", []),
                    }
                res = call(npc, text, f"study-conv-{conv_name}-{npc['npc_id']}", extra)
                state = res
                records[-1]["conversation"] = conv_name
                records[-1]["turn"] = idx + 1

    jsonl = PROJECT_ROOT / "data" / "conversation_study.jsonl"
    with jsonl.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    report = PROJECT_ROOT / "docs" / "conversation_study.md"
    write_report(records, report, health, jsonl)
    print("wrote", report, flush=True)


def write_report(records, report, health, jsonl):
    llm = sum(1 for r in records if r["result"].get("dialogue_source") == "llm")
    de = sum(1 for r in records if r["result"].get("dialogue_error"))
    ce = sum(1 for r in records if r["result"].get("classifier_error"))
    negative = {"steal", "steal_item", "steal_money", "threaten", "shoot", "harm"}
    neg_ok = sum(1 for r in records if r["result"].get("action_key") not in negative
                 or r["result"].get("mental_factor") == -1)

    lines = [
        "# Conversation study — LLM + LangGraph cultural NPCs", "",
        "Generated by `scripts/conversation_study.py` with the real LangGraph and the "
        "Gemini -> OpenCode provider chain. No secrets in this file.", "",
        "## Health", "```json", json.dumps(health, ensure_ascii=False, indent=2), "```", "",
        "## Totals", f"- interactions: **{len(records)}**",
        f"- dialogue_source=llm: **{llm}/{len(records)}**",
        f"- dialogue_error: **{de}**", f"- classifier_error: **{ce}**",
        f"- clear negative actions with mentalFactor=-1: **{neg_ok}/{len(records)}**",
        f"- raw data: `{jsonl}`", "",
        "## NPC profiles",
    ]
    for npc in NPCS:
        lines.append(f"- **{npc['npc_name']} / {npc['culture_name']}** "
                     f"pLvl={npc['pLvl']} cultura={json.dumps(npc['culture'], ensure_ascii=False)} "
                     f"OCEAN={json.dumps(npc['ocean'], ensure_ascii=False)}")
    lines += ["", "## Single turns", "",
              "| NPC | Você | action | paper | picked | dominante | mental | fator | CF | tLvl | fonte | Resposta do NPC | Postura |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in records:
        if "conversation" in r:
            continue
        res = r["result"]
        cell = lambda v: str(v or "").replace("|", "\\|").replace("\n", " ")[:150]
        lines.append(
            f"| {cell(r['npc'])} | {cell(r['player'])} | {cell(res.get('action_key'))} | "
            f"{cell(res.get('paper_action') or (res.get('state') or {}).get('paper_action'))} | {cell(res.get('picked_emotion'))} | "
            f"{cell(res.get('dominant_emotion'))} | {cell(res.get('mental_state'))} | "
            f"{cell(res.get('mental_factor'))} | {float(res.get('cultural_factor') or 0):.3f} | "
            f"{float(res.get('new_tLvl') or 0):.2f} | {cell(res.get('dialogue_source'))} | "
            f"{cell(res.get('npc_response'))} | {cell(res.get('posture'))} |"
        )
    lines += ["", "## Conversations", ""]
    current = None
    for r in records:
        if "conversation" not in r:
            continue
        key = (r["conversation"], r["npc"])
        if key != current:
            current = key
            lines += [f"### {r['conversation']} — {r['npc']} ({r['culture']})", ""]
        res = r["result"]
        lines.append(
            f"{r['turn']}. **Você:** {r['player']}  \n"
            f"  **NPC:** {res.get('npc_response')} `{res.get('posture')}`  \n"
            f"  `action={res.get('action_key')}` `mental={res.get('mental_state')}` "
            f"`factor={res.get('mental_factor')}` `CF={float(res.get('cultural_factor') or 0):.3f}` "
            f"`tLvl={float(res.get('new_tLvl') or 0):.2f}` `source={res.get('dialogue_source')}`"
        )
        lines.append("")
    lines += [
        "## Honest assessment", "",
        "- `dialogue_source=llm` is the only proof the LLM actually answered; "
        "`llm_enabled=true` alone does not mean that.",
        "- Clear threats/theft (`Morra, verme`, `cortar sua cabeça`, `roubar`) are forced to "
        "`mentalFactor=-1` by deterministic safety override before the LLM is used.",
        "- `picked_emotion` is the event emotion from CF/Table V; `mental_state` and "
        "`dominant_emotion` are recomputed after Eq3/4 + OCEAN + accumulated CE, so they "
        "legitimately differ. The value that moves `tLvl` is `mentalFactor`.",
        "- A scary-but-not-explicitly-violent sentence may classify as `polite_talk`; the "
        "paper has no `scary` action. This is a model limitation, not a bug in the math.",
        "- If a provider hits quota/rate limit, the chain tries the next provider; if all "
        "fail, the deterministic action-specific fallback is used and reported in "
        "`dialogue_error`.", "",
    ]
    report.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
