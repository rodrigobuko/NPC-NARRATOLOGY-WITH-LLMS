from fastapi.testclient import TestClient

from npc_graph.api import create_app
from npc_graph.tavern import CHOICES, compile_tree, route


def test_tree_preserves_parent_history_and_reaches_both_endings():
    tree = compile_tree()
    nodes = tree["nodes"]
    outcomes = {node["outcome"] for node in nodes.values()}
    assert outcomes == {None, "acolheu", "recusou"}
    for node_id, node in nodes.items():
        for intent, edge in node["edges"].items():
            child = nodes[edge["next"]]["state"]
            parent = node["state"]
            assert edge["next"] == f"{node_id}/{intent}"
            assert child["messages"][:-2] == parent["messages"]
            assert child["messages"][-2]["content"] == edge["utterance"]
            assert child["cultural_dimensions"] == parent["cultural_dimensions"]
            assert child["ocean_personality"] == parent["ocean_personality"]
            assert 0 <= child["tLvl"] <= 1
            assert all(-1 <= component <= 1 for component in child["emotion_vector"])
        if node["outcome"]:
            assert not node["edges"]
        if "presente" in node_id.split("/"):
            assert "presente" not in node["edges"]


def test_tavern_api_routing_replays_without_a_live_dialogue_model(monkeypatch, tmp_path):
    monkeypatch.setenv("NPC_TAVERN_TREE", str(tmp_path / "missing.json"))
    client = TestClient(create_app(use_llm=False))
    start = client.get("/api/taverna").json()
    assert client.get("/taverna/").status_code == 200

    def play(node, text, intent=None):
        return client.post("/api/taverna", json={"node": node, "text": text, "intent": intent})

    ambiguous = play(start["node"], "Amanhã fará sol?").json()
    assert ambiguous["node"] == start["node"]
    assert ambiguous["intent"] is None
    assert ambiguous["source"] == "arvore_contextual"
    assert "chuva" in ambiguous["reply"]

    gift = play(start["node"], CHOICES["presente"].examples[0]).json()
    assert gift["trust"] > start["trust"]
    assert not gift["bread"]
    assert play(gift["node"], CHOICES["presente"].examples[0], "presente").status_code == 422

    request = play(gift["node"], gift["choices"]["pedido"], "pedido").json()
    assert request["outcome"] == "acolheu"
    assert request["source"] == "escrito"
    assert play(request["node"], "Obrigado!").status_code == 409


def test_generation_stores_synthetic_text_and_ollama_selects_only_existing_edges(monkeypatch):
    class FakeGenerator:
        def invoke(self, messages):
            assert "Estado calculado" in messages[0].content
            return '{"examples":["Uma nova fala","Outra variante","Uma terceira"],"reply":"Uma reação de Marta."}'

    tree = compile_tree(depth=1, llm=FakeGenerator())
    edges = tree["nodes"][tree["root"]]["edges"]
    assert tree["generation_failures"] == 0
    assert edges["pedido"]["source"] == "llm"
    assert edges["pedido"]["utterance"] == "Uma nova fala"
    assert tree["nodes"][edges["pedido"]["next"]]["state"]["messages"][-1]["content"] == "Uma reação de Marta."

    class FakeResponse:
        content = '{"intent":"pedido"}'

        def raise_for_status(self):
            return None

        def json(self):
            return {"message": {"content": self.content}}

    response = FakeResponse()
    monkeypatch.setattr("npc_graph.tavern.httpx.post", lambda *args, **kwargs: response)
    assert route("Uma fala nova", edges, "modelo") == ("pedido", "ollama")
    response.content = '{"intent":"inventada"}'
    selected, source = route(CHOICES["presente"].examples[0], edges, "modelo")
    assert selected == "presente"
    assert source.startswith("léxico")


