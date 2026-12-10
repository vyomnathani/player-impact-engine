from mri import decisive, sensitivity


def test_override_restores_values_even_after_an_error():
    before = decisive.ASSIST_WEIGHT
    try:
        with sensitivity._override([(decisive, "ASSIST_WEIGHT", 9.0)]):
            assert decisive.ASSIST_WEIGHT == 9.0
            raise RuntimeError
    except RuntimeError:
        pass
    assert decisive.ASSIST_WEIGHT == before


def test_baseline_scenario_reproduces_published_career_scores():
    c = sensitivity._career_scores(decisive.ASSIST_WEIGHT, 1.0)
    assert c["Messi"]["goals"] == 391.8 and c["Ronaldo"]["goals"] == 410.0
    assert c["Messi"]["combined"] == 525.0 and c["Ronaldo"]["combined"] == 514.6


def test_full_penalty_credit_raises_goal_scores():
    base = sensitivity._career_scores(decisive.ASSIST_WEIGHT, 1.0)
    with sensitivity._override(sensitivity._penalty_credit(1.0)):
        full = sensitivity._career_scores(decisive.ASSIST_WEIGHT, 1.0)
    for p in ("Messi", "Ronaldo"):
        assert full[p]["goals"] > base[p]["goals"]
    assert decisive.goal_type_multiplier("Penalty") == 1.0 - decisive.PENALTY_P_CONV


def test_combined_score_rises_with_assist_weight():
    lo = sensitivity._career_scores(0.5, 1.0)["Messi"]["combined"]
    hi = sensitivity._career_scores(1.0, 1.0)["Messi"]["combined"]
    assert lo < hi


def test_replacement_scenarios_shrink_points_added_as_level_rises():
    rows = sensitivity.replacement_scenarios(levels=(0.0, 0.5))
    for p in ("messi", "ronaldo"):
        assert rows[1]["players"][p]["laliga_points_added"] < rows[0]["players"][p]["laliga_points_added"]
