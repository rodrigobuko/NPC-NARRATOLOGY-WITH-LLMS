"""LangChain Google Gemini integration.

The deterministic math in `math_engine.py` is independent of this module. If no
LLM is available, the graph still runs with deterministic fallbacks; tests can
inject any object with `.invoke(messages) -> response.content`.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from pydantic import BaseModel, Field

from .math_engine import classify_action
from .tables import ACTION_SPECS

NEGATIVE_ACTIONS = {
    "steal",
    "steal_item",
    "steal_money",
    "threaten",
    "shoot",
    "harm",
}

try:  # LangChain Google GenAI is optional at import time for pure-math tests.
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_google_genai import ChatGoogleGenerativeAI
except Exception:  # pragma: no cover - only hit if dependency is missing.
    ChatGoogleGenerativeAI = None  # type: ignore[assignment]
    HumanMessage = None  # type: ignore[assignment]
    SystemMessage = None  # type: ignore[assignment]


class ActionClassification(BaseModel):
    action_key: str = "polite_talk"
    paper_action: str = ""
    cd_key: str = ""
    cd_value: float | None = Field(None, ge=0.0, le=1.0)
    proxemic_zone: str = ""
    relevant_cultural_dimensions: list[str] = Field(default_factory=list)
    relevant_ocean_traits: list[str] = Field(default_factory=list)
    picked_emotion_hint: str = ""
    mental_state_hint: str = ""
    mental_factor_hint: int | None = None
    reason: str = ""
    error: str | None = None
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    extracted_intent: str = ""


class NPCDialogue(BaseModel):
    response: str = ""
    posture: str = ""
    source: str = "llm"
    error: str | None = None


def make_llm(
    *,
    model: str | None = None,
    temperature: float = 0.7,
    api_key: str | None = None,
) -> Any:
    """Create a LangChain ChatGoogleGenerativeAI using Gemini API key.

    `GEMINI_API_KEY` is what the user has exported. `GOOGLE_API_KEY` is what
    `langchain-google-genai` reads natively; we accept either and pass it
    explicitly as `google_api_key`.
    """

    provider = os.environ.get("NPC_LLM_PROVIDER", "google").strip().lower()

    # No-key route: use OpenCode's own provider/auth and free opencode/*-free models.
    if provider in {"opencode", "opencode-cli"} or model == "opencode/seaglass-alpha-free":
        from .opencode_chat import OpenCodeCLIChatModel

        return OpenCodeCLIChatModel(
            model_name=model or os.environ.get("OPENCODE_MODEL", "opencode/seaglass-alpha-free"),
            executable=os.environ.get("OPENCODE_BIN", "opencode"),
            timeout=int(os.environ.get("OPENCODE_TIMEOUT", "60")),
            cwd=os.environ.get("OPENCODE_CWD") or None,
            standalone=os.environ.get("OPENCODE_STANDALONE", "").lower() in {"1", "true", "yes"},
        )

    if ChatGoogleGenerativeAI is None:
        raise RuntimeError(
            "langchain-google-genai is not installed. Install project dependencies first."
        )

    key = api_key or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            "No Google API key found. Export GEMINI_API_KEY or GOOGLE_API_KEY, "
            "or set NPC_LLM_PROVIDER=opencode to use `opencode run` without a key."
        )

    model_name = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    return ChatGoogleGenerativeAI(
        model=model_name,
        temperature=temperature,
        google_api_key=key,
        timeout=30,
        max_retries=1,
    )


def content_to_text(content: Any) -> str:
    """Normalize LangChain message content to plain text."""

    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text", item.get("content", ""))))
            else:
                parts.append(str(item))
        return "".join(parts)
    return str(content)


def strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_json_object(text: str) -> dict[str, Any] | None:
    """Best-effort JSON object extraction from LLM output."""

    cleaned = strip_code_fences(text)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(0))
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            return None
    return None


def _invoke(llm: Any, messages: list[Any]) -> str:
    response = llm.invoke(messages)
    return content_to_text(getattr(response, "content", response))


def classify_action_with_llm(
    llm: Any,
    player_text: str,
    *,
    fallback_action_key: str | None = None,
) -> ActionClassification:
    """Use LLM to understand varied user responses; fallback to regex."""

    fallback = classify_action(player_text, fallback_action_key)
    if llm is None:
        return ActionClassification(action_key=fallback, confidence=0.5, reason="deterministic fallback")

    # Paper quick/basic negative actions are procedural. Do not spend an LLM call
    # classifying what is already unambiguous.
    if fallback in NEGATIVE_ACTIONS:
        spec = ACTION_SPECS[fallback]
        return ActionClassification(
            action_key=fallback,
            paper_action=spec["paperAction"],
            cd_key=spec["cdKey"],
            confidence=1.0,
            reason="deterministic paper action; no LLM classifier needed",
        )

    actions_table = json.dumps(
        {
            key: {
                "paperAction": spec["paperAction"],
                "cdKey": spec["cdKey"],
                "emotions": spec["emotions"],
            }
            for key, spec in sorted(ACTION_SPECS.items())
        },
        ensure_ascii=False,
    )
    system = f"""
