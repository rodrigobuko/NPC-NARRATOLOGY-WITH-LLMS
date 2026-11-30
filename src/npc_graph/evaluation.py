"""Evaluation harness for testing whether the idea holds."""

from __future__ import annotations

import json
from typing import Any

from .math_engine import cultural_factor, update_trust

EMOTION_AXES = ["F-A", "J-S", "S-A", "T-D"]
MENTAL_STATES = {
    "Neutral",
    "Anger",
    "Fear",
    "Trust",
    "Disgust",
    "Joy",
    "Sadness",
    "Surprise",
    "Anticipation",
}


def evaluate_interaction(result: dict[str, Any]) -> dict[str, Any]:
    """Deterministic checks on a graph result."""

    ce = result.get("emotion_vector", result.get("new_emotion_vector", [0, 0, 0, 0]))
    ee = result.get("event_emotion_vector", [0, 0, 0, 0])
    new_tlvl = float(result.get("tLvl", result.get("new_tLvl", 0.5)))
    prev = float(result.get("prev_trust", result.get("prev_tLvl", 0.5)))
    plvl = float(result.get("pLvl", result.get("pLvl", 0.1)))
    mental_factor = int(result.get("mental_factor", 0))

    trust_expected = update_trust(prev, plvl, mental_factor)
    trust_ok = abs(new_tlvl - trust_expected) < 1e-9

    cf_expected = cultural_factor(float(result.get("cd_value", 0.0)), float(result.get("cultural_dimensions", {}).get("rationality", 0.5)) if isinstance(result.get("cultural_dimensions"), dict) else 0.5)
    cf_ok = abs(float(result.get("cf", result.get("cultural_factor", 0.0))) - cf_expected) < 1e-9

    return {
        "schema_ok": _schema_ok(result),
        "trust_bounds_ok": 0.0 <= new_tlvl <= 1.0,
        "trust_math_ok": trust_ok,
        "cultural_factor_bounds_ok": 0.0 <= float(result.get("cf", result.get("cultural_factor", 0.0))) <= 1.0,
        "cultural_factor_math_ok": cf_ok,
        "emotion_bounds_ok": all(-1.0 <= float(v) <= 1.0 for v in ce),
        "event_emotion_ok": len(ee) == 4 and all(-1.0 <= float(v) <= 1.0 for v in ee),
        "mental_state_ok": result.get("current_mental_state", result.get("mental_state", "Neutral")) in MENTAL_STATES,
        "has_npc_response": bool(str(result.get("npc_response", result.get("response", ""))).strip()),
        "has_posture": bool(str(result.get("npc_posture", result.get("posture", ""))).strip()),
        "dialogue_source": result.get("dialogue_source", "unknown"),
    }


def _schema_ok(result: dict[str, Any]) -> bool:
    required = ["tLvl", "current_emotion", "current_mental_state", "cf", "npc_response"]
    if all(k in result for k in required):
        return True
    # API-shaped result
    return all(k in result for k in ["new_tLvl", "emotion", "cultural_factor", "npc_response"])


def evaluate_math_fidelity(
    result: dict[str, Any],
    *,
    expected_cf: float,
    expected_trust: float,
) -> dict[str, float]:
    cf = float(result.get("cf", result.get("cultural_factor", 0.0)))
    trust = float(result.get("tLvl", result.get("new_tLvl", 0.5)))
    return {
        "cf_abs_error": abs(cf - expected_cf),
        "trust_abs_error": abs(trust - expected_trust),
        "cf_fidelity": max(0.0, 1.0 - abs(cf - expected_cf)),
        "trust_fidelity": max(0.0, 1.0 - abs(trust - expected_trust)),
    }


def llm_judge(llm: Any, result: dict[str, Any]) -> dict[str, Any]:
    """Optional LLM-as-judge for cultural/in-character quality."""

    from .llm import _invoke, parse_json_object
    from langchain_core.messages import HumanMessage, SystemMessage

    system = (
        "You are a strict evaluator of NPC dialogue. Return ONLY JSON with keys: "
        "in_character (0-1), cultural_alignment (0-1), emotional_alignment (0-1), "
        "trust_alignment (0-1), varied_response_understanding (0-1), reason. "
        "Judge only; do not rewrite."
    )
    human = json.dumps(
        {
            "npc_name": result.get("npc_name"),
            "culture_name": result.get("culture_name"),
            "cultural_dimensions": result.get("cultural_dimensions"),
            "ocean_personality": result.get("ocean_personality"),
            "mental_state": result.get("current_mental_state", result.get("mental_state")),
            "emotion": result.get("current_emotion", result.get("emotion")),
            "tLvl": result.get("tLvl", result.get("new_tLvl")),
            "player_action": result.get("player_action"),
            "npc_response": result.get("npc_response", result.get("response")),
            "posture": result.get("npc_posture", result.get("posture")),
        },
        ensure_ascii=False,
    )
    try:
        raw = _invoke(llm, [SystemMessage(content=system), HumanMessage(content=human)])
        obj = parse_json_object(raw) or {}
        return {
            "in_character": float(obj.get("in_character", 0.0)),
            "cultural_alignment": float(obj.get("cultural_alignment", 0.0)),
            "emotional_alignment": float(obj.get("emotional_alignment", 0.0)),
            "trust_alignment": float(obj.get("trust_alignment", 0.0)),
            "varied_response_understanding": float(obj.get("varied_response_understanding", 0.0)),
            "reason": str(obj.get("reason", "")),
        }
    except Exception as exc:  # honest fallback
        return {"error": f"llm_judge failed: {exc}"}
