"""LangGraph stateful NPC interaction graph."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from .llm import classify_action_with_llm, generate_dialogue
from .math_engine import (
    apply_ocean_filter,
    cd_value_for,
    clamp,
    classify_action,
    cultural_factor,
    dominant_emotion_and_state,
    emotion_vector_for,
    mental_factor_for,
    pick_emotion_by_cf,
    update_emotion_vector,
    update_trust,
)
from .models import CulturalDimensions, OCEANPersonality
from .tables import ACTION_SPECS


class NPCStateSchema(TypedDict, total=False):
    npc_id: str
    npc_name: str
    culture_name: str
    player_action: str
    cultural_dimensions: dict[str, float]
    ocean_personality: dict[str, float]
    tLvl: float
    pLvl: float
    current_emotion: str
    current_mental_state: str
    emotion_vector: list[float]
    proxemic_zone: str
    action_key: str
    paper_action: str
    messages: list[dict[str, Any]]
    language: str
    use_llm_classifier: bool
    use_llm_dialogue: bool

    # fields filled by nodes
    picked_action_key: str
    cd_key: str
    cd_value: float
    cf: float
    emotions_pool: list[str]
    picked_emotion: str
    cf_range: str
    event_emotion_vector: list[float]
    new_emotion_vector: list[float]
    dominant_emotion: str
    mental_factor: int
    prev_trust: float
    new_trust: float
    npc_response: str
    npc_posture: str
    dialogue_source: str
    dialogue_error: str | None
    classifier_error: str | None
    trace: list[dict[str, Any]]


def _trace(state: NPCStateSchema, node: str, data: dict[str, Any]) -> list[dict[str, Any]]:
    trace = list(state.get("trace", []))
    trace.append({"node": node, **data})
    return trace


def normalize_state(state: dict[str, Any]) -> NPCStateSchema:
    normalized: NPCStateSchema
    culture = state.get("cultural_dimensions") or CulturalDimensions().model_dump()
    ocean = state.get("ocean_personality") or OCEANPersonality().model_dump()
    ce = list(state.get("emotion_vector", [0.0, 0.0, 0.0, 0.0]))[:4]
    while len(ce) < 4:
        ce.append(0.0)
    normalized = NPCStateSchema(
        npc_id=state.get("npc_id", "npc"),
        npc_name=state.get("npc_name", state.get("npc_id", "NPC")),
        culture_name=state.get("culture_name", "Unknown"),
        player_action=state.get("player_action", ""),
        cultural_dimensions={k: clamp(float(v)) for k, v in culture.items()},
        ocean_personality={k: clamp(float(v)) for k, v in ocean.items()},
        tLvl=clamp(float(state.get("tLvl", 0.5))),
        pLvl=clamp(float(state.get("pLvl", 0.1))),
        current_emotion=state.get("current_emotion", "Neutral"),
        current_mental_state=state.get("current_mental_state", "Neutral"),
        emotion_vector=[max(-1.0, min(1.0, float(v))) for v in ce],
        proxemic_zone=state.get("proxemic_zone", "social"),
        action_key=state.get("action_key", ""),
        messages=list(state.get("messages", [])),
        language=state.get("language", "pt-BR"),
        use_llm_classifier=bool(state.get("use_llm_classifier", True)),
        use_llm_dialogue=bool(state.get("use_llm_dialogue", True)),
        trace=list(state.get("trace", [])),
    )
    # Preserve any extra keys produced by upstream nodes.
    for key, value in state.items():
        if key not in normalized:
            normalized[key] = value  # type: ignore[index]
    return normalized


class NPCGraph:
    """Compiled LangGraph app."""

    def __init__(self, llm: Any | None = None, checkpointer: Any | None = None):
        self.llm = llm
        self.checkpointer = checkpointer or MemorySaver()
        self.schema = NPCStateSchema
        self.app = self._build().compile(checkpointer=self.checkpointer)

    def _build(self) -> StateGraph:
        g = StateGraph(NPCStateSchema)
        g.add_node("action_evaluator", self.action_evaluator)
        g.add_node("emotion_engine", self.emotion_engine)
        g.add_node("trust_tracker", self.trust_tracker)
        g.add_node("dialogue_generator", self.dialogue_generator)
        g.set_entry_point("action_evaluator")
        g.add_edge("action_evaluator", "emotion_engine")
        g.add_edge("emotion_engine", "trust_tracker")
        g.add_edge("trust_tracker", "dialogue_generator")
        g.add_edge("dialogue_generator", END)
        return g

    # Node 1: ActionEvaluator -------------------------------------------------
    def action_evaluator(self, state: NPCStateSchema) -> dict[str, Any]:
        st = normalize_state(dict(state))
        player_action = st["player_action"]
        explicit = st.get("action_key") or None

        classifier: dict[str, Any] = {"classifier": "deterministic"}
        if self.llm is not None and st.get("use_llm_classifier", True) and not explicit:
            classification = classify_action_with_llm(
                self.llm, player_action, fallback_action_key=explicit
            )
            action_key = classification.action_key
            classifier = {"classifier": "llm", **classification.model_dump()}
        else:
            action_key = classify_action(player_action, explicit)
            classifier = {"classifier": "deterministic", "action_key": action_key}

        if action_key not in ACTION_SPECS:
            action_key = "polite_talk"

        # Proxemic reality wins over a generic polite-talk classifier.
        if not explicit and st.get("proxemic_zone") == "intimate" and action_key not in {
            "steal", "steal_item", "steal_money", "threaten", "shoot", "harm", "injured", "impolite_talk"
        }:
            action_key = "proxemic_touch"
        elif not explicit and st.get("proxemic_zone") == "personal" and action_key not in {
            "steal", "steal_item", "steal_money", "threaten", "shoot", "harm", "injured", "impolite_talk", "polite_talk"
        }:
            action_key = "zone_personal"

        spec = ACTION_SPECS[action_key]
        cd_key = spec["cdKey"]
        culture = dict(st["cultural_dimensions"])
        culture_with_trust = {**culture, "tLvl": st["tLvl"], "trust": st["tLvl"]}
        # LLM may explain which CD is relevant; CD itself remains deterministic state.
        if classifier.get("cd_key") in {"politeness", "wealth", "dignity", "collectivism", "trust", "rationality"}:
            cd_key = str(classifier["cd_key"])
        cd_value = clamp(cd_value_for(cd_key, culture_with_trust))
        rationality = clamp(float(culture.get("rationality", 0.5)))
        cf = cultural_factor(cd_value, rationality)

        emotions_pool = list(spec["emotions"])
        rule_note = f"{spec['cdLabel']}={cd_value:.3f}"
        if action_key in {"useless_gift", "give_item"} and float(culture.get("wealth", 0.5)) >= 0.65:
            emotions_pool = list(spec.get("wealthySnubEmotions", emotions_pool))
            rule_note += " high wealth rejects useless item"

        picked_emotion, cf_range = pick_emotion_by_cf(cf, emotions_pool)
        ee = emotion_vector_for(picked_emotion)
        paper_action = spec["paperAction"]
        proxemic_zone = st["proxemic_zone"]
        if classifier.get("proxemic_zone") in {"public", "social", "personal", "intimate"}:
            proxemic_zone = classifier["proxemic_zone"]

        update = {
            "picked_action_key": action_key,
            "action_key": action_key,
            "paper_action": paper_action,
            "cd_key": cd_key,
            "cd_value": cd_value,
            "cf": cf,
            "proxemic_zone": proxemic_zone,
            "emotions_pool": emotions_pool,
            "picked_emotion": picked_emotion,
            "cf_range": cf_range,
            "event_emotion_vector": ee,
            "trace": _trace(
                st,
                "action_evaluator",
                {
                    **classifier,
                    "action_key": action_key,
                    "paper_action": paper_action,
                    "proxemic_zone": proxemic_zone,
                    "cd_key": cd_key,
                    "cd_value": cd_value,
                    "rationality": rationality,
                    "cf": cf,
                    "cf_range": cf_range,
                    "picked_emotion": picked_emotion,
                    "rule_note": rule_note,
                },
            ),
        }
        return update

    # Node 2: EmotionEngine ---------------------------------------------------
    def emotion_engine(self, state: NPCStateSchema) -> dict[str, Any]:
        st = normalize_state(dict(state))
        ee = list(st.get("event_emotion_vector") or emotion_vector_for(st.get("picked_emotion", "Neutral")))
        ocean = st["ocean_personality"]
        ne = apply_ocean_filter(ee, ocean)
        next_ce = update_emotion_vector(st["emotion_vector"], ne)
        dominant, mental = dominant_emotion_and_state(next_ce, st.get("picked_emotion", "Neutral"))
        mental_factor = mental_factor_for(mental)
        # Paper game mechanics: stealing item/money and attacking are negative
        # player actions. Do not let accumulated CE/OCEAN turn them into +1 trust.
        action_key = st.get("action_key", st.get("picked_action_key", ""))
        if action_key in {"steal", "steal_item", "steal_money", "threaten", "shoot"}:
            mental_factor = -1
            # Keep mental state aligned with reality for DialogueGenerator/fallback.
            if action_key in {"steal", "steal_item", "steal_money"}:
                mental = "Disgust"
            elif action_key in {"threaten", "shoot"}:
                mental = "Anger"
        elif action_key == "harm" and mental_factor == 1:
            mental_factor = -1
            mental = "Anger"
        elif action_key == "impolite_talk" and mental in {"Joy", "Trust"}:
            mental = "Disgust"
            mental_factor = -1
        return {
            "event_emotion_vector": ee,
            "new_emotion_vector": next_ce,
            "emotion_vector": next_ce,
            "dominant_emotion": dominant,
            "current_emotion": dominant,
            "current_mental_state": mental,
            "mental_factor": mental_factor,
            "trace": _trace(
                st,
                "emotion_engine",
                {
                    "event_emotion_vector": ee,
                    "new_emotion_vector": next_ce,
                    "ocean": ocean,
                    "dominant_emotion": dominant,
                    "mental_state": mental,
                    "mental_factor": mental_factor,
                },
            ),
        }

    # Node 3: TrustTracker ----------------------------------------------------
    def trust_tracker(self, state: NPCStateSchema) -> dict[str, Any]:
        st = normalize_state(dict(state))
        prev = clamp(st["tLvl"])
        plvl = clamp(st["pLvl"])
        mental_factor = int(st.get("mental_factor", 0))
        new_tlvl = update_trust(prev, plvl, mental_factor)
        return {
            "prev_trust": prev,
            "new_trust": new_tlvl,
            "tLvl": new_tlvl,
            "trace": _trace(
                st,
                "trust_tracker",
                {
                    "prev_trust": prev,
                    "pLvl": plvl,
                    "mental_factor": mental_factor,
                    "new_trust": new_tlvl,
                },
            ),
        }

    # Node 4: DialogueGenerator ----------------------------------------------
    def dialogue_generator(self, state: NPCStateSchema) -> dict[str, Any]:
        st = normalize_state(dict(state))
        use_llm = self.llm is not None and st.get("use_llm_dialogue", True)
        dialogue = generate_dialogue(self.llm if use_llm else None, dict(st), st["player_action"])
        messages = list(st["messages"])
        messages.append({"role": "user", "content": st["player_action"]})
        messages.append({"role": "assistant", "content": dialogue.response})
        return {
            "npc_response": dialogue.response,
            "npc_posture": dialogue.posture,
            "dialogue_source": dialogue.source if use_llm else "deterministic_fallback",
            "dialogue_error": dialogue.error,
            "messages": messages,
            "trace": _trace(
                st,
                "dialogue_generator",
                {
                    "llm_used": use_llm,
                    "source": dialogue.source if use_llm else "deterministic_fallback",
                    "response": dialogue.response,
                    "posture": dialogue.posture,
                    "error": dialogue.error,
                    "tLvl": st["tLvl"],
                    "mental_state": st["current_mental_state"],
                    "emotion": st["current_emotion"],
                },
            ),
        }

    # Runner ------------------------------------------------------------------
    def run(self, state: dict[str, Any], *, thread_id: str = "default") -> dict[str, Any]:
        st = normalize_state(state)
        config = {"configurable": {"thread_id": thread_id}}
        result = self.app.invoke(dict(st), config=config)
        return dict(result)


def build_npc_graph(llm: Any | None = None, checkpointer: Any | None = None) -> NPCGraph:
    return NPCGraph(llm=llm, checkpointer=checkpointer)