You are ActionEvaluator for a cultural NPC simulator based on Bicalho-Feijó-Baffa (2020).

Your job is NOT to write NPC dialogue and NOT to calculate CF/tLvl. Classify the player's natural-language input into the paper model.

Allowed action_key values and paper semantics:
{actions_table}

Paper basics you must preserve:
- is attacking -> threaten; is shooting -> shoot; is harming -> harm; is injured -> injured.
- is giving item -> give_item/useless_gift; is giving money -> give_money/valuable_gift.
- is stealing item -> steal_item/steal; is stealing money -> steal_money.
- is talking politely -> polite_talk; is not talking politely -> impolite_talk.
- is social -> zone_social; is personal -> zone_personal; is intimate -> zone_intimate/proxemic_touch.
- CF = sqrt(CD * (1 - R)). CD comes from cdKey: politeness, wealth, dignity, collectivism, trust.
- mentalFactor comes from mentalState Table X. `steal*`, `threaten`, `shoot` are negative; do not classify threats as gifts.

CRITICAL: "passar todo o seu ouro", "Saco a espada e falo para passar todo o seu ouro", "entregue seu ouro" are threaten + steal_money, NOT is giving money. `ouro` alone is not a gift.
CRITICAL: "o dia que você vai morrer" is threaten/is attacking, NOT polite_talk.
CRITICAL: keep basic actions above; use exact action_key.

Return ONLY JSON with keys:
action_key, paper_action, cd_key, cd_value, proxemic_zone,
relevant_cultural_dimensions, relevant_ocean_traits,
picked_emotion_hint, mental_state_hint, mental_factor_hint,
confidence, reason, extracted_intent.

cd_value only if the text explicitly implies a [0,1] value for the NPC's CD; otherwise null.
relevant_cultural_dimensions can include time, wealth, dignity, politeness, collectivism, rationality.
relevant_ocean_traits can include O, C, E, A, N.
picked_emotion_hint should be one of the four emotions for action_key or empty.
mental_state_hint should be Neutral/Anger/Fear/Trust/Disgust/Joy/Sadness/Surprise/Anticipation or empty.
Do NOT invent new action_key values. If ambiguous, choose polite_talk.
""".strip()
    human = f"Player input: {player_text!r}\nExplicit action_key hint: {fallback_action_key or 'none'}\nDeterministic fallback guess: {fallback}"
    try:
        raw = _invoke(llm, [SystemMessage(content=system), HumanMessage(content=human)])  # type: ignore[misc]
        obj = parse_json_object(raw) or {}
        key = str(obj.get("action_key", fallback))
        if key not in ACTION_SPECS:
            key = fallback

        # Deterministic safety override: never let an LLM turn clear threat/theft into positive action.
        deterministic = classify_action(player_text, fallback_action_key)
        if deterministic in NEGATIVE_ACTIONS and key not in NEGATIVE_ACTIONS:
            key = deterministic
        if key in {"valuable_gift", "useless_gift", "give_money", "give_item"} and deterministic in NEGATIVE_ACTIONS:
            key = deterministic

        spec = ACTION_SPECS[key]
        return ActionClassification(
            action_key=key,
            paper_action=str(obj.get("paper_action", spec["paperAction"])),
            cd_key=str(obj.get("cd_key", spec["cdKey"])),
            cd_value=(float(obj["cd_value"]) if obj.get("cd_value") not in (None, "") else None),
            proxemic_zone=str(obj.get("proxemic_zone", "")),
            relevant_cultural_dimensions=[str(x) for x in obj.get("relevant_cultural_dimensions", [])],
            relevant_ocean_traits=[str(x) for x in obj.get("relevant_ocean_traits", [])],
            picked_emotion_hint=str(obj.get("picked_emotion_hint", "")),
            mental_state_hint=str(obj.get("mental_state_hint", "")),
            mental_factor_hint=(int(obj["mental_factor_hint"]) if obj.get("mental_factor_hint") not in (None, "") else None),
            reason=str(obj.get("reason", "")),
            confidence=float(obj.get("confidence") or 0.5),
            extracted_intent=str(obj.get("extracted_intent", "")),
        )
    except Exception as exc:
        return ActionClassification(
            action_key=fallback,
            confidence=0.5,
            reason="llm classifier failed; fallback",
            error=f"{type(exc).__name__}: {exc}",
        )



def build_cultural_system_prompt(state: dict[str, Any]) -> str:
    """System prompt from the LangGraph extension + deterministic paper state."""

    culture = state.get("cultural_dimensions", {})
    ocean = state.get("ocean_personality", {})
    culture_name = state.get("culture_name", "Unknown")
    npc_name = state.get("npc_name", state.get("npc_id", "NPC"))
    mental_state = state.get("current_mental_state", "Neutral")
    emotion = state.get("current_emotion", "Neutral")
    tlvl = float(state.get("tLvl", 0.5))
    plvl = float(state.get("pLvl", 0.1))
    language = state.get("language", "pt-BR")

    action_key = state.get("action_key", state.get("picked_action_key", ""))
    paper_action = state.get("paper_action", "")
    cd_key = state.get("cd_key", "")
    cd_value = state.get("cd_value", "")
    cf = state.get("cf", "")
    picked_emotion = state.get("picked_emotion", "")
    ee = state.get("event_emotion_vector", [])
    ce = state.get("emotion_vector", state.get("new_emotion_vector", []))
    mental_factor = state.get("mental_factor", "")
    prev_trust = state.get("prev_trust", "")
    new_trust = state.get("new_trust", tlvl)

    return f"""
