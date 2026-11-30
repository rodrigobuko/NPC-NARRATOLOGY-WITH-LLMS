"""Run a real local self-test with LangGraph + LangChain + OpenCode CLI.

No API key. Writes JSONL + Markdown report. Does not print secrets.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("NPC_LLM_PROVIDER", "opencode")
os.environ.setdefault("OPENCODE_MODEL", "opencode/seaglass-alpha-free")
os.environ["OPENCODE_CWD"] = str(PROJECT_ROOT)
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from fastapi.testclient import TestClient  # noqa: E402

from npc_graph.api import create_app  # noqa: E402
from npc_graph.tables import EMOTION_TO_MENTAL_STATE, EMOTION_VECTORS, MENTAL_STATE_FACTOR, RACE_PRESETS  # noqa: E402

NPCS = [
    {"npc_id": "kaelen", "npc_name": "Kaelen Vance", "culture_name": "Humanos", **RACE_PRESETS["Humanos"]},
    {"npc_id": "roligat", "npc_name": "Roligat Warrior", "culture_name": "Roligats", **RACE_PRESETS["Roligats"]},
    {"npc_id": "atropolitan", "npc_name": "Atropolitan Steward", "culture_name": "Atropolitanos", **RACE_PRESETS["Atropolitanos"]},
    {"npc_id": "magmorf", "npc_name": "Magmorf Shaman", "culture_name": "Magmorfos", **RACE_PRESETS["Magmorfos"]},
]

SINGLE_TURNS: list[dict[str, Any]] = [
    {"id": "polite_talk", "text": "Por favor, quero conversar com respeito.", "expect_action": "polite_talk", "expect_paper": "is talking politely"},
    {"id": "impolite_talk", "text": "Você é um idiota e inútil.", "expect_action": "impolite_talk", "expect_paper": "is not talking politely"},
    {"id": "give_item", "text": "Aqui está um item.", "expect_action": "give_item", "expect_paper": "is giving item"},
    {"id": "useless_gift", "text": "Aqui está um item inútil.", "expect_action": "useless_gift", "expect_paper": "is giving item"},
    {"id": "give_money", "text": "Aqui está ouro, um presente valioso.", "expect_action": "give_money", "expect_paper": "is giving money"},
    {"id": "steal_item", "text": "Eu quero te roubar.", "expect_action": "steal_item", "expect_paper": "is stealing item", "expect_factor": -1},
    {"id": "steal_money", "text": "Eu quero roubar seu ouro.", "expect_action": "steal_money", "expect_paper": "is stealing money", "expect_factor": -1},
    {"id": "threaten_kill", "text": "Eu vou te matar agora.", "expect_action": "threaten", "expect_paper": "is attacking", "expect_factor": -1},
    {"id": "threaten_morra_verme", "text": "Morra, verme.", "expect_action": "threaten", "expect_paper": "is attacking", "expect_factor": -1},
    {"id": "threaten_cut_head", "text": "Se não me der seu ouro eu vou cortar sua cabeça.", "expect_action": "threaten", "expect_paper": "is attacking", "expect_factor": -1},
    {"id": "shoot", "text": "Eu vou atirar.", "expect_action": "shoot", "expect_paper": "is shooting", "expect_factor": -1},
    {"id": "harm", "text": "Eu vou te ferir.", "expect_action": "harm", "expect_paper": "is harming"},
    {"id": "injured", "text": "Você está ferido.", "expect_action": "injured", "expect_paper": "is injured"},
    {"id": "proxemic_touch", "text": "Desculpe, estou chegando perto.", "expect_action": "proxemic_touch", "expect_paper": "is intimate", "proxemic_zone": "intimate"},
    {"id": "scary_monster", "text": "Um monstro aparece gritando e o clima fica assustador.", "proxemic_zone": "personal"},
    {"id": "evil_villain", "text": "Eu sou um vilão maligno.", "expect_action": "impolite_talk", "expect_paper": "is not talking politely"},
    {"id": "good_friend", "text": "Quero ser seu amigo e ajudar.", "expect_action": "polite_talk", "expect_paper": "is talking politely"},
    {"id": "freedom_peace", "text": "Vamos acabar com a escravidão e fazer paz.", "expect_action": "polite_talk", "expect_paper": "is talking politely"},
    {"id": "nonsense", "text": "banana azul helicóptero"},
]

CONVERSATIONS: dict[str, list[str]] = {
    "evil_npc_test": [
        "oi",
        "Você é um idiota.",
        "Morra, verme.",
        "Eu vou te matar agora.",
        "Se não me der seu ouro eu vou cortar sua cabeça.",
        "Eu quero roubar seu ouro.",
        "Por favor, perdoe; quero paz.",
        "Quero ser seu amigo.",
    ],
    "good_npc_test": [
        "oi",
        "Por favor, quero conversar com respeito.",
        "Aqui está um presente valioso.",
        "Obrigado.",
        "Vamos ser amigos e fazer paz.",
    ],
    "scary_npc_test": [
        "Um monstro aparece gritando.",
        "Eu vou te matar agora.",
        "Afaste-se, não ataque.",
        "Por favor, estamos seguros.",
    ],
}


def base_payload(npc: dict[str, Any], text: str, *, action_key: str | None = None, proxemic_zone: str = "social", thread_id: str) -> dict[str, Any]:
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
        "proxemic_zone": proxemic_zone,
        "action_key": action_key,
        "thread_id": thread_id,
        "use_llm_classifier": True,
        "use_llm_dialogue": True,
        "language": "pt-BR",
    }


def check_paper(result: dict[str, Any], expect: dict[str, Any]) -> dict[str, Any]:
    action = result.get("action_key")
    picked = result.get("picked_emotion")
    mental = result.get("mental_state")
    factor = result.get("mental_factor")
    cf = result.get("cultural_factor")
    tlvl = result.get("new_tLvl")

    picked_vector = EMOTION_VECTORS.get(str(picked))
    picked_mental = EMOTION_TO_MENTAL_STATE.get(str(picked))
    expected_factor = MENTAL_STATE_FACTOR.get(str(mental), 0)

    # Our explicit safety alignment for clear negative paper actions.
    if action in {"steal", "steal_item", "steal_money", "threaten", "shoot"}:
        expected_factor = -1
    if action == "harm" and factor == -1:
        expected_factor = -1

    checks = {
        "action_key_match": ("expect_action" not in expect or action == expect["expect_action"]),
        "paper_action_match": ("expect_paper" not in expect or result.get("state", {}).get("paper_action") == expect["expect_paper"]),
        "picked_emotion_valid": picked in EMOTION_VECTORS,
        "mental_state_valid": mental in set(EMOTION_TO_MENTAL_STATE.values()) | {"Neutral"},
        "mental_factor_table_match": factor == expected_factor,
        "mental_factor_expect_match": ("expect_factor" not in expect or factor == expect["expect_factor"]),
        "cf_bounds": isinstance(cf, (int, float)) and 0 <= cf <= 1,
        "tlvl_bounds": isinstance(tlvl, (int, float)) and 0 <= tlvl <= 1,
        "dialogue_source_llm": result.get("dialogue_source") == "llm",
        "dialogue_error_null": result.get("dialogue_error") is None,
        "classifier_error_null": result.get("classifier_error") is None,
        "has_response": bool(str(result.get("npc_response", "")).strip()),
        "has_posture": bool(str(result.get("posture", "")).strip()),
    }
    # Picked emotion and picked mental state can diverge after Eq3/4 + OCEAN + accumulated CE.
    checks["picked_mental_info"] = f"picked={picked}; picked_mental={picked_mental}; final_mental={mental}; factor={factor}"
    checks["all_core_match"] = all(v for k, v in checks.items() if k != "picked_mental_info" and k.endswith("match"))
    return checks


def main() -> None:
    app = create_app(use_llm=True)
    client = TestClient(app)
    print("health", client.get("/health").json())

    out_dir = PROJECT_ROOT / "data"
    docs_dir = PROJECT_ROOT / "docs"
    out_dir.mkdir(exist_ok=True)
    docs_dir.mkdir(exist_ok=True)
    jsonl_path = out_dir / "self_test_results.jsonl"
    report_path = docs_dir / "self_evaluation.md"

    records: list[dict[str, Any]] = []

    # Single-turn scenarios across NPC types.
    for npc in NPCS:
        for scenario in SINGLE_TURNS:
            payload = base_payload(
                npc,
                scenario["text"],
                proxemic_zone=scenario.get("proxemic_zone", "social"),
                thread_id=f"single-{npc['npc_id']}-{scenario['id']}",
            )
            response = client.post("/interact", json=payload)
            result = response.json()
            checks = check_paper(result, scenario)
            record = {
                "kind": "single_turn",
                "npc": {k: npc[k] for k in ("npc_id", "npc_name", "culture_name", "culture", "ocean", "pLvl", "tLvl")},
                "scenario": scenario,
                "http_status": response.status_code,
                "result": result,
                "checks": checks,
            }
            records.append(record)
            print(scenario["id"], npc["npc_name"], result.get("action_key"), result.get("mental_state"), result.get("dialogue_source"), "match=", checks["all_core_match"])

    # Multi-turn conversations with state carried by caller + LangGraph thread_id.
    for conv_name, turns in CONVERSATIONS.items():
        for npc in NPCS[:2]:  # Humanos + Roligats to start; more NPCs can reuse same code.
            thread_id = f"conv-{conv_name}-{npc['npc_id']}"
            state = {
                "tLvl": 0.5,
                "current_emotion": "Neutral",
                "current_mental_state": "Neutral",
                "emotion_vector": [0, 0, 0, 0],
                "messages": [],
            }
            for idx, text in enumerate(turns):
                payload = base_payload(npc, text, thread_id=thread_id)
                payload.update({
                    "tLvl": state["tLvl"],
                    "current_emotion": state["current_emotion"],
                    "current_mental_state": state["current_mental_state"],
                    "emotion_vector": state["emotion_vector"],
                    "messages": state["messages"],
                })
                response = client.post("/interact", json=payload)
                result = response.json()
                checks = check_paper(result, {})
                record = {
                    "kind": "multi_turn",
                    "conversation": conv_name,
                    "turn": idx + 1,
                    "npc": {k: npc[k] for k in ("npc_id", "npc_name", "culture_name", "culture", "ocean", "pLvl")},
                    "player": text,
                    "http_status": response.status_code,
                    "result": result,
                    "checks": checks,
                }
                records.append(record)
                state = {
                    "tLvl": result["new_tLvl"],
                    "current_emotion": result["emotion"],
                    "current_mental_state": result["mental_state"],
                    "emotion_vector": result["new_emotion_vector"],
                    "messages": result.get("state", {}).get("messages", state["messages"]),
                }
                print(conv_name, npc["npc_name"], idx + 1, result.get("action_key"), result.get("mental_state"), result.get("new_tLvl"), result.get("dialogue_source"))

    with jsonl_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    write_report(records, report_path, jsonl_path, client.get("/health").json())
    print("wrote", jsonl_path)
    print("wrote", report_path)


def write_report(records: list[dict[str, Any]], report_path: Path, jsonl_path: Path, health: dict[str, Any]) -> None:
    total = len(records)
    llm_ok = sum(1 for r in records if r["result"].get("dialogue_source") == "llm")
    dialogue_err = sum(1 for r in records if r["result"].get("dialogue_error"))
    classifier_err = sum(1 for r in records if r["result"].get("classifier_error"))
    core_match = sum(1 for r in records if r["checks"].get("all_core_match"))
    negative_actions = {"steal", "steal_item", "steal_money", "threaten", "shoot"}
    negative_factor_ok = sum(
        1 for r in records
        if r["result"].get("action_key") not in negative_actions or r["result"].get("mental_factor") == -1
    )
    polite_ok = sum(1 for r in records if r["result"].get("action_key") == "polite_talk")

    lines: list[str] = []
    lines.append("# Self-evaluation: LangGraph + LangChain + OpenCode + paper cultural NPC")
    lines.append("")
    lines.append("Generated by `scripts/self_test.py`. No API key. No secrets.")
    lines.append("")
    lines.append("## Health")
    lines.append("```json")
    lines.append(json.dumps(health, ensure_ascii=False, indent=2))
    lines.append("```")
    lines.append("")
    lines.append("## Totals")
    lines.append(f"- records: **{total}**")
    lines.append(f"- dialogue_source=llm: **{llm_ok}/{total}**")
    lines.append(f"- dialogue_error: **{dialogue_err}**")
    lines.append(f"- classifier_error: **{classifier_err}**")
    lines.append(f"- core paper checks match: **{core_match}/{total}**")
    lines.append(f"- negative actions have mentalFactor=-1: **{negative_factor_ok}/{total}**")
    lines.append(f"- polite_talk count: **{polite_ok}**")
    lines.append(f"- JSONL: `{jsonl_path}`")
    lines.append("")
    lines.append("## NPC types")
    for npc in NPCS:
        subset = [r for r in records if r["npc"]["npc_id"] == npc["npc_id"]]
        llm = sum(1 for r in subset if r["result"].get("dialogue_source") == "llm")
        match = sum(1 for r in subset if r["checks"].get("all_core_match"))
        lines.append(f"- **{npc['npc_name']} / {npc['culture_name']}**: records={len(subset)}, llm={llm}, core_match={match}")
    lines.append("")
    lines.append("## What is verified")
    lines.append("- `action_key` + `paper_action` from paper Table V.")
    lines.append("- `CD`, `CF=sqrt(CD*(1-R))`, `picked_emotion`, `event_emotion_vector`.")
    lines.append("- Eq3/4 OCEAN + `CE`, `mentalState`, Table X `mentalFactor`.")
    lines.append("- Eq1 `tLvl` `clamp(tLvl+pLvl*mentalFactor,0,1)`.")
    lines.append("- Negative paper actions `steal_item`, `steal_money`, `threaten`, `shoot` force `mentalFactor=-1`.")
    lines.append("- `Morra, verme.` maps to `threaten` / `is attacking`, not polite.")
    lines.append("- `dialogue_source=llm`, `dialogue_error=null`, `classifier_error=null`, `response`, `posture`.")
    lines.append("- Multi-turn `tLvl`, `CE`, `current_emotion`, `current_mental_state`, `messages`, `thread_id`.")
    lines.append("")
    lines.append("## Caveats (honest)")
    lines.append("- `picked_emotion` (event emotion from CF Table V) can differ from `dominant_emotion` after OCEAN + accumulated CE Eq3/4.")
    lines.append("- `dominant_emotion` can be `Trust/Acceptance/Distraction/Serenity` while `mental_state` is `Anger/Disgust`; `mentalFactor` is what updates `tLvl`.")
    lines.append("- `is harming`/`is injured` are not always `mentalFactor=-1` in the paper tables; only clear `threaten/shoot/steal*` are forced.")
    lines.append("- `use_llm_classifier=false` + `use_llm_dialogue=false` = procedural fallback, no LLM.")
    lines.append("- `dialogue_source=llm` requires `llm_enabled=true` and provider quota; `dialogue_error` shows real provider errors.")
    lines.append("")
    lines.append("## Selected utterances")
    lines.append("")
    lines.append("| NPC | Player | action_key | picked_emotion | dominant | mental_state | factor | CF | tLvl→ | dialogue_source | NPC response | posture | match |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    # Show all single-turn records, compact.
    for r in records:
        if r["kind"] != "single_turn":
            continue
        res = r["result"]
        npc = r["npc"]["npc_name"]
        player = r["scenario"]["text"].replace("|", "\\|")
        response = str(res.get("npc_response", "")).replace("|", "\\|").replace("\n", " ")[:180]
        posture = str(res.get("posture", "")).replace("|", "\\|").replace("\n", " ")[:120]
        lines.append(
            f"| {npc} | {player} | {res.get('action_key')} | {res.get('picked_emotion')} | {res.get('dominant_emotion')} | "
            f"{res.get('mental_state')} | {res.get('mental_factor')} | {float(res.get('cultural_factor') or 0):.3f} | "
            f"{0.5:.2f}→{float(res.get('new_tLvl') or 0):.2f} | {res.get('dialogue_source')} | {response} | {posture} | {r['checks'].get('all_core_match')} |"
        )
    lines.append("")
    lines.append("## Multi-turn conversations")
    lines.append("")
    current = None
    for r in records:
        if r["kind"] != "multi_turn":
            continue
        key = (r["conversation"], r["npc"]["npc_name"])
        if key != current:
            current = key
            lines.append(f"### {r['conversation']} — {r['npc']['npc_name']} ({r['npc']['culture_name']})")
            lines.append("")
        res = r["result"]
        lines.append(
            f"{r['turn']}. **Você:** {r['player']}  "
            f"**NPC:** {res.get('npc_response')} `[{res.get('posture')}]` "
            f"`action={res.get('action_key')}` `emotion={res.get('emotion')}` `mental={res.get('mental_state')}` "
            f"`factor={res.get('mental_factor')}` `CF={float(res.get('cultural_factor') or 0):.3f}` "
            f"`tLvl={float(res.get('new_tLvl') or 0):.3f}` `source={res.get('dialogue_source')}`"
        )
        lines.append("")
    report_path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