def test_live_mode_generates_only_the_reply(monkeypatch, tmp_path):
    monkeypatch.setenv("NPC_TAVERN_TREE", str(tmp_path / "missing.json"))
    monkeypatch.setenv("NPC_TAVERN_LIVE_MODEL", "modelo-teste")
    monkeypatch.setenv("NPC_TAVERN_LIVE_URL", "http://127.0.0.1:8089")

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{"message": {"content": '{"reply":"Obrigada pelo pão."}'}}],
                "usage": {"prompt_tokens": 123, "completion_tokens": 12},
            }

    called = []

    def post(url, **kwargs):
        called.append(" ".join(message["content"] for message in kwargs["json"]["messages"]))
        assert url.endswith("/v1/chat/completions")
        return Response()

    monkeypatch.setattr("npc_graph.tavern_api.httpx.post", post)
    client = TestClient(create_app(use_llm=False))
    start = client.get("/api/taverna").json()
    assert start["live_available"]
    payload = {"node": start["node"], "text": start["choices"]["presente"], "intent": "presente",
               "history": ["Fala anterior de Marta"]}
    tree = client.post("/api/taverna", json=payload).json()
    assert not called
    live = client.post("/api/taverna", json={**payload, "mode": "live"}).json()
    assert len(called) == 1 and "Fala anterior de Marta" in called[0]
    assert live["source"] == "llm_ao_vivo"
    assert live["reply"] == "Obrigada pelo pão."
    assert live["usage"]["completion_tokens"] == 12
    for key in ("node", "trust", "emotion", "outcome", "bread"):
        assert live[key] == tree[key]
    free = client.post("/api/taverna", json={
        "node": start["node"], "text": "Quanto custa a cerveja?", "mode": "live",
    }).json()
    assert len(called) == 2
    assert free["source"] == "llm_ao_vivo"
    assert free["node"] == start["node"]
    assert free["trust"] == start["trust"]

    threat = client.post("/api/taverna", json={"node": start["node"], "text": "eu vim te roubar"}).json()
    assert threat["intent"] == "ameaca"
    assert threat["action"] == "threaten"
    assert threat["trust"] < start["trust"]
    family_payload = {"node": threat["node"], "text": "me conte quem sao os seus pais?"}
    family = client.post("/api/taverna", json=family_payload).json()
    assert family["topic"] == "família"
    assert "Inês" in family["reply"] and "Gaspar" in family["reply"]
    assert family["node"] == threat["node"]
    invalid_live = client.post("/api/taverna", json={**family_payload, "mode": "live"}).json()
    assert invalid_live["source"] == "fallback_arvore"
    assert invalid_live["reply"] == family["reply"]


def test_request_then_help_can_resolve_the_stay_without_repeating_the_request(monkeypatch, tmp_path):
    monkeypatch.setenv("NPC_TAVERN_TREE", str(tmp_path / "missing.json"))
    client = TestClient(create_app(use_llm=False))
    start = client.get("/api/taverna").json()
    first = client.post("/api/taverna", json={
        "node": start["node"], "text": "Preciso passar a noite aqui até a chuva passar.",
    }).json()
    assert first["intent"] == "pedido" and first["outcome"] is None
    second = client.post("/api/taverna", json={
        "node": first["node"], "text": first["choices"]["ajuda"], "intent": "ajuda",
    }).json()
    assert second["outcome"] == "acolheu"
    assert "na taverna" in second["narrative"]
    greeting = client.post("/api/taverna", json={
        "node": start["node"], "text": "Vim do moinho e estou encharcado.",
    }).json()
    assert greeting["node"] == start["node"]
    assert greeting["trust"] == start["trust"]


