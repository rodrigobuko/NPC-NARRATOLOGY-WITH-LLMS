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


class _SimpleResponse:
    """Minimal LangChain-like response used by `LLMFallback`."""

    def __init__(self, content: str) -> None:
        self.content = content


class LLMFallback:
    """Try each provider in order; use the next one on any provider error.

    This prevents a single quota/rate-limit error from dropping every turn to
    the deterministic fallback. It exposes the same `.invoke(messages)` shape
    as a LangChain chat model, so the graph needs no special handling.
    """

    def __init__(self, models: list[Any]) -> None:
        self.models = [m for m in models if m is not None]

    def invoke(self, messages: list[Any]) -> _SimpleResponse:
        errors: list[str] = []
        for m in self.models:
            try:
                resp = m.invoke(messages)
                return _SimpleResponse(content_to_text(getattr(resp, "content", resp)))
            except Exception as exc:  # try next provider
                errors.append(f"{type(m).__name__}: {type(exc).__name__}: {exc}")
        raise RuntimeError("all LLM providers failed: " + " | ".join(errors))


def _make_single_llm(
    provider: str,
    *,
    model: str | None,
    temperature: float,
    api_key: str | None,
) -> Any:
    """Build one concrete provider (google or opencode)."""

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

    model_name = model or os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
    return ChatGoogleGenerativeAI(
        model=model_name,
        temperature=temperature,
        google_api_key=key,
        timeout=30,
        max_retries=2,
    )


def make_llm(
    *,
    model: str | None = None,
    temperature: float = 0.7,
    api_key: str | None = None,
) -> Any:
    """Create an LLM (or a Gemini -> OpenCode fallback chain).

    `NPC_LLM_PROVIDER=auto` (default) builds a chain: try the keyed Gemini
    provider first, then OpenCode's free CLI. If one provider is rate-limited
    or out of quota, the other takes over instead of failing the turn.
    """

    provider = os.environ.get("NPC_LLM_PROVIDER", "auto").strip().lower()

    if provider in {"auto", "chain"}:
        models: list[Any] = []
        if model and model.startswith("opencode/"):
            candidates = [("opencode", model)]
        elif model:
            candidates = [("google", model), ("opencode", None)]
        else:
            # Each Gemini model has its own free-tier daily quota. Rotating
            # through them multiplies the number of LLM replies before a
            # deterministic fallback is ever needed.
            names = [
                n.strip()
                for n in os.environ.get(
                    "NPC_GEMINI_MODELS",
                    "gemini-2.5-flash-lite,gemini-3.5-flash-lite,"
                    "gemini-3-flash-preview,gemini-3.8-flash,gemini-flash-lite-latest",
                ).split(",")
                if n.strip()
            ]
            candidates = [("google", n) for n in names] + [("opencode", None)]
        for candidate, model_name in candidates:
            try:
                models.append(
                    _make_single_llm(
                        candidate, model=model_name, temperature=temperature, api_key=api_key
                    )
                )
            except Exception:
                continue
        if not models:
            raise RuntimeError(
                "No LLM provider available. Set GEMINI_API_KEY or use "
                "NPC_LLM_PROVIDER=opencode with the OpenCode CLI installed."
            )
        return models[0] if len(models) == 1 else LLMFallback(models)

    return _make_single_llm(provider, model=model, temperature=temperature, api_key=api_key)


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


def safe_float(value: Any, default: float | None = None) -> float | None:
    """Coerce LLM output to float, accepting common qualitative words."""

    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        words = {
            "low": 0.2, "baixo": 0.2, "medium": 0.5, "médio": 0.5, "medio": 0.5,
            "high": 0.8, "alto": 0.8, "positive": 1.0, "positivo": 1.0,
            "negative": 0.0, "negativo": 0.0,
        }
        return words.get(str(value).strip().lower(), default)


def safe_int(value: Any, default: int | None = None) -> int | None:
    """Coerce LLM output to int, accepting e.g. 'Positive'/'negative'."""

    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        text = str(value).strip().lower()
        if text.startswith(("pos", "posit")):
            return 1
        if text.startswith(("neg", "negat")):
            return -1
        if text.startswith(("neu", "zero")):
            return 0
        return default


def safe_str_list(value: Any) -> list[str]:
    """Coerce LLM output to a list of strings (None -> [])."""

    if not value:
        return []
    if isinstance(value, (list, tuple)):
        return [str(x) for x in value]
    return [str(value)]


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


