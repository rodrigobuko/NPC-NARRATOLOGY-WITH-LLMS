import math

from npc_graph.math_engine import (
    apply_ocean_filter,
    classify_action,
    clamp,
    cultural_factor,
    dominant_emotion_and_state,
    emotion_vector_for,
    mental_factor_for,
    pick_emotion_by_cf,
    update_emotion_vector,
    update_trust,
)
from npc_graph.tables import MENTAL_STATE_FACTOR, OCEAN_NEG_FACTORS, OCEAN_POS_FACTORS


def test_cultural_factor_equation_2():
    assert cultural_factor(0.5, 0.5) == pytest_approx(0.5)
    assert cultural_factor(0.9, 0.2) == pytest_approx(math.sqrt(0.9 * 0.8))
    assert cultural_factor(2.0, -1.0) == 1.0  # clamped
    assert cultural_factor(0.0, 0.0) == 0.0


def pytest_approx(value, rel=1e-9, abs=1e-9):
    import pytest
    return pytest.approx(value, rel=rel, abs=abs)


def test_pick_emotion_by_cf_ranges():
    emotions = ["A", "B", "C", "D"]
    assert pick_emotion_by_cf(0.0, emotions)[0] == "A"
    assert pick_emotion_by_cf(0.199, emotions)[0] == "A"
    assert pick_emotion_by_cf(0.20, emotions)[0] == "B"
    assert pick_emotion_by_cf(0.49, emotions)[0] == "B"
    assert pick_emotion_by_cf(0.50, emotions)[0] == "C"
    assert pick_emotion_by_cf(0.69, emotions)[0] == "C"
    assert pick_emotion_by_cf(0.70, emotions)[0] == "D"
    assert pick_emotion_by_cf(1.0, emotions)[0] == "D"


def test_ocean_tables_shape():
    assert len(OCEAN_POS_FACTORS) == 5
    assert len(OCEAN_NEG_FACTORS) == 5
    assert all(len(row) == 4 for row in OCEAN_POS_FACTORS + OCEAN_NEG_FACTORS)


def test_apply_ocean_filter_equation_3():
    ee = emotion_vector_for("Joy")  # [0, .5, 0, 0]
    ocean = {"O": 0.5, "C": 0.5, "E": 0.5, "A": 0.5, "N": 0.5}
    ne = apply_ocean_filter(ee, ocean)
    # Only axis 1 (Joy/Sadness) gets contributions.
    assert ne[0] == 0.0
    assert ne[2] == 0.0
    assert ne[3] == 0.0
    # Joy axis positive factors: O +1, C +0, E +1, A +1, N -1 -> sum 2 -> /5 * .5
    assert ne[1] == pytest_approx(ee[1] * 0.5 * (1 + 0 + 1 + 1 - 1) / 5)


def test_update_emotion_vector_equation_4_clamps():
    current = [0.9, -0.9, 0.0, 0.0]
    new = [0.5, -0.5, 0.2, -0.2]
    nxt = update_emotion_vector(current, new)
    assert nxt[0] == 1.0
    assert nxt[1] == -1.0
    assert nxt[2] == 0.2
    assert nxt[3] == -0.2


def test_dominant_emotion_and_state():
    ce = [0.0, 0.6, 0.0, 0.0]
    emotion, mental = dominant_emotion_and_state(ce, "Joy")
    assert emotion == "Joy"
    assert mental == "Joy"

    ce = [-0.6, 0.0, 0.0, 0.0]
    emotion, mental = dominant_emotion_and_state(ce, "Anger")
    assert mental == "Anger"

    emotion, mental = dominant_emotion_and_state([0, 0, 0, 0], "Serenity")
    assert mental == "Joy"


def test_update_trust_equation_1_clamps():
    assert update_trust(0.5, 0.1, 1) == pytest_approx(0.6)
    assert update_trust(0.5, 0.1, -1) == pytest_approx(0.4)
    assert update_trust(0.95, 0.1, 1) == 1.0
    assert update_trust(0.05, 0.1, -1) == 0.0
    assert update_trust(0.5, 0.1, 0) == 0.5


def test_mental_state_factor_table_x():
    assert MENTAL_STATE_FACTOR["Trust"] == 1
    assert MENTAL_STATE_FACTOR["Joy"] == 1
    assert MENTAL_STATE_FACTOR["Surprise"] == 1
    assert MENTAL_STATE_FACTOR["Anger"] == -1
    assert MENTAL_STATE_FACTOR["Fear"] == -1
    assert MENTAL_STATE_FACTOR["Disgust"] == -1
    assert MENTAL_STATE_FACTOR["Sadness"] == -1
    assert MENTAL_STATE_FACTOR["Anticipation"] == -1
    assert MENTAL_STATE_FACTOR["Neutral"] == 0
    assert mental_factor_for("Trust") == 1


def test_classify_action_varied_user_responses():
    assert classify_action("Por favor, quero paz com respeito") == "polite_talk"
    assert classify_action("please, I want peace with respect") == "polite_talk"
    assert classify_action("você é um idiota, cala a boca") == "impolite_talk"
    assert classify_action("I will kill you with my weapon") == "threaten"
    assert classify_action("vou te roubar o ouro") == "steal_money"
    assert classify_action("aqui está um presente de ouro") == "give_money"
    assert classify_action("anything at all", "threaten") == "threaten"
    assert classify_action("???") == "polite_talk"


def test_clamp():
    assert clamp(2.0) == 1.0
    assert clamp(-1.0) == 0.0
    assert clamp(0.5) == 0.5
