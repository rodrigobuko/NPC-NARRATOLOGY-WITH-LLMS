"""Serve the same quest with compiled or live dialogue."""

import json
import os
import re
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .tavern import LORE_TOPICS, TREE_PATH, compile_tree, route, tavern_reply


class TavernTurn(BaseModel):
    node: str = Field(max_length=120)
    text: str = Field(min_length=1, max_length=240)
    intent: str | None = Field(default=None, max_length=24)
    local_model: bool = False
    mode: Literal["tree", "live"] = "tree"
    history: list[str] = Field(default_factory=list, max_length=10)


def live_dialogue(model, base_url, history, text, intent, target, edge, world):
    snapshot = {
        "confidence": round(target["trust"] * 100),
        "emotion": target["emotion"],
        "outcome": target["outcome"] or "continua",
    }
    identity = (
        "Você interpreta Marta em um RPG. O usuário interpreta o viajante. Responda apenas como Marta, "
        "em português, com uma ou duas frases naturais. Reaja ao assunto atual. Só mencione a missão "
        "quando a fala for sobre a missão. A confiança e a emoção afetam quanto Marta revela e como fala. "
        "Se o viajante disser que veio roubar, Marta recebe a ameaça: ela não é a pessoa que veio roubar. "
        "Respeite a biografia, a posse dos objetos e o acontecimento. JSON com a chave reply.\n"
        f"Biografia e mundo: {world}\n"
        f"Estado de Marta: {json.dumps(snapshot, ensure_ascii=False)}. Assunto: {intent}.\n"
        f"Acontecimento decidido: {edge['narrative']}"
    )
    if intent == "família":
        identity += "\nConte sobre os pais como filha deles. Comece com «Minha mãe era Inês»."
    elif intent == "ameaca":
        identity += "\nResponda firmemente à pessoa que ameaçou você. Peça que recue ou diga que não permitirá a ameaça."
    schema = {
        "type": "object", "properties": {"reply": {"type": "string"}},
        "required": ["reply"], "additionalProperties": False,
    }
    recent = history[-5:]
    if len(recent) % 2 == 0:
        recent = recent[1:]
    messages = [{"role": "system", "content": identity}]
    messages.extend({"role": "assistant" if index % 2 == 0 else "user", "content": line[:400]}
                    for index, line in enumerate(recent))
    messages.append({"role": "user", "content": text})
    started = perf_counter()
    try:
        if base_url:
            response = httpx.post(
                f"{base_url}/v1/chat/completions",
                json={"model": model, "messages": messages, "temperature": 0.2, "max_tokens": 64,
                      "response_format": {"type": "json_schema", "json_schema": {
                          "name": "tavern_reply", "strict": True, "schema": schema}}},
                timeout=55, trust_env=False,
            )
        else:
            response = httpx.post(
                "http://127.0.0.1:11434/api/chat",
                json={"model": model, "stream": False, "messages": messages, "format": schema,
                      "options": {"temperature": 0.2, "num_predict": 64}},
                timeout=55, trust_env=False,
            )
        response.raise_for_status()
        payload = response.json()
        if base_url:
            message = payload["choices"][0]["message"]["content"]
            usage = payload.get("usage", {})
        else:
            message = payload["message"]["content"]
            usage = {"prompt_tokens": payload.get("prompt_eval_count"),
                     "completion_tokens": payload.get("eval_count")}
        reply = json.loads(message)["reply"]
        if not isinstance(reply, str) or not 0 < len(reply.strip()) <= 400:
            raise ValueError("Resposta fora do esquema")
        normalized = reply.casefold()
        if intent == "família" and not (
            ("minha mãe" in normalized or "meu pai" in normalized)
            and re.search(r"(mãe[^.!?]{0,38}inês|inês[^.!?]{0,38}mãe)", normalized)
            and re.search(r"(pai[^.!?]{0,38}gaspar|gaspar[^.!?]{0,38}pai)", normalized)
            and not re.search(r"(mãe (?:é|era) gaspar|pai (?:é|era) (?:inês|marta))", normalized)
        ):
            raise ValueError("Resposta incompatível com a biografia")
        if intent == "ameaca" and (
            re.search(r"(estou aqui para roubar|eu vim (?:para )?roubar|não estou aqui para roubar)", normalized)
            or not re.search(r"(recue|afaste|ameaç|permit|saia|pare|atreva|fique longe)", normalized)
        ):
            raise ValueError("Resposta incompatível com a postura defensiva de Marta")
        return {"reply": reply.strip(), "source": "llm_ao_vivo", "model": model,
                "usage": usage, "latency_ms": round((perf_counter() - started) * 1000)}
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return {"source": "fallback_arvore", "model": model,
                "latency_ms": round((perf_counter() - started) * 1000)}


