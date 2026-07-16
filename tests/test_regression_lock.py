"""Regression lock: the verified 2014/15-2017/18 window and open-play weighting
must NOT shift when career data is extended or the penalty discount is added."""
import glob

import pandas as pd
import pytest

from mri import decisive, winprob


def _has_laliga():
    return bool(glob.glob("data/raw/laliga_shots/shots_*.csv"))


def test_laliga_window_numbers_unchanged():
    if not _has_laliga():
        pytest.skip("La Liga dataset absent")
    from mri import laliga
    rep = laliga.report("messi")
    assert rep["goals"] == 140 and rep["assists"] == 55
    assert rep["seasons"]["14/15"]["cf_position"] == 4


def test_open_play_weight_unchanged_by_penalty_discount():
    """An open-play goal's weighted value must be exactly what it was before the
    goal-type multiplier existed (type_mult == 1.0 for non-penalties)."""
    df = pd.DataFrame([
        {"Season": "15/16", "Competition": "LaLiga", "Matchday": "1", "Venue": "H",
         "Opponent": "X", "At_score": "1:00", "Result": "1:00", "Type": "Right-footed shot"},
    ])
    n = decisive.normalize_goals(df)
    row = n.iloc[0]
    assert row["type_mult"] == 1.0
    assert abs(row["weighted"] - winprob.points_value(0) * row["comp_stage_w"] * row["opp_w"]) < 1e-9