You are an NPC named {npc_name} belonging to the {culture_name} culture.
Cultural Dimensions: {json.dumps(culture, ensure_ascii=False)}
OCEAN Personality: {json.dumps(ocean, ensure_ascii=False)}

PAPER STATE ALREADY COMPUTED BY DETERMINISTIC MATH (do not change it):
action_key={action_key}; paper_action={paper_action}
CD key={cd_key}; CD={cd_value}; CF={cf}  (CF=sqrt(CD*(1-R)))
picked_emotion={picked_emotion}; event_emotion_vector={ee}; current_emotion_vector(CE)={ce}
current_emotion={emotion}; current_mental_state={mental_state}; mentalFactor={mental_factor}
prev_trust={prev_trust}; new_trust={new_trust}; pLvl={plvl}; tLvl={tlvl:.2f}
Eq1 tLvl_t+1=clamp(tLvl_t+pLvl*mentalFactor,0,1); Eq3/4 already applied.

INSTRUCTIONS:
1. Respond in-character to the player's action/dialogue. Use language: {language}.
2. Tone must reflect politeness ({culture.get('politeness', 0.5)}) and dignity ({culture.get('dignity', 0.5)}).
3. If tLvl < 0.3, act hostile or guarded. If tLvl > 0.7, act warm and cooperative, BUT if action_key is steal*/threaten/shoot/harm, do not act friendly. A threat like "passar todo o seu ouro" is not a gift.
4. If action_key=steal_item/steal_money, react to theft; if threaten/shoot/is attacking, react to violence. Use current_mental_state, not the literal word `ouro`.
5. Output your verbal response AND physical posture. Return ONLY JSON with keys response, posture. 1-2 sentences; posture short in square brackets, e.g. "[Recua com desconfiança]".
6. Do not change tLvl, CF, CE, mentalFactor, or emotion. Math engine already updated them. Do not say you calculate tLvl.
""".strip()



def generate_dialogue(llm: Any, state: dict[str, Any], player_text: str) -> NPCDialogue:
    """DialogueGenerator node implementation."""

    if llm is None:
        return fallback_dialogue(state, player_text)

    system = build_cultural_system_prompt(state)
    history = state.get("messages", [])[-8:]
    history_text = "\n".join(
        f"{m.get('role', m.get('speaker', 'unknown'))}: {m.get('content', m.get('text', ''))}"
        for m in history
    )
    human = f"Conversation so far:\n{history_text}\n\nPlayer action/dialogue: {player_text}"
    try:
        raw = _invoke(llm, [SystemMessage(content=system), HumanMessage(content=human)])  # type: ignore[misc]
        obj = parse_json_object(raw)
        if obj:
            response = str(obj.get("response", obj.get("npc_response", ""))).strip()
            posture = str(obj.get("posture", "")).strip()
            if response:
                return NPCDialogue(response=response, posture=posture or "[Mantém postura equilibrada.]", source="llm")
        # If model returned plain text, still use it but add no fake posture.
        if raw.strip():
            return NPCDialogue(response=raw.strip(), posture="[Mantém postura equilibrada.]", source="llm")
    except Exception as exc:
        fallback = fallback_dialogue(state, player_text)
        return fallback.model_copy(update={"source": "fallback", "error": f"{type(exc).__name__}: {exc}"})
    return fallback_dialogue(state, player_text)


def fallback_dialogue(state: dict[str, Any], player_text: str) -> NPCDialogue:
    """Deterministic fallback so research tests don't require network."""

    mental = state.get("current_mental_state", "Neutral")
    emotion = state.get("current_emotion", "Neutral")
    action_key = state.get("action_key", state.get("picked_action_key", ""))
    tlvl = float(state.get("tLvl", 0.5))
    culture = state.get("culture_name", "cultura")
    name = state.get("npc_name", "NPC")

    if action_key in {"steal", "steal_item", "steal_money"}:
        return NPCDialogue(
            response="Roubar não é uma troca justa. Não vou te entregar nada; reconsidere isso.",
            posture="[Recua, olhando desconfiado, mãos longe de bolsa e objetos.]",
            source="fallback",
        )
    if action_key in {"threaten", "shoot", "harm"}:
        return NPCDialogue(
            response="Ameaças e violência não são aceitáveis. Afaste-se agora.",
            posture="[Recua em alerta, postura defensiva, sem sorrir.]",
            source="fallback",
        )
    if action_key == "impolite_talk":
        return NPCDialogue(
            response="Falar assim não me trata bem. Prefiro pausar esta conversa.",
            posture="[Vira o rosto levemente, expressão fria.]",
            source="fallback",
        )

    if mental in ("Trust", "Joy"):
        return NPCDialogue(
            response=f"Compreendo sua abordagem. Como membro da cultura {culture}, valorizo o respeito. (tLvl={tlvl:.2f})",
            posture="[Abre um sorriso sereno e reduz a guarda.]",
            source="fallback",
        )
    if mental == "Anger":
        return NPCDialogue(
            response=f"Sua conduta despertou {emotion.lower()}. Mantenha distância se quiser evitar hostilidade.",
            posture="[Tensiona os ombros e dá um passo defensivo.]",
            source="fallback",
        )
    if mental == "Fear":
        return NPCDialogue(
            response="Fique longe! Essa atitude não é confiável.",
            posture="[Recua dois passos buscando rota de fuga.]",
            source="fallback",
        )
    if mental in ("Disgust", "Sadness"):
        return NPCDialogue(
            response="Esse comportamento gera desagrado. Precisarei de gestos genuínos.",
            posture="[Desvia o olhar e recua meio passo.]",
            source="fallback",
        )
    if mental == "Surprise":
        return NPCDialogue(
            response="Não esperava essa aproximação. Preciso observar melhor.",
            posture="[Ergue as sobrancelhas e ajusta a postura.]",
            source="fallback",
        )
    if mental == "Anticipation":
        return NPCDialogue(
            response="Estou atento às suas intenções. Cada passo testa os limites da nossa cultura.",
            posture="[Permanece em guarda monitorando seus movimentos.]",
            source="fallback",
        )
    return NPCDialogue(
        response=f"{name} ouve você e avalia o contexto cultural.",
        posture="[Mantém postura equilibrada observando seus movimentos.]",
        source="fallback",
    )


