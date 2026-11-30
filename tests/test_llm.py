import json

from npc_graph.llm import (
    build_cultural_system_prompt,
    classify_action_with_llm,
    content_to_text,
    generate_dialogue,
    parse_json_object,
    strip_code_fences,
)


class FakeResponse:
    def __init__(self, content):
        self.content = content


class FakeLLM:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        return FakeResponse(self.response)


def test_content_to_text_handles_list():
    assert content_to_text("x") == "x"
    assert content_to_text([{"text": "a"}, {"text": "b"}]) == "ab"
    assert content_to_text(None) == ""


def test_parse_json_object_with_code_fences():
    raw = '```json\n{"action_key": "polite_talk"}\n```'
    assert parse_json_object(raw)["action_key"] == "polite_talk"
    assert strip_code_fences(raw).startswith("{")


def test_classify_action_with_llm_unknown_key_falls_back():
    llm = FakeLLM(json.dumps({"action_key": "not_a_real_action", "confidence": 0.1}))
    out = classify_action_with_llm(llm, "por favor, paz", fallback_action_key="polite_talk")
    assert out.action_key == "polite_talk"


def test_classify_action_with_llm_no_llm_uses_deterministic():
    out = classify_action_with_llm(None, "vou te roubar", fallback_action_key=None)
    assert out.action_key == "steal_item"


def test_generate_dialogue_parses_json_and_fallback():
    llm = FakeLLM(json.dumps({"response": "Oi.", "posture": "[Acena.]"}))
    d = generate_dialogue(llm, {"tLvl": 0.5, "current_mental_state": "Neutral", "current_emotion": "Neutral"}, "oi")
    assert d.response == "Oi."
    assert d.posture == "[Acena.]"
    assert d.source == "llm"

    d2 = generate_dialogue(None, {"tLvl": 0.5, "current_mental_state": "Neutral", "current_emotion": "Neutral"}, "oi")
    assert d2.source == "fallback"
    assert d2.response


def test_build_cultural_system_prompt_contains_required_fields():
    prompt = build_cultural_system_prompt({
        "npc_name": "X",
        "culture_name": "Humanos",
        "cultural_dimensions": {"politeness": 0.8, "dignity": 0.2},
        "ocean_personality": {"O": 0.5},
        "current_mental_state": "Joy",
        "current_emotion": "Joy",
        "tLvl": 0.7,
        "pLvl": 0.1,
        "language": "pt-BR",
    })
    assert "tLvl" in prompt
    assert "0.70" in prompt
    assert "Humanos" in prompt
    assert "pt-BR" in prompt