_CLASSIFICATION_CACHE: dict[tuple[str, str | None], "ActionClassification"] = {}


def classify_action_with_llm(
    llm: Any,
    player_text: str,
    *,
    fallback_action_key: str | None = None,
) -> ActionClassification:
    """Use LLM to understand varied user responses; fallback to regex.

    Identical inputs are cached in-process so repeated prompts do not spend
    extra provider quota on an identical classification.
    """

    cache_key = (player_text, fallback_action_key)
    cached = _CLASSIFICATION_CACHE.get(cache_key)
    if cached is not None:
        return cached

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
        result = ActionClassification(
            action_key=key,
            paper_action=str(obj.get("paper_action") or spec["paperAction"]),
            cd_key=str(obj.get("cd_key") or spec["cdKey"]),
            cd_value=safe_float(obj.get("cd_value")),
            proxemic_zone=str(obj.get("proxemic_zone") or ""),
            relevant_cultural_dimensions=safe_str_list(obj.get("relevant_cultural_dimensions")),
            relevant_ocean_traits=safe_str_list(obj.get("relevant_ocean_traits")),
            picked_emotion_hint=str(obj.get("picked_emotion_hint") or ""),
            mental_state_hint=str(obj.get("mental_state_hint") or ""),
            mental_factor_hint=safe_int(obj.get("mental_factor_hint")),
            reason=str(obj.get("reason") or ""),
            confidence=safe_float(obj.get("confidence"), 0.5) or 0.5,
            extracted_intent=str(obj.get("extracted_intent") or ""),
        )
        if result.error is None:
            _CLASSIFICATION_CACHE[cache_key] = result
        return result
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


_PT_EMOTIONS = {
    "Anger": "raiva", "Rage": "fúria", "Outrage": "indignação", "Fear": "medo",
    "Terror": "terror", "Disgust": "repulsa", "Loathing": "aversão",
    "Sadness": "tristeza", "Grief": "luto", "Shame": "vergonha",
    "Joy": "alegria", "Trust": "confiança", "Surprise": "surpresa",
    "Anticipation": "antecipação", "Distraction": "distração",
    "Serenity": "serenidade", "Pride": "orgulho", "Disapproval": "desaprovação",
}


def _pt_emotion(emotion: str) -> str:
    return _PT_EMOTIONS.get(emotion, emotion.lower() if emotion else "desconfiança")


def _fallback_tone(state: dict[str, Any]) -> str:
    """Short cultural/OCEAN flavor phrase used by personalized fallbacks."""

    dims = state.get("cultural_dimensions", {}) or {}
    ocean = state.get("ocean_personality", {}) or {}
    bits: list[str] = []
    pol = float(dims.get("politeness", 0.5))
    dig = float(dims.get("dignity", 0.5))
    col = float(dims.get("collectivism", 0.5))
    rat = float(dims.get("rationality", 0.5))
    agree = float(ocean.get("A", 0.5))
    neuro = float(ocean.get("N", 0.5))
    if pol >= 0.65:
        bits.append("valorizo a cortesia")
    elif pol <= 0.3:
        bits.append("prefiro franqueza sem rodeios")
    if dig >= 0.65:
        bits.append("não abro mão da minha honra")
    if col >= 0.7:
        bits.append("penso primeiro no meu povo")
    if rat >= 0.7:
        bits.append("peso cada palavra")
    if neuro >= 0.7:
        bits.append("desconfio por instinto")
    elif agree >= 0.7:
        bits.append("tendo ao diálogo")
    return ", ".join(bits[:2]) if bits else "observo cada gesto seu"