def generate_scenarios(
    llm: Any,
    *,
    n: int = 10,
    culture_names: list[str] | None = None,
    seed: str = "research",
) -> list[dict[str, Any]]:
    """Use LLM to generate varied user responses + NPC states for testing."""

    if llm is None:
        return _fallback_scenarios(n)

    system = (
        "Generate test scenarios for a cultural NPC simulator. Return ONLY a JSON array. "
        "Each item has: npc_name, culture_name, player_action, cultural_dimensions, ocean_personality, "
        "tLvl, pLvl, proxemic_zone, action_key. cultural_dimensions has time,wealth,dignity,politeness,"
        "collectivism,rationality in [0,1]. ocean has O,C,E,A,N in [0,1]. "
        f"Use varied natural-language player_action inputs, including politeness, rudeness, threats, theft, gifts, ambiguity. Seed: {seed}."
    )
    human = f"Generate {n} scenarios. Cultures: {culture_names or ['Humanos', 'Roligats', 'Atropolitanos', 'Magmorfos']}."
    try:
        raw = _invoke(llm, [SystemMessage(content=system), HumanMessage(content=human)])  # type: ignore[misc]
        cleaned = strip_code_fences(raw)
        obj = json.loads(cleaned)
        if isinstance(obj, dict) and "scenarios" in obj:
            obj = obj["scenarios"]
        if isinstance(obj, list):
            return [s for s in obj if isinstance(s, dict)][:n]
    except Exception:
        pass
    return _fallback_scenarios(n)


def _fallback_scenarios(n: int) -> list[dict[str, Any]]:
    base = [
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
    ]
    out = []
    for i in range(n):
        item = dict(base[i % len(base)])
        item["npc_name"] = f"{item['npc_name']} {i + 1}"
        out.append(item)
    return out