def mount_tavern(app: FastAPI, project_root: Path) -> None:
    model = os.environ.get("NPC_TAVERN_OLLAMA_MODEL", "").strip()
    live_model = os.environ.get("NPC_TAVERN_LIVE_MODEL", model).strip()
    live_url = os.environ.get("NPC_TAVERN_LIVE_URL", "").rstrip("/")
    path = Path(os.environ.get("NPC_TAVERN_TREE", str(project_root / TREE_PATH)))
    lock = Lock()
    tree = None

    def corpus():
        nonlocal tree
        with lock:
            if tree is None:
                tree = json.loads(path.read_text(encoding="utf-8")) if path.exists() else compile_tree()
        return tree

    def describe(node_id):
        node = corpus()["nodes"].get(node_id)
        if node is None:
            raise HTTPException(404, "Ramo desconhecido. Reinicie a conversa.")
        return {
            "node": node_id,
            "choices": {key: edge["examples"][0] for key, edge in node["edges"].items()},
            "trust": node["state"]["tLvl"],
            "emotion": node["state"]["current_mental_state"],
            "emotion_vector": node["state"]["emotion_vector"],
            "outcome": node["outcome"],
            "bread": "presente" not in node_id.split("/"),
        }

    @app.get("/api/taverna")
    def start_tavern():
        tree = corpus()
        return {
            **describe(tree["root"]), "world": tree["world"], "reply": tree["intro"],
            "local_available": bool(model), "live_available": bool(live_model),
        }

    @app.post("/api/taverna")
    def play_tavern(turn: TavernTurn):
        if turn.mode == "live" and not live_model:
            raise HTTPException(503, "Configure um modelo local para a LLM ao vivo.")
        current = describe(turn.node)
        edges = corpus()["nodes"][turn.node]["edges"]
        if not edges:
            raise HTTPException(409, "Conversa encerrada.")
        if turn.intent is not None:
            if turn.intent not in edges or turn.text != edges[turn.intent]["examples"][0]:
                raise HTTPException(422, "Escolha indisponível.")
            intent, router = turn.intent, "escolha"
        else:
            intent, router = route(turn.text, edges, model if turn.local_model else "")
            topic, reply = tavern_reply(turn.text, turn.history, current["trust"], current["emotion"])
            if topic in LORE_TOPICS and intent != "ameaca":
                intent, router = None, "biografia"
        if intent is None:
            result = {**current, "router": router, "intent": None, "mode": turn.mode,
                      "reply": reply, "topic": topic, "source": "arvore_contextual"}
            if turn.mode == "live":
                result.update(live_dialogue(
                    live_model, live_url, turn.history, turn.text, topic, current,
                    {"narrative": "A conversa segue. Marta continua com a chave e nenhum objeto muda de mãos."},
                    corpus()["world"],
                ))
            return result
        edge = edges[intent]
        target = describe(edge["next"])
        result = {
            **target, "router": router, "intent": intent, "mode": turn.mode,
            **{key: edge[key] for key in ("action", "reply", "source", "posture", "cultural_factor", "narrative")},
        }
        if turn.mode == "live":
            result.update(live_dialogue(live_model, live_url, turn.history, turn.text, intent,
                                        target, edge, corpus()["world"]))
        return result
