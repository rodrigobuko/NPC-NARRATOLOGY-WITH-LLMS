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

from .semantic_router import classify_qwen
from .tavern import LORE_TOPICS, PENDING_STAY, QUEST_VERSION, TREE_PATH, compile_tree, route, tavern_reply, words


class TavernTurn(BaseModel):
    node: str = Field(max_length=120)
    text: str = Field(min_length=1, max_length=240)
    intent: str | None = Field(default=None, max_length=24)
    local_model: bool = False
    mode: Literal["tree", "qwen", "live"] = "tree"
    history: list[str] = Field(default_factory=list, max_length=10)


def live_dialogue(model, base_url, history, text, intent, target, edge, world):
    snapshot = {
        "confidence": round(target["trust"] * 100),
        "emotion": target["emotion"],
        "outcome": target["outcome"] or "continua",
    }
    identity = (
        "Fale como Marta, a dona reservada da taverna, em português coloquial. "
        "Responda primeiro ao que o forasteiro acabou de dizer. Se ele retomar algo, use o histórico. "
        "Varie a abertura e evite repetir cumprimentos, perguntas ou frases do histórico. "
        "Uma ou duas frases naturais. Só fale de hospedagem se fizer parte da conversa. "
        "A decisão abaixo é fixa. Não invente preço, moeda, parentes ou uma missão paralela. "
        "Devolva apenas JSON com o campo reply.\n"
        f"Biografia e mundo: {world}\n"
        f"Estado de Marta: {json.dumps(snapshot, ensure_ascii=False)}. Assunto: {intent}.\n"
        f"Acontecimento: {edge['narrative']}"
    )
    if intent == "família":
        identity += "\nVocê é filha de Inês e Gaspar. Responda sobre quem foi mencionado. Use somente lembranças que constam na biografia."
    elif intent == "ameaca":
        identity += "\nQuem fez a ameaça foi o viajante. Reaja com firmeza como a pessoa que recebeu a ameaça."
    elif intent == "tempestade":
        identity += "\nReaja à chuva ou à viagem que a pessoa relatou. Pode sugerir que ela se aqueça. Ninguém transfere comida, bebida ou dinheiro neste turno."
    schema = {
        "type": "object", "properties": {"reply": {"type": "string"}},
        "required": ["reply"], "additionalProperties": False,
    }
    recent = history[-9:]
    if len(recent) % 2 == 0:
        recent = recent[1:]
    messages = [{"role": "system", "content": identity}]
    messages.extend({"role": "assistant" if index % 2 == 0 else "user", "content": line[:400]}
                    for index, line in enumerate(recent))
    messages.append({"role": "user", "content": text})
    started = perf_counter()
    def sample(messages):
        sampling = {"temperature": 0.65, "top_p": 0.9}
        if base_url:
            response = httpx.post(
                f"{base_url}/v1/chat/completions",
                json={"model": model, "messages": messages, **sampling, "max_tokens": 96,
                      "frequency_penalty": 0.2,
                      "response_format": {"type": "json_schema", "json_schema": {
                          "name": "tavern_reply", "strict": True, "schema": schema}}},
                timeout=28, trust_env=False,
            )
        else:
            response = httpx.post(
                "http://127.0.0.1:11434/api/chat",
                json={"model": model, "stream": False, "messages": messages, "format": schema,
                      "options": {**sampling, "num_predict": 96, "repeat_penalty": 1.12}},
                timeout=28, trust_env=False,
            )
        response.raise_for_status()
        payload = response.json()
        if base_url:
            return payload["choices"][0]["message"]["content"], payload.get("usage", {})
        return payload["message"]["content"], {
            "prompt_tokens": payload.get("prompt_eval_count"),
            "completion_tokens": payload.get("eval_count"),
        }

    previous = {" ".join(re.findall(r"\w+", line.casefold())) for line in recent[::2]}
    previous_sentences = {
        normalized for line in recent[::2] for part in re.split(r"[.!?]+", line.casefold())
        if len((normalized := " ".join(re.findall(r"\w+", part))).split()) >= 4
    }
    requested = words(text)
    usage = {}
    problem = "modelo indisponível"
    for attempt in range(2):
        try:
            raw, sample_usage = sample(messages)
            for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                if isinstance(sample_usage.get(key), int):
                    usage[key] = usage.get(key, 0) + sample_usage[key]
            reply = json.loads(raw)["reply"]
            if not isinstance(reply, str) or not 0 < len(reply.strip()) <= 400:
                raise ValueError("formato da fala")
            normalized = reply.casefold()
            parts = [" ".join(re.findall(r"\w+", part)) for part in re.split(r"[.!?]+", normalized)]
            sentences = [part for part in parts if len(part.split()) >= 4]
            if (" ".join(re.findall(r"\w+", normalized)) in previous or set(sentences) & previous_sentences
                    or len(sentences) != len(set(sentences))):
                raise ValueError("repetição de uma fala anterior")
            if re.search(r"(não tenho acesso|sou um (?:modelo|assistente)|como uma? (?:ia|assistente)|meu objetivo é garantir)", normalized):
                raise ValueError("fala fora do papel de Marta")
            if re.search(r"\b(?:celeiro|chaves?|reais|euros|dólares)\b", normalized):
                raise ValueError("detalhe incompatível com a taverna")
            if intent == "bebida" and re.search(r"\b(?:custa|cobro|preço é)\b[^.!?]{0,36}\b(?:\d+|\w+ moedas)\b", normalized):
                raise ValueError("preço sem referência na história")
            if intent == "tempestade" and re.search(
                r"(?:aqui está|tome|vou (?:dar|trazer))[^.!?]{0,30}(?:pão|cerveja|sopa|moedas)", normalized
            ):
                raise ValueError("a conversa sobre a viagem não entrega um objeto")
            if intent == "família":
                if requested & {"pais", "familia"}:
                    expected = {"inês", "gaspar"}
                elif requested & {"mae", "ines", "ela"}:
                    expected = {"inês", "padeira", "forno"}
                else:
                    expected = {"gaspar", "carpinteiro", "balcão"}
                matches = {word for word in expected if word in normalized}
                required = 2 if requested & {"pais", "familia"} else 1
                if len(matches) < required or re.search(
                    r"(mãe (?:é|era) gaspar|pai (?:é|era) (?:inês|marta)|meu pai é marta)", normalized
                ):
                    raise ValueError("biografia incompatível")
            if intent == "ameaca" and (
                re.search(r"(estou aqui para roubar|eu vim (?:para )?roubar)", normalized)
                or not re.search(r"(recue|afaste|ameaç|permit|saia|pare|atreva|fique longe)", normalized)
            ):
                raise ValueError("papel de Marta incompatível")
            if target["outcome"] != "acolheu" and re.search(
                r"\b(?:pode|deixo você|vou deixar você) (?:dormir|pernoitar|passar a noite|ficar (?:aqui|esta noite))\b", normalized
            ):
                raise ValueError("hospedagem ainda não concedida")
            if intent == "pedido" and target["outcome"] is None and not re.search(
                r"(?:\?|ainda|talvez|preciso|antes|confia|conheç|conhec|decidi|decidir)", normalized
            ):
                raise ValueError("a resposta deve continuar a negociação")
            if target["outcome"] == "acolheu" and (
                not re.search(r"\b(?:pode (?:ficar|dormir|passar a noite)|durma aqui|passe a noite|esteira|fique até)\b", normalized)
                or re.search(r"\b(?:não pode|não deixo você|não vou deixar você) (?:ficar|dormir|pernoitar|passar a noite)\b", normalized)
            ):
                raise ValueError("a fala não comunica a hospedagem concedida")
            return {"reply": reply.strip(), "source": "llm_ao_vivo", "model": model,
                    "usage": usage, "attempts": attempt + 1,
                    "latency_ms": round((perf_counter() - started) * 1000)}
        except httpx.HTTPError:
            break
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            problem = str(exc) if type(exc) is ValueError else "formato da fala"
            messages[0]["content"] = identity + "\nA resposta anterior foi rejeitada. Diga algo novo e fiel à situação."
    return {"source": "fallback_arvore", "model": model, "usage": usage,
            "attempts": attempt + 1, "fallback_reason": problem,
            "latency_ms": round((perf_counter() - started) * 1000)}


