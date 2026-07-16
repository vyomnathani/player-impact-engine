import pandas as pd

from mri import decisive


def test_goal_type_multiplier_penalty_discounted():
    assert decisive.goal_type_multiplier("Left-footed shot") == 1.0
    assert decisive.goal_type_multiplier("Header") == 1.0
    assert decisive.goal_type_multiplier("Direct free kick") == 1.0
    assert abs(decisive.goal_type_multiplier("Penalty") - 0.22) < 1e-9
    assert abs(decisive.goal_type_multiplier("Penalty kick", p_conv=0.75) - 0.25) < 1e-9
    assert decisive.is_penalty("Penalty") and not decisive.is_penalty("Header")


def test_normalize_applies_type_mult_to_weighted():
    df = pd.DataFrame([
        {"Season": "15/16", "Competition": "LaLiga", "Matchday": "1", "Venue": "H",
         "Opponent": "X", "At_score": "1:00", "Result": "1:00", "Type": "Penalty"},
        {"Season": "15/16", "Competition": "LaLiga", "Matchday": "1", "Venue": "H",
         "Opponent": "X", "At_score": "1:00", "Result": "1:00", "Type": "Right-footed shot"},
    ])
    n = decisive.normalize_goals(df)
    pen = n[n["Type"] == "Penalty"].iloc[0]
    op = n[n["Type"] == "Right-footed shot"].iloc[0]
    assert abs(pen["type_mult"] - 0.22) < 1e-9 and op["type_mult"] == 1.0
    assert abs(pen["weighted"] - 0.22 * op["weighted"]) < 1e-6   # same scoreline, pen 0.22x
