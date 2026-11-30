import json

from npc_graph.graph import NPCGraph
from npc_graph.tables import RACE_PRESETS


def base_state(**overrides):
    preset = RACE_PRESETS["Humanos"]
    state = {
        "npc_id": "npc-1",
        "npc_name": "Kaelen Vance",
        "culture_name": "Humanos",
        "player_action": "Por favor, quero negociar a paz com respeito.",
        "cultural_dimensions": preset["culture"],
        "ocean_personality": preset["ocean"],
        "tLvl": preset["tLvl"],
        "pLvl": preset["pLvl"],
        "current_emotion": "Neutral",
        "current_mental_state": "Neutral",
        "emotion_vector": [0, 0, 0, 0],
        "proxemic_zone": "social",
        "action_key": "polite_talk",
        "messages": [],
        "language": "pt-BR",
        "use_llm_classifier": False,
        "use_llm_dialogue": False,
        "trace": [],
    }
    state.update(overrides)
    return state


class FakeResponse:
    def __init__(self, content):
        self.content = content


class FakeLLM:
    def __init__(self):
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        system = messages[0].content if messages else ""
        if "classify" in system.lower():
            return FakeResponse(json.dumps({
                "action_key": "polite_talk",
                "reason": "fake",
                "confidence": 0.9,
                "extracted_intent": "peace",
            }))
        return FakeResponse(json.dumps({
            "response": "Olá, companheiro. Conte comigo.",
            "posture": "[Abre um sorriso sereno.]",
        }))


def test_graph_runs_without_llm_deterministic_fallback():
    graph = NPCGraph(llm=None)
    result = graph.run(base_state(), thread_id="t1")
    assert result["picked_action_key"] == "polite_talk"
    assert result["cd_key"] == "politeness"
    assert 0.0 <= result["cf"] <= 1.0
    assert result["current_mental_state"] in {
        "Neutral", "Anger", "Fear", "Trust", "Disgust", "Joy", "Sadness", "Surprise", "Anticipation"
    }
    assert 0.0 <= result["tLvl"] <= 1.0
    assert result["npc_response"]
    assert result["npc_posture"]
    assert result["dialogue_source"] == "deterministic_fallback"
    nodes = [t["node"] for t in result["trace"]]
    assert nodes == ["action_evaluator", "emotion_engine", "trust_tracker", "dialogue_generator"]


def test_graph_runs_with_fake_llm():
    llm = FakeLLM()
    graph = NPCGraph(llm=llm)
    result = graph.run(base_state(use_llm_classifier=True, use_llm_dialogue=True), thread_id="t2")
    assert result["dialogue_source"] == "llm"
    assert result["npc_response"] == "Olá, companheiro. Conte comigo."
    assert result["npc_posture"] == "[Abre um sorriso sereno.]"
    assert len(llm.calls) >= 1


def test_trust_update_uses_mental_factor():
    graph = NPCGraph(llm=None)
    positive = graph.run(base_state(action_key="valuable_gift", player_action="aqui está um presente", tLvl=0.5, pLvl=0.2), thread_id="pos")
    assert positive["mental_factor"] in (-1, 0, 1)
    expected = max(0.0, min(1.0, 0.5 + 0.2 * positive["mental_factor"]))
    assert positive["tLvl"] == expected


def test_original_simplified_fields_are_supported():
    graph = NPCGraph(llm=None)
    state = {
        "npc_name": "NPC",
        "culture_name": "Test",
        "player_action": "obrigado",
        "cultural_dimensions": {"politeness": 0.8, "dignity": 0.4, "wealth": 0.6, "rationality": 0.2},
        "tLvl": 0.5,
        "pLvl": 0.1,
        "use_llm_classifier": False,
        "use_llm_dialogue": False,
    }
    result = graph.run(state, thread_id="legacy")
    assert result["cultural_dimensions"]["politeness"] == 0.8
    assert result["cultural_dimensions"]["dignity"] == 0.4
    assert result["cultural_dimensions"]["wealth"] == 0.6
    assert result["cultural_dimensions"]["rationality"] == 0.2
