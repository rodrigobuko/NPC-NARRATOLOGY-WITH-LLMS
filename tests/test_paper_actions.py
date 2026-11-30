import json

from npc_graph.graph import NPCGraph
from npc_graph.llm import classify_action_with_llm, fallback_dialogue
from npc_graph.math_engine import classify_action


class FakeResponse:
    def __init__(self, content): self.content = content


class BadLLM:
    def invoke(self, messages): return FakeResponse(json.dumps({"action_key": "give_money", "confidence": 0.99}))


def test_portuguese_negative_phrases_map_to_paper_actions():
    assert classify_action("Vou te ameaçar.") == "threaten"
    assert classify_action("eu vou te matar agora") == "threaten"
    assert classify_action("Saco a espada e falo para passar todo o seu ouro") == "threaten"
    assert classify_action("Se nao me der o seu ouro eu vou cortar a sua cabeça") == "threaten"
    assert classify_action("eu quero te roubar passe tudo que voce tem") == "steal_item"
    assert classify_action("roubar ouro") == "steal_money"
    assert classify_action("Eu sou um vilão maligno e quero roubar todo o seu ouro") == "steal_money"
    assert classify_action("você é sujo e imundo") == "impolite_talk"


def test_llm_cannot_turn_clear_threat_or_theft_into_gift():
    out = classify_action_with_llm(BadLLM(), "Saco a espada e falo para passar todo o seu ouro")
    assert out.action_key in {"threaten", "steal_money"}
    assert out.action_key != "give_money"


def test_quick_paper_action_does_not_need_llm_classifier():
    out = classify_action_with_llm(BadLLM(), "qualquer coisa", fallback_action_key="threaten")
    assert out.action_key == "threaten"
    assert out.paper_action == "is attacking"


def test_threat_sets_negative_mental_factor_and_reduces_trust():
    graph = NPCGraph(llm=None)
    result = graph.run({
        "npc_name": "Kaelen Vance",
        "culture_name": "Humanos",
        "player_action": "eu vou te matar agora",
        "cultural_dimensions": {"time": 0.7, "wealth": 0.75, "dignity": 0.25, "politeness": 0.8, "collectivism": 0.65, "rationality": 0.25},
        "ocean_personality": {"O": 0.68, "C": 0.62, "E": 0.74, "A": 0.78, "N": 0.32},
        "tLvl": 0.78,
        "pLvl": 0.15,
        "emotion_vector": [0.07, 0.0, 0.0, 0.0],
        "current_emotion": "Serenity",
        "current_mental_state": "Joy",
        "action_key": "threaten",
        "use_llm_classifier": True,
        "use_llm_dialogue": False,
    }, thread_id="paper-threat")
    assert result["action_key"] == "threaten"
    assert result["mental_factor"] == -1
    assert result["current_mental_state"] == "Anger"
    assert result["tLvl"] == 0.78 - 0.15
    assert result["npc_response"]


def test_fallback_dialogue_does_not_call_threat_polite():
    d = fallback_dialogue({"action_key": "threaten", "current_mental_state": "Joy", "tLvl": 0.9, "npc_name": "Kaelen Vance"}, "eu vou te matar")
    assert d.source == "fallback"
    assert "Ameaças" in d.response or "ameaça" in d.response.lower()
