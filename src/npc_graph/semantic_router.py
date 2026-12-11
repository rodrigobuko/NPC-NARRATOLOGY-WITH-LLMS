"""Closed-set Qwen routing. Model failures abstain and are never credited to lexical routing."""

import json
from time import perf_counter

import httpx


def classify_qwen(text, examples, *, url, model, context=(), client=None):
    started = perf_counter()
    result = {"intent": None, "raw": None, "usage": {}, "error": None}
    labels = list(examples)
    schema = {"type": "object", "properties": {"intent": {"enum": [*labels, None]}},
              "required": ["intent"], "additionalProperties": False}
    system = ("Classifique a intenção do viajante na taverna. Responda só JSON. "
              "pedido = dormir aqui; ajuda = oferecer trabalho; presente = entregar algo; "
              "desculpa = retratação; pressao = cobrança rude; ameaca = ameaça de dano ou roubo. "
              "Use null para negação, múltiplas intenções, ambiguidade ou ação indisponível. "
              "Opções: " + json.dumps(examples, ensure_ascii=False))
    message = {"fala": text}
    if context:
        message["contexto"] = list(context)[-3:]
    try:
        transport = client or httpx
        options = {"timeout": 35}
        if client is None:
            options["trust_env"] = False
        response = transport.post(url.rstrip("/") + "/v1/chat/completions", json={
            "model": model, "temperature": 0, "seed": 42, "max_tokens": 24,
            "response_format": {"type": "json_schema", "json_schema": {"name": "route", "schema": schema}},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": json.dumps(message, ensure_ascii=False)}],
        }, **options)
        response.raise_for_status()
        payload = response.json()
        result["raw"] = payload["choices"][0]["message"]["content"]
        result["usage"] = payload.get("usage", {})
        decoded = json.loads(result["raw"])
        if not isinstance(decoded, dict) or set(decoded) != {"intent"} or decoded["intent"] not in [*labels, None]:
            raise ValueError("rótulo inválido")
        result["intent"] = decoded["intent"]
    except httpx.HTTPError as error:
        result["error"] = type(error).__name__
    except (KeyError, IndexError, TypeError, ValueError):
        result["error"] = "formato"
    result["ms"] = round((perf_counter() - started) * 1000, 3)
    return result
