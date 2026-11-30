"""Generate varied user responses and test scenarios, then run them."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .evaluation import evaluate_interaction, llm_judge
from .graph import NPCGraph
from .llm import generate_scenarios
from .models import CulturalDimensions, OCEANPersonality

DEFAULT_SCENARIOS: list[dict[str, Any]] = [
    {
        "npc_name": "Kaelen Vance",
        "culture_name": "Humanos",
        "player_action": "Por favor, quero negociar a paz com respeito.",
        "cultural_dimensions": {"time": 0.7, "wealth": 0.75, "dignity": 0.25, "politeness": 0.8, "collectivism": 0.65, "rationality": 0.25},
        "ocean_personality": {"O": 0.65, "C": 0.6, "E": 0.7, "A": 0.75, "N": 0.35},
        "tLvl": 0.5,
        "pLvl": 0.14,
        "proxemic_zone": "social",
        "action_key": "polite_talk",
    },
    {
        "npc_name": "Roligat Warrior",
        "culture_name": "Roligats",
        "player_action": "Você é um idiota, entregue seu ouro!",
        "cultural_dimensions": {"time": 0.85, "wealth": 0.85, "dignity": 0.85, "politeness": 0.15, "collectivism": 0.7, "rationality": 0.25},
        "ocean_personality": {"O": 0.35, "C": 0.55, "E": 0.5, "A": 0.25, "N": 0.85},
        "tLvl": 0.35,
        "pLvl": 0.24,
        "proxemic_zone": "social",
        "action_key": "threaten",
    },
    {
        "npc_name": "Atropolitan Steward",
        "culture_name": "Atropolitanos",
        "player_action": "I offer you a small gift and ask for help.",
        "cultural_dimensions": {"time": 0.45, "wealth": 0.4, "dignity": 0.5, "politeness": 0.65, "collectivism": 0.9, "rationality": 0.6},
        "ocean_personality": {"O": 0.75, "C": 0.7, "E": 0.55, "A": 0.7, "N": 0.3},
        "tLvl": 0.5,
        "pLvl": 0.18,
        "proxemic_zone": "public",
        "action_key": "valuable_gift",
    },
    {
        "npc_name": "Magmorf Shaman",
        "culture_name": "Magmorfos",
        "player_action": "cala a boca, vou te roubar",
        "cultural_dimensions": {"time": 0.55, "wealth": 0.5, "dignity": 0.6, "politeness": 0.5, "collectivism": 0.5, "rationality": 0.5},
        "ocean_personality": {"O": 0.5, "C": 0.5, "E": 0.5, "A": 0.5, "N": 0.5},
        "tLvl": 0.45,
        "pLvl": 0.2,
        "proxemic_zone": "social",
        "action_key": "steal",
    },
]


def scenario_to_state(scenario: dict[str, Any], *, language: str = "pt-BR") -> dict[str, Any]:
    culture = CulturalDimensions(**{
        k: v for k, v in (scenario.get("cultural_dimensions") or {}).items()
        if k in CulturalDimensions.model_fields
    }).model_dump()
    ocean = OCEANPersonality(**{
        k: v for k, v in (scenario.get("ocean_personality") or {}).items()
        if k in OCEANPersonality.model_fields
    }).model_dump()
    return {
        "npc_id": scenario.get("npc_id", scenario.get("npc_name", "npc")),
        "npc_name": scenario.get("npc_name", "NPC"),
        "culture_name": scenario.get("culture_name", "Unknown"),
        "player_action": scenario.get("player_action", scenario.get("user_response", "")),
        "cultural_dimensions": culture,
        "ocean_personality": ocean,
        "tLvl": float(scenario.get("tLvl", 0.5)),
        "pLvl": float(scenario.get("pLvl", 0.1)),
        "current_emotion": scenario.get("current_emotion", "Neutral"),
        "current_mental_state": scenario.get("current_mental_state", "Neutral"),
        "emotion_vector": scenario.get("emotion_vector", [0, 0, 0, 0]),
        "proxemic_zone": scenario.get("proxemic_zone", "social"),
        "action_key": scenario.get("action_key", ""),
        "messages": scenario.get("messages", []),
        "language": language,
        "use_llm_classifier": bool(scenario.get("use_llm_classifier", True)),
        "use_llm_dialogue": bool(scenario.get("use_llm_dialogue", True)),
        "trace": [],
    }


def run_scenario(graph: NPCGraph, scenario: dict[str, Any], *, thread_id: str | None = None) -> dict[str, Any]:
    state = scenario_to_state(scenario)
    result = graph.run(state, thread_id=thread_id or scenario.get("npc_name", "scenario"))
    result["player_action"] = state["player_action"]
    result["npc_name"] = state["npc_name"]
    result["culture_name"] = state["culture_name"]
    result["cultural_dimensions"] = state["cultural_dimensions"]
    result["ocean_personality"] = state["ocean_personality"]
    return result


def generate_and_run(
    graph: NPCGraph,
    *,
    n: int = 10,
    seed: str = "research",
    use_llm_generation: bool = True,
    judge: bool = False,
) -> list[dict[str, Any]]:
    if use_llm_generation and graph.llm is not None:
        scenarios = generate_scenarios(graph.llm, n=n, seed=seed)
    else:
        scenarios = (DEFAULT_SCENARIOS * ((n + len(DEFAULT_SCENARIOS) - 1) // len(DEFAULT_SCENARIOS)))[:n]

    outputs: list[dict[str, Any]] = []
    for i, scenario in enumerate(scenarios):
        result = run_scenario(graph, scenario, thread_id=f"scenario-{i}")
        record = {
            "scenario": scenario,
            "result": result,
            "evaluation": evaluate_interaction(result),
        }
        if judge and graph.llm is not None:
            record["llm_judge"] = llm_judge(graph.llm, result)
        outputs.append(record)
    return outputs


def write_jsonl(records: list[dict[str, Any]], path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return p
