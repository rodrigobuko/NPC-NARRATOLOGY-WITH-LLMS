from npc_graph.evaluation import evaluate_interaction, evaluate_math_fidelity
from npc_graph.graph import NPCGraph
from npc_graph.scenario_generator import generate_and_run, scenario_to_state


def test_scenario_to_state_normalizes_partial_data():
    st = scenario_to_state({
        "npc_name": "X",
        "culture_name": "Test",
        "player_action": "olá",
        "cultural_dimensions": {"dignity": 0.9},
        "ocean_personality": {"O": 0.1},
    })
    assert st["cultural_dimensions"]["dignity"] == 0.9
    assert st["ocean_personality"]["O"] == 0.1
    assert st["tLvl"] == 0.5


def test_generate_and_run_without_llm_uses_default_scenarios():
    graph = NPCGraph(llm=None)
    records = generate_and_run(graph, n=3, use_llm_generation=False, judge=False)
    assert len(records) == 3
    for rec in records:
        assert rec["evaluation"]["schema_ok"]
        assert rec["evaluation"]["trust_math_ok"]
        assert rec["evaluation"]["cultural_factor_math_ok"]
        assert rec["evaluation"]["has_npc_response"]


def test_evaluate_interaction_and_math_fidelity():
    graph = NPCGraph(llm=None)
    result = graph.run({
        "npc_name": "NPC",
        "culture_name": "Test",
        "player_action": "por favor",
        "cultural_dimensions": {"time": 0.5, "wealth": 0.5, "dignity": 0.5, "politeness": 0.5, "collectivism": 0.5, "rationality": 0.5},
        "ocean_personality": {"O": 0.5, "C": 0.5, "E": 0.5, "A": 0.5, "N": 0.5},
        "tLvl": 0.5,
        "pLvl": 0.1,
        "action_key": "polite_talk",
        "use_llm_classifier": False,
        "use_llm_dialogue": False,
    }, thread_id="eval")
    ev = evaluate_interaction(result)
    assert ev["trust_math_ok"]
    assert ev["cultural_factor_math_ok"]
    fid = evaluate_math_fidelity(result, expected_cf=result["cf"], expected_trust=result["tLvl"])
    assert fid["cf_abs_error"] == 0.0
    assert fid["trust_abs_error"] == 0.0
