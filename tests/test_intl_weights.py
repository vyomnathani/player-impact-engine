from mri import decisive


def test_intl_weight_invariants():
    W = decisive.intl_comp_stage_weight
    # WC final >> CL final (3.2)
    assert W("World Cup", "Final") > decisive.comp_stage_weight("UEFA Champions League", "Final")
    assert W("World Cup", "Final") >= 5.0
    # ladder descends within World Cup
    assert (W("World Cup", "Final") > W("World Cup", "Semi-Finals")
            > W("World Cup", "Quarter-Finals") > W("World Cup", "Group Stage"))
    # Euro > Copa America at every comparable stage
    for st in ("Final", "Semi-Finals", "Quarter-Finals", "Group Stage"):
        assert W("European Championship", st) > W("Copa America", st)
    # qualifiers ~ a league goal; friendlies low
    assert abs(W("WC Qualifier", "Group Stage") - 1.0) < 1e-9
    assert W("Friendly", "Group Stage") <= 0.4
    # invariant: open-play CL knockout goal > WC-final penalty
    cl_ko = decisive.comp_stage_weight("UEFA Champions League", "Quarter-Finals") * 1.0
    wc_final_pen = W("World Cup", "Final") * decisive.goal_type_multiplier("Penalty")
    assert cl_ko > wc_final_pen