def test_live_retries_a_repeated_answer_and_keeps_the_state(monkeypatch, tmp_path):
    import json

    monkeypatch.setenv("NPC_TAVERN_TREE", str(tmp_path / "missing.json"))
    monkeypatch.setenv("NPC_TAVERN_LIVE_MODEL", "modelo-teste")
    monkeypatch.setenv("NPC_TAVERN_LIVE_URL", "http://127.0.0.1:8089")
    replies = iter(["Boa noite, viajante.", "É a estrada que me preocupa com esta chuva."])
    requests = []

    def post(url, **kwargs):
        from httpx import Request, Response

        requests.append(kwargs["json"])
        return Response(200, request=Request("POST", url), json={
            "choices": [{"message": {"content": json.dumps({"reply": next(replies)})}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 10},
        })

    monkeypatch.setattr("npc_graph.tavern_api.httpx.post", post)
    client = TestClient(create_app(use_llm=False))
    result = client.post("/api/taverna", json={
        "node": "inicio", "mode": "live", "text": "Você está preocupada?",
        "history": ["Boa noite, viajante."],
    }).json()
    assert result["source"] == "llm_ao_vivo"
    assert result["reply"].startswith("É a estrada")
    assert result["node"] == "inicio"
    assert result["attempts"] == 2
    assert result["usage"]["completion_tokens"] == 20
    assert requests[0]["temperature"] > 0.2


def test_offline_compiler_reuses_generated_history_and_keeps_rejections_auditable():
    import json

    from npc_graph.tavern import compile_tree

    class Generator:
        def __init__(self):
            self.prompts = []

        def invoke(self, messages):
            self.prompts.append(messages[0].content)
            return json.dumps({
                "examples": ["A senhora me deixaria dormir no salão até o amanhecer?"],
                "reply": "Antes, fale um pouco de onde você veio.",
            })

    model = Generator()

    def validate(intent, anchors, examples, reply, outcome, before):
        if outcome:
            raise ValueError("a fala não comunica o desfecho")
        return [examples[-1], *anchors], reply

    tree = compile_tree(depth=2, llm=model, intents=("pedido",), validate=validate)
    first = tree["nodes"]["inicio"]["edges"]["pedido"]
    assert first["source"] == "llm"
    assert first["examples"][0] == first["utterance"]
    assert first["trace"]
    assert first["reply"] in model.prompts[1]
    assert first["utterance"] in model.prompts[1]
    rejected = tree["nodes"][first["next"]]
    assert rejected["generation_errors"]["pedido"] == "a fala não comunica o desfecho"
    assert rejected["edges"]["pedido"]["source"] == "escrito"
    assert rejected["edges"]["pedido"]["utterance"] != first["utterance"]


def test_qwen_mode_never_generates_and_abstention_preserves_state(monkeypatch, tmp_path):
    monkeypatch.setenv("NPC_TAVERN_TREE", str(tmp_path / "missing.json"))
    monkeypatch.setenv("NPC_TAVERN_QWEN_MODEL", "fake")
    from npc_graph import tavern_api

    def never_generate(*args, **kwargs):
        raise AssertionError("Geração no modo offline")

    monkeypatch.setattr(tavern_api, "live_dialogue", never_generate)
    monkeypatch.setattr(tavern_api, "classify_qwen", lambda *args, **kwargs: {
        "intent": None, "raw": '{"intent":null}', "usage": {"prompt_tokens": 20}, "error": None,
    })
    client = TestClient(create_app(use_llm=False))
    data = client.post("/api/taverna", json={"node": "inicio", "mode": "qwen", "text": "Qual é o preço?"}).json()
    assert data["node"] == "inicio" and data["trust"] == data["previous"]["trust"]
    assert data["telemetry"]["generation_calls"] == 0
    assert data["telemetry"]["classification_calls"] == 1
    assert data["classification"]["raw"] == '{"intent":null}'
    assert client.get("/api/taverna/arvore").json()["root"] == "inicio"
    monkeypatch.setattr(tavern_api, "classify_qwen", lambda *args, **kwargs: {
        "intent": "pedido", "raw": '{"intent":"pedido"}', "usage": {"prompt_tokens": 20}, "error": None,
    })
    result = client.post("/api/taverna", json={"node": "inicio", "mode": "qwen", "text": "Tem onde pernoitar?"}).json()
    assert result["node"] == "inicio/pedido"
    assert result["trust"] > result["previous"]["trust"]
    assert result["telemetry"]["generation_calls"] == 0
