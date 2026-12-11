"""FastAPI local server + static web testbed."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .graph import NPCGraph
from .llm import make_llm
from .models import InteractionRequest, InteractionResponse
from .tavern_api import mount_tavern

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = PROJECT_ROOT / "web"


def create_app(llm: Any | None = None, *, use_llm: bool | None = None) -> FastAPI:
    app = FastAPI(title="Cultural NPC LangGraph Testbed", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if llm is None:
        provider = os.environ.get("NPC_LLM_PROVIDER", "auto").strip().lower()
        want_llm = (
            provider in {"opencode", "opencode-cli", "auto", "chain"}
            or bool(os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY"))
            if use_llm is None
            else use_llm
        )
        if want_llm:
            try:
                llm = make_llm()
                llm_error = None
            except Exception as exc:
                llm = None
                llm_error = f"{type(exc).__name__}: {exc}"
        else:
            llm_error = "No GOOGLE_API_KEY or GEMINI_API_KEY in server environment"

    graph = NPCGraph(llm=llm)
    app.state.npc_graph = graph
    app.state.llm_error = llm_error if llm is None else None

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "llm_enabled": app.state.npc_graph.llm is not None,
            "llm_error": app.state.llm_error,
            "llm_provider": os.environ.get("NPC_LLM_PROVIDER", "auto"),
            "model": (
                " -> ".join(
                    [n.strip() for n in os.environ.get(
                        "NPC_GEMINI_MODELS",
                        "gemini-2.5-flash-lite,gemini-3.5-flash-lite,"
                        "gemini-3-flash-preview,gemini-3.8-flash,gemini-flash-lite-latest",
                    ).split(",") if n.strip()]
                    + [os.environ.get("OPENCODE_MODEL", "opencode/seaglass-alpha-free")]
                )
                if os.environ.get("NPC_LLM_PROVIDER", "auto").strip().lower() in {"auto", "chain"}
                else (
                    os.environ.get("OPENCODE_MODEL", "opencode/seaglass-alpha-free")
                    if os.environ.get("NPC_LLM_PROVIDER", "").lower() in {"opencode", "opencode-cli"}
                    else os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
                )
            ),
        }

    @app.post("/interact", response_model=InteractionResponse)
    def interact_with_npc(req: InteractionRequest) -> InteractionResponse:
        g: NPCGraph = app.state.npc_graph
        culture = req.resolved_cultural_dimensions().model_dump()
        state = {
            "npc_id": req.npc_id,
            "npc_name": req.npc_name,
            "culture_name": req.culture_name,
            "player_action": req.player_action,
            "cultural_dimensions": culture,
            "ocean_personality": req.ocean_personality.model_dump(),
            "tLvl": req.tLvl,
            "pLvl": req.pLvl,
            "current_emotion": req.current_emotion,
            "current_mental_state": req.current_mental_state,
            "emotion_vector": req.emotion_vector,
            "proxemic_zone": req.proxemic_zone,
            "action_key": req.action_key or "",
            "messages": req.messages,
            "language": req.language,
            "use_llm_classifier": req.use_llm_classifier,
            "use_llm_dialogue": req.use_llm_dialogue,
            "trace": [],
        }
        result = g.run(state, thread_id=req.thread_id or "default")

        new_tlvl = float(result.get("tLvl", req.tLvl))
        response = InteractionResponse(
            new_tLvl=new_tlvl,
            emotion=result.get("current_emotion", "Neutral"),
            cultural_factor=float(result.get("cf", 0.0)),
            npc_response=result.get("npc_response", ""),
            mental_state=result.get("current_mental_state", "Neutral"),
            posture=result.get("npc_posture", ""),
            dominant_emotion=result.get("dominant_emotion", result.get("current_emotion", "Neutral")),
            picked_emotion=result.get("picked_emotion", "Neutral"),
            action_key=result.get("action_key", result.get("picked_action_key", "polite_talk")),
            cd_key=result.get("cd_key", ""),
            cd_value=float(result.get("cd_value", 0.0)),
            prev_trust=float(result.get("prev_trust", req.tLvl)),
            pLvl=req.pLvl,
            mental_factor=int(result.get("mental_factor", 0)),
            event_emotion_vector=result.get("event_emotion_vector", [0, 0, 0, 0]),
            new_emotion_vector=result.get("new_emotion_vector", result.get("emotion_vector", [0, 0, 0, 0])),
            dialogue_source=result.get("dialogue_source", "deterministic_fallback"),
            dialogue_error=result.get("dialogue_error"),
            classifier_error=result.get("classifier_error") or _classifier_error(result),
            thread_id=req.thread_id or "default",
            trace=result.get("trace", []),
            state=result,
        )
        return response

    mount_tavern(app, PROJECT_ROOT)

    if WEB_DIR.exists():
        app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

    return app


app = create_app()



def _classifier_error(result: dict[str, Any]) -> str | None:
    for item in result.get("trace", []):
        if item.get("node") == "action_evaluator":
            return item.get("error") or None
    return None
