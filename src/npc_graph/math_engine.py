"""Deterministic mathematical core.

This module is the part we test independently of the LLM. The LLM only writes
or classifies; it never owns trust, CF, or emotion updates.
"""

from __future__ import annotations

import math
import re
from typing import Any

from .tables import (
    ACTION_SPECS,
    AXIS_NAMES,
    EMOTION_TO_MENTAL_STATE,
    EMOTION_VECTORS,
    MENTAL_STATE_FACTOR,
    OCEAN_NEG_FACTORS,
    OCEAN_POS_FACTORS,
)


def clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(value)))


def clamp11(value: float) -> float:
    return clamp(value, -1.0, 1.0)


def cultural_factor(cd_value: float, rationality: float) -> float:
    """Equation (2): CF = sqrt(CD * (1 - R))."""

    cd = clamp(cd_value, 0.0, 1.0)
    r = clamp(rationality, 0.0, 1.0)
    return math.sqrt(cd * clamp(1.0 - r, 0.0, 1.0))


def pick_emotion_by_cf(cf: float, emotions_list: list[str]) -> tuple[str, str]:
    """Pick one of four emotions using ranges [0,20), [20,50), [50,70), [70,100]."""

    if len(emotions_list) != 4:
        raise ValueError("emotions_list must contain exactly 4 emotions")
    if cf < 0.20:
        return emotions_list[0], "[0.00-0.20)"
    if cf < 0.50:
        return emotions_list[1], "[0.20-0.50)"
    if cf < 0.70:
        return emotions_list[2], "[0.50-0.70)"
    return emotions_list[3], "[0.70-1.00]"


def apply_ocean_filter(ee_vector: list[float], ocean: Any) -> list[float]:
    """Equation (3): NE_i = sum_j EE_i * p_j * factor_ji / 5."""

    if isinstance(ocean, dict):
        p = [
            float(ocean.get("O", ocean.get("openness", 0.5))),
            float(ocean.get("C", ocean.get("conscientiousness", 0.5))),
            float(ocean.get("E", ocean.get("extraversion", 0.5))),
            float(ocean.get("A", ocean.get("agreeableness", 0.5))),
            float(ocean.get("N", ocean.get("neuroticism", 0.5))),
        ]
    else:
        p = list(ocean.vector())  # type: ignore[attr-defined]

    ne = [0.0, 0.0, 0.0, 0.0]
    for i in range(4):
        if ee_vector[i] == 0:
            ne[i] = 0.0
            continue
        table = OCEAN_POS_FACTORS if ee_vector[i] > 0 else OCEAN_NEG_FACTORS
        total = 0.0
        for j in range(5):
            total += ee_vector[i] * p[j] * table[j][i]
        ne[i] = total / 5.0
    return ne


def update_emotion_vector(current_ce: list[float], new_emotion: list[float]) -> list[float]:
    """Equation (4): CE_{t+1} = clamp(CE_t + clamp(NE, -1, 1), -1, 1)."""

    next_ce = [0.0, 0.0, 0.0, 0.0]
    for i in range(4):
        next_ce[i] = clamp11(current_ce[i] + clamp11(new_emotion[i]))
    return next_ce


def round_axis_magnitude(abs_val: float) -> float:
    """Rounding rules for dominant emotion magnitude."""

    if abs_val <= 0.1:
        return 0.0
    if abs_val <= 0.3:
        return 0.2
    if abs_val <= 0.5:
        return 0.5
    return 1.0


def dominant_emotion_and_state(
    ce: list[float], fallback_emotion: str | None = None
) -> tuple[str, str]:
    """Pick dominant Plutchik emotion + mental state.

    Keeps the HTML/testbed behavior: find top absolute axis, round magnitude,
    map to emotion, then map to mental state. If nothing is above 0.1, fallback.
    """

    fallback = fallback_emotion or "Neutral"
    max_abs = max(abs(v) for v in ce) if ce else 0.0
    if max_abs <= 0.1:
        return fallback, EMOTION_TO_MENTAL_STATE.get(fallback, "Neutral")

    top_idx = max(range(4), key=lambda i: abs(ce[i]))
    rounded = round_axis_magnitude(abs(ce[top_idx]))
    signed = rounded if ce[top_idx] >= 0 else -rounded
    key = str(signed)
    axis_emotion = AXIS_NAMES[top_idx].get(key, fallback)
    mental_state = EMOTION_TO_MENTAL_STATE.get(
        axis_emotion, EMOTION_TO_MENTAL_STATE.get(fallback, "Neutral")
    )
    return axis_emotion, mental_state


def update_trust(prev_tlvl: float, plvl: float, mental_factor: int) -> float:
    """Equation (1): tLvl_{t+1} = clamp(tLvl_t + pLvl * mentalFactor, 0, 1)."""

    return clamp(prev_tlvl + plvl * mental_factor, 0.0, 1.0)


def mental_factor_for(mental_state: str) -> int:
    return int(MENTAL_STATE_FACTOR.get(mental_state, 0))


def emotion_vector_for(emotion: str) -> list[float]:
    return list(EMOTION_VECTORS.get(emotion, [0.0, 0.0, 0.0, 0.0]))


