"""CLI: python -m npc_graph [message] or python -m npc_graph --scenarios N."""

from __future__ import annotations

import argparse
import json
import os

from .graph import NPCGraph
from .llm import make_llm
from .scenario_generator import generate_and_run, write_jsonl
from .tables import RACE_PRESETS


def main() -> None:
    parser = argparse.ArgumentParser(prog="npc_graph")
    parser.add_argument("message", nargs="?", default="Por favor, quero negociar a paz com respeito.")
    parser.add_argument("--scenarios", type=int, default=0)
    parser.add_argument("--out", default="data/scenario_results.jsonl")
    parser.add_argument("--culture", default="Humanos", choices=list(RACE_PRESETS))
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--judge", action="store_true")
    args = parser.parse_args()

    llm = None
    if not args.no_llm and (os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        llm = make_llm()

    graph = NPCGraph(llm=llm)

    if args.scenarios:
        records = generate_and_run(graph, n=args.scenarios, judge=args.judge)
        out = write_jsonl(records, args.out)
        print(f"wrote {len(records)} records to {out}")
        return

    preset = RACE_PRESETS[args.culture]
    state = {
        "npc_id": "npc-1",
        "npc_name": "NPC",
        "culture_name": args.culture,
        "player_action": args.message,
        "cultural_dimensions": preset["culture"],
        "ocean_personality": preset["ocean"],
        "tLvl": preset["tLvl"],
        "pLvl": preset["pLvl"],
        "emotion_vector": [0, 0, 0, 0],
        "proxemic_zone": "social",
        "use_llm_classifier": not args.no_llm,
        "use_llm_dialogue": not args.no_llm,
        "trace": [],
    }
    result = graph.run(state, thread_id="cli")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
