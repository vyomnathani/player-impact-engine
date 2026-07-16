import pandas as pd

from mri import career_totals as ct


def _df():
    return pd.DataFrame([
        {"season": "23/24", "competition": "Saudi Pro League", "scope": "club",
         "team": "Al-Nassr FC", "apps": 30, "goals": 35, "assists": 10, "source": "tm"},
        {"season": "23/24", "competition": "World Cup Qual", "scope": "country",
         "team": "Portugal", "apps": 6, "goals": 5, "assists": 2, "source": "wiki"},
    ])


def test_career_summary_splits_club_country():
    s = ct.career_summary(_df())
    assert s["goals"] == 40 and s["assists"] == 12 and s["ga"] == 52
    assert s["club_goals"] == 35 and s["country_goals"] == 5
    assert s["club_assists"] == 10 and s["country_assists"] == 2
    assert s["apps"] == 36


def test_by_competition_and_team_aggregate():
    bc = ct.by_competition(_df()).set_index("competition")
    assert bc.loc["Saudi Pro League", "goals"] == 35
    bt = ct.by_team(_df()).set_index("team")
    assert bt.loc["Portugal", "assists"] == 2