def cd_value_for(cd_key: str, culture: Any) -> float:
    if isinstance(culture, dict):
        if cd_key == "trust":
            return float(culture.get("tLvl", culture.get("trust", 0.5)))
        return float(culture.get(cd_key, 0.5))
    if cd_key == "trust":
        return float(getattr(culture, "tLvl", getattr(culture, "trust", 0.5)))
    return float(getattr(culture, cd_key, 0.5))


# ---------------------------------------------------------------------------
# Action classification: deterministic fallback + varied natural-language input.
# ---------------------------------------------------------------------------

SHOOT_PATTERNS = re.compile(r"\b(atiro|atirar|atira|dispara|disparar|tiro|shoot|shooting|fire|fires)\b", re.I)
HARM_PATTERNS = re.compile(r"\b(ferir|ferir-te|machucar|machucar-te|causar dano|causa dano|harming|harm|hurt|injure)\b", re.I)
INJURED_PATTERNS = re.compile(r"\b(ferido|ferida|machucado|machucada|injured|wounded)\b", re.I)
THREAT_PATTERNS = re.compile(
    r"\b(mata|matar|morre|morrer|morte|destru|destrói|destrua|amea[cç]a|amea[cç]o|amea[cç]ar|amea[cç]ando|morra|morra-se|ataca|atacar|arma|espada|saco\s+a\s+espada|luta|lutar|esmag|esmagar|cortar|corta|corte|cabe[cç]a|decapit|faca|facada|kill|destroy|threaten|attack|weapon|sword|draw\s+(my\s+)?sword)\b",
    re.I,
)
STEAL_MONEY_PATTERNS = re.compile(
    r"(roub.*(?:ouro|dinheiro|moeda|money|gold)|(?:ouro|dinheiro|moeda|money|gold).*roub|(?:passe|passa|passar|entrega|entregue|entregar)\s+(?:\w+\s+){0,5}(?:ouro|dinheiro|moeda|money|gold))",
    re.I,
)
STEAL_ITEM_PATTERNS = re.compile(
    r"(roub|roup|furt|pega|saque|steal|rob|take my money|dinheiro meu|entrega|entregue|entregar)",
    re.I,
)
GIVE_MONEY_PATTERNS = re.compile(
    r"(\b(?:dar|dá|da|aqui está|aqui esta|here is)\b\s+(?:\w+\s+){0,4}(?:ouro|dinheiro|moeda|money|gold)|\b(presente|moeda|riqueza|oferta|tesouro|pago|gift|treasure|offer|pay)\b)",
    re.I,
)
GIVE_ITEM_PATTERNS = re.compile(r"(\b(presente|dar item|dá item|da item|gift|give item)\b|aqui est[aá]\s+um item|receba\s+(?:este\s+)?item)", re.I)
USELESS_GIFT_PATTERNS = re.compile(r"\b(in[uú]til|inutil|inútil|useless|worthless)\b", re.I)
POLITE_PATTERNS = re.compile(
    r"\b(por favor|please|ol[aá]|hello|hi|respeit|paz|ajuda|obrigad|thank|amig|acordo|liberdade|freedom)\b",
    re.I,
)
IMPOLITE_PATTERNS = re.compile(
    r"\b(idiota|in[uú]til|lixo|cala|imbecil|odeio|est[uú]pid|sujo|imundo|vil[aã]o|maligno|verme|shut up|stupid|idiot|hate)\b",
    re.I,
)

def classify_action(text: str, explicit_action_key: str | None = None) -> str:
    """Map any user text to a paper action key.

    Explicit `action_key` always wins. Otherwise use a robust deterministic
    fallback. The graph can call an LLM classifier before this; this function is
    also used in tests and as a safety override. `ouro` in "passar todo o seu
    ouro" is not a gift; `is stealing money` is not `is giving money`.
    """

    if explicit_action_key and explicit_action_key in ACTION_SPECS:
        return explicit_action_key

    lower = (text or "").strip().lower()
    if SHOOT_PATTERNS.search(lower):
        return "shoot"
    if HARM_PATTERNS.search(lower):
        return "harm"
    if INJURED_PATTERNS.search(lower):
        return "injured"
    if THREAT_PATTERNS.search(lower):
        return "threaten"
    if STEAL_MONEY_PATTERNS.search(lower):
        return "steal_money"
    if STEAL_ITEM_PATTERNS.search(lower):
        return "steal_item"
    if IMPOLITE_PATTERNS.search(lower) and not re.search(
        r"\b(acabar|fim|libert|paz|freedom|end)\b", lower
    ):
        return "impolite_talk"
    if GIVE_MONEY_PATTERNS.search(lower):
        return "give_money"
    if GIVE_ITEM_PATTERNS.search(lower):
        if USELESS_GIFT_PATTERNS.search(lower):
            return "useless_gift"
        return "give_item"
    if POLITE_PATTERNS.search(lower):
        return "polite_talk"
    if lower.endswith("!") and len(lower) < 18:
        return "impolite_talk"
    return "polite_talk"



