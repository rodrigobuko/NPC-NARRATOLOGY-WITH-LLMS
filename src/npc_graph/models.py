from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

ProxemicZone = Literal["public", "social", "personal", "intimate"]


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


class CulturalDimensions(BaseModel):
    """Six normalized cultural dimensions from Bicalho-Feijó-Baffa (2020)."""

    time: float = Field(0.5, ge=0.0, le=1.0)
    wealth: float = Field(0.5, ge=0.0, le=1.0)
    dignity: float = Field(0.5, ge=0.0, le=1.0)
    politeness: float = Field(0.5, ge=0.0, le=1.0)
    collectivism: float = Field(0.5, ge=0.0, le=1.0)
    rationality: float = Field(0.5, ge=0.0, le=1.0)

    @field_validator("*", mode="before")
    @classmethod
    def coerce_number(cls, value: Any) -> Any:
        if value is None:
            return 0.5
        return value


class OCEANPersonality(BaseModel):
    """Big Five / OCEAN personality, normalized to [0, 1]."""

    O: float = Field(0.5, ge=0.0, le=1.0)
    C: float = Field(0.5, ge=0.0, le=1.0)
    E: float = Field(0.5, ge=0.0, le=1.0)
    A: float = Field(0.5, ge=0.0, le=1.0)
    N: float = Field(0.5, ge=0.0, le=1.0)

    def vector(self) -> list[float]:
        return [self.O, self.C, self.E, self.A, self.N]


class InteractionRequest(BaseModel):
    """Request accepted by POST /interact.

    Keeps compatibility with the original FastAPI example while adding the
    fields required by the full paper model.
    """

    npc_name: str = "NPC"
    culture_name: str = "Unknown"
    player_action: str

    # Original simplified API fields. If cultural_dimensions is provided it wins.
    politeness: float | None = Field(None, ge=0.0, le=1.0)
    dignity: float | None = Field(None, ge=0.0, le=1.0)
    wealth: float | None = Field(None, ge=0.0, le=1.0)
    rationality: float | None = Field(None, ge=0.0, le=1.0)

    # Full paper model.
    npc_id: str = "npc"
    cultural_dimensions: CulturalDimensions | None = None
    ocean_personality: OCEANPersonality = Field(default_factory=OCEANPersonality)
    tLvl: float = Field(0.5, ge=0.0, le=1.0)
    pLvl: float = Field(0.1, ge=0.0, le=1.0)
    current_emotion: str = "Neutral"
    current_mental_state: str = "Neutral"
    emotion_vector: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0])
    proxemic_zone: ProxemicZone = "social"
    action_key: str | None = None
    messages: list[dict[str, Any]] = Field(default_factory=list)

    # LangGraph stateful execution.
    thread_id: str = "default"
    use_llm_classifier: bool = True
    use_llm_dialogue: bool = True
    language: str = "pt-BR"

    @field_validator("emotion_vector")
    @classmethod
    def validate_emotion_vector(cls, value: list[float]) -> list[float]:
        if len(value) != 4:
            raise ValueError("emotion_vector must have exactly 4 values")
        return [max(-1.0, min(1.0, float(v))) for v in value]

    def resolved_cultural_dimensions(self) -> CulturalDimensions:
        if self.cultural_dimensions is not None:
            return self.cultural_dimensions
        return CulturalDimensions(
            politeness=self.politeness if self.politeness is not None else 0.5,
            dignity=self.dignity if self.dignity is not None else 0.5,
            wealth=self.wealth if self.wealth is not None else 0.5,
            rationality=self.rationality if self.rationality is not None else 0.5,
        )


class InteractionResponse(BaseModel):
    """Response returned by POST /interact."""

    # Original simplified API fields.
    new_tLvl: float
    emotion: str
    cultural_factor: float
    npc_response: str

    # Full paper model.
    mental_state: str
    posture: str
    dominant_emotion: str
    picked_emotion: str
    action_key: str
    cd_key: str
    cd_value: float
    prev_trust: float
    pLvl: float
    mental_factor: int
    event_emotion_vector: list[float]
    new_emotion_vector: list[float]
    dialogue_source: str
    dialogue_error: str | None = None
    classifier_error: str | None = None
    thread_id: str
    trace: list[dict[str, Any]]
    state: dict[str, Any]


# LangGraph state. `total=False` keeps partial updates easy.
class NPCState(dict):
    """Typed-ish state dictionary used by the LangGraph nodes.

    We subclass dict instead of TypedDict so tests can inspect partial states.
    The graph itself uses `NPCStateSchema` from `graph.py`.
    """


__all__ = [
    "CulturalDimensions",
    "InteractionRequest",
    "InteractionResponse",
    "NPCState",
    "OCEANPersonality",
    "ProxemicZone",
    "clamp01",
]
