from fastapi.testclient import TestClient

from npc_graph.api import create_app


def test_health_and_interact_without_llm():
    app = create_app(llm=None, use_llm=False)
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True

    req = {
        "npc_name": "Kaelen Vance",
        "culture_name": "Humanos",
        "player_action": "Por favor, quero negociar a paz com respeito.",
        "politeness": 0.8,
        "dignity": 0.25,
        "wealth": 0.75,
        "rationality": 0.25,
        "tLvl": 0.5,
        "pLvl": 0.15,
        "action_key": "polite_talk",
        "use_llm_classifier": False,
        "use_llm_dialogue": False,
    }
    res = client.post("/interact", json=req)
    assert res.status_code == 200
    data = res.json()
    # original simplified fields
    assert "new_tLvl" in data
    assert "emotion" in data
    assert "cultural_factor" in data
    assert "npc_response" in data
    # extended fields
    assert data["mental_state"]
    assert data["posture"]
    assert data["dialogue_source"] == "deterministic_fallback"
    assert isinstance(data["trace"], list)
    assert 0.0 <= data["new_tLvl"] <= 1.0
    assert 0.0 <= data["cultural_factor"] <= 1.0


def test_cors_allows_local_web_testbed():
    app = create_app(llm=None, use_llm=False)
    client = TestClient(app)
    res = client.options(
        "/interact",
        headers={
            "Origin": "http://localhost",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert res.status_code in (200, 204)