def fallback_dialogue(state: dict[str, Any], player_text: str) -> NPCDialogue:
    """Action-specific, culturally flavored deterministic fallback (no network).

    This is used only when the LLM is unavailable. It still reacts to the paper
    action, current mental state and accumulated trust so a quota/rate-limit
    failure never produces a one-size-fits-all answer.
    """

    name = str(state.get("npc_name") or state.get("npc_id") or "NPC")
    culture = str(state.get("culture_name") or "cultura")
    action = str(state.get("action_key") or state.get("picked_action_key") or "")
    mental = str(state.get("current_mental_state") or "Neutral")
    emotion = str(state.get("current_emotion") or "Neutral")
    tlvl = float(state.get("tLvl", 0.5))
    tone = _fallback_tone(state)
    guarded = tlvl < 0.3
    warm = tlvl > 0.7

    def reply(text: str, posture: str) -> NPCDialogue:
        return NPCDialogue(response=text, posture=posture, source="fallback")

    if action in {"steal", "steal_item", "steal_money"}:
        if guarded:
            return reply(
                f"Você já gastou minha confiança. Não vou entregar nada — {tone}.",
                "[Endurece o olhar e protege o que é seu.]",
            )
        return reply(
            f"Roubar não é uma troca justa. Reconsidere antes que eu reaja — {tone}.",
            "[Recua, mãos longe dos pertences, seguindo cada movimento seu.]",
        )

    if action in {"threaten", "shoot", "harm"}:
        feeling = _pt_emotion(emotion) if emotion and emotion != "Neutral" else "desconfiança"
        if guarded:
            return reply(
                f"Você já passou dos limites. Não vou recuar outra vez — {tone}.",
                "[Endurece a postura, ombros tensos, sem desviar o olhar.]",
            )
        return reply(
            f"Sua ameaça despertou {feeling}. Afaste-se agora — {tone}.",
            "[Recua em alerta, postura defensiva, sem sorrir.]",
        )

    if action in {"proxemic_touch", "zone_intimate", "zone_personal"}:
        if warm and action == "proxemic_touch":
            return reply(
                f"Fico desconfortável com tanta proximidade, mas mantemos o respeito — {tone}.",
                "[Inclina-se levemente, sem invadir seu espaço.]",
            )
        return reply(
            f"Você entrou no meu espaço. Preciso de mais distância por enquanto — {tone}.",
            "[Dá um passo atrás e cruza os braços.]",
        )

    if action in {"give_money", "valuable_gift"}:
        if guarded:
            return reply(
                f"Um presente não apaga o que você fez antes — {tone}. Ainda preciso de provas.",
                "[Olha o presente sem pegá-lo, cauteloso.]",
            )
        return reply(
            f"Este gesto é generoso. Aceito como sinal de boa fé — {tone}.",
            "[Aceita o presente com as duas mãos e inclina a cabeça.]",
        )

    if action == "useless_gift":
        if float((state.get("cultural_dimensions", {}) or {}).get("wealth", 0.5)) >= 0.65:
            return reply(
                f"Isso não tem valor para mim — {tone}. Guarde para quem precise.",
                "[Empurra o objeto de volta com dois dedos, sem sorrir.]",
            )
        return reply(
            f"É um gesto simples, mas recebo a intenção — {tone}. Obrigado.",
            "[Pega o objeto com curiosidade e o examina de perto.]",
        )

    if action == "give_item":
        return reply(
            f"Obrigado pelo item. Vou avaliar o que isso significa entre nós — {tone}.",
            "[Recebe o objeto e o observa com atenção.]",
        )

    if action == "injured":
        if mental in ("Anger", "Disgust"):
            return reply(
                f"Você se feriu, mas isso não muda o que aconteceu — {tone}.",
                "[Mantém distância, sem oferecer ajuda.]",
            )
        return reply(
            f"Você está ferido. Vou ajudar, embora eu esteja {mental.lower()} — {tone}.",
            "[Aproxima-se com cuidado e estende a mão.]",
        )

    if action == "impolite_talk":
        if guarded:
            return reply(
                f"Não vou tolerar esse tom depois de tudo — {tone}.",
                "[Vira o rosto, expressão fechada.]",
            )
        return reply(
            f"Falar assim não me trata bem. Prefiro pausar — {tone}.",
            "[Vira o rosto levemente, expressão fria.]",
        )

    if action == "polite_talk":
        if guarded:
            return reply(
                f"Suas palavras são corteses, mas ainda desconfio — {tone}.",
                "[Assente de leve, sem baixar a guarda.]",
            )
        if warm or mental in ("Trust", "Joy"):
            return reply(
                f"Fico contente em conversar assim — {tone}. Diga-me o que precisa.",
                "[Abre um sorriso sereno e reduz a guarda.]",
            )
        return reply(
            f"Ouvi suas palavras com atenção — {tone}. Vamos continuar.",
            "[Inclina a cabeça, postura aberta mas atenta.]",
        )

    feeling = _pt_emotion(mental) if mental and mental != "Neutral" else "neutro"
    return reply(
        f"{name} avalia sua aproximação e sente {feeling} — {tone}.",
        "[Mantém postura equilibrada observando seus movimentos.]",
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