def mount_tavern(app: FastAPI, project_root: Path) -> None:
    model = os.environ.get("NPC_TAVERN_OLLAMA_MODEL", "").strip()
    live_model = os.environ.get("NPC_TAVERN_LIVE_MODEL", model).strip()
    live_url = os.environ.get("NPC_TAVERN_LIVE_URL", "").rstrip("/")
    qwen_model = os.environ.get("NPC_TAVERN_QWEN_MODEL", "").strip()
    qwen_url = os.environ.get("NPC_TAVERN_QWEN_URL", "http://127.0.0.1:8115")
    path = Path(os.environ.get("NPC_TAVERN_TREE", str(project_root / TREE_PATH)))
    lock = Lock()
    tree = None

    def corpus():
        nonlocal tree
        with lock:
            if tree is None:
                cached = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
                tree = cached if cached.get("quest") == QUEST_VERSION else compile_tree()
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
            "experiment": tree.get("experiment"), "qwen_available": bool(qwen_model),
        }

    @app.get("/api/taverna/arvore")
    def inspect_tree():
        return corpus()

    @app.post("/api/taverna")
    def play_tavern(turn: TavernTurn):
        started = perf_counter()
        routing = None
        if turn.mode == "qwen" and not qwen_model:
            raise HTTPException(503, "Configure o Qwen classificador.")
        if turn.mode == "live" and not live_model:
            raise HTTPException(503, "Configure um modelo local para a LLM ao vivo.")
        current = describe(turn.node)
        edges = corpus()["nodes"][turn.node]["edges"]
        if not edges:
            raise HTTPException(409, "Conversa encerrada.")
        classify_started = perf_counter()
        if turn.intent is not None:
            if turn.intent not in edges or turn.text != edges[turn.intent]["examples"][0]:
                raise HTTPException(422, "Escolha indisponível.")
            intent, router = turn.intent, "escolha"
        elif turn.mode == "qwen":
            routing = classify_qwen(turn.text, {k: e["examples"][:2] for k, e in edges.items()},
                                    url=qwen_url, model=qwen_model, context=turn.history)
            intent, router = routing["intent"], "qwen"
        else:
            intent, router = route(turn.text, edges, model if turn.local_model else "")
            topic, reply = tavern_reply(turn.text, turn.history, current["trust"], current["emotion"])
            if topic in LORE_TOPICS and intent != "ameaca":
                intent, router = None, "biografia"
        classification_ms = (perf_counter() - classify_started) * 1000

        def finish(result):
            generated = result.get("attempts", 0) if turn.mode == "live" else 0
            telemetry = {"classification_ms": round(classification_ms, 3),
                         "generation_ms": result.get("latency_ms", 0) if generated else 0,
                         "total_ms": round((perf_counter() - started) * 1000, 3),
                         "classification_calls": int(routing is not None),
                         "generation_calls": generated,
                         "classification_usage": routing["usage"] if routing else {},
                         "generation_usage": result.get("usage", {}) if generated else {}}
            return {**result, "previous": current, "telemetry": telemetry, "classification": routing}

        if intent is None:
            if turn.mode == "qwen":
                topic = "esclarecimento"
                reply = ("Quero entender direito. Você quer pedir pouso, oferecer algo ou falar de outro assunto?"
                         if len(edges) == 6 else
                         "Diga o que pretende fazer agora. Você pode escolher uma das ações disponíveis.")
            result = {**current, "router": router, "intent": None, "mode": turn.mode,
                      "reply": reply, "topic": topic, "source": "arvore_contextual"}
            if turn.mode == "live":
                result.update(live_dialogue(
                    live_model, live_url, turn.history, turn.text, topic, current,
                    {"narrative": PENDING_STAY},
                    corpus()["world"],
                ))
            return finish(result)
        edge = edges[intent]
        target = describe(edge["next"])
        result = {
            **target, "router": router, "intent": intent, "mode": turn.mode,
            **{key: edge[key] for key in ("action", "reply", "source", "posture", "cultural_factor", "narrative")},
        }
        if turn.mode == "live":
            result.update(live_dialogue(live_model, live_url, turn.history, turn.text, intent,
                                        target, edge, corpus()["world"]))
        return finish(result)
