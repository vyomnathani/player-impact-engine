import glob

import pandas as pd
import pytest

from mri import career_totals as ct

FILES = {"Messi": "data/raw/career_totals_messi.csv",
         "Ronaldo": "data/raw/career_totals_ronaldo.csv"}
COLS = {"season", "competition", "scope", "team", "apps", "goals", "assists", "source"}
# sourced actuals (July 2026): Messi 919 goals / ~419 assists; Ronaldo 976 goals / 306 assists.
GOAL_BAND = {"Messi": (905, 935), "Ronaldo": (960, 990)}
ASSIST_BAND = {"Messi": (405, 435), "Ronaldo": (295, 315)}


@pytest.mark.parametrize("name,path", FILES.items())
def test_totals_schema_reconcile_and_split(name, path):
    if not glob.glob(path):
        pytest.skip("totals absent")
    df = ct.load_totals(path)
    assert COLS.issubset(df.columns)
    assert set(df["scope"]) <= {"club", "country"}
    s = ct.career_summary(df)
    glo, ghi = GOAL_BAND[name]
    alo, ahi = ASSIST_BAND[name]
    assert glo <= s["goals"] <= ghi, f"{name} total goals {s['goals']} outside {glo}-{ghi}"
    assert alo <= s["assists"] <= ahi, f"{name} total assists {s['assists']} outside {alo}-{ahi}"
    # club + country split covers everything (no third scope), country present
    assert s["goals"] == s["club_goals"] + s["country_goals"]
    assert s["assists"] == s["club_assists"] + s["country_assists"]
    assert s["country_goals"] > 50 and s["club_goals"] > 500
    assert s["country_assists"] > 0 and s["club_assists"] > 0
    assert (df["assists"] >= 0).all() and (df["goals"] >= 0).all()
