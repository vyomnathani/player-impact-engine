import pytest

from mri import cl_results, laliga
from mri import replacement as rp


def test_poisson_pmf_sums_to_one_and_zero_rate_is_certain():
    assert sum(rp.poisson_pmf(0.7)) == pytest.approx(1.0)
    assert rp.poisson_pmf(0.0)[0] == 1.0


def test_expected_points_matches_result_at_zero_rate_and_rises_with_rate():
    assert rp.expected_points(1, 0, 0.0) == 3
    assert rp.expected_points(1, 1, 0.0) == 1
    assert rp.expected_points(0, 1, 0.0) == 0
    lo, hi = rp.expected_points(0, 1, 0.2), rp.expected_points(0, 1, 1.0)
    assert 0 < lo < hi < 3


def test_position_group_takes_most_attacking_listed_role():
    assert rp.position_group("F M S") == "F"
    assert rp.position_group("M S") == "M"
    assert rp.position_group("D") == "D"
    assert rp.position_group("GK") == "GK"
    assert rp.position_group("S") is None


def test_replacement_rate_is_zero_at_q0_and_rises_with_quantile():
    assert rp.replacement_rate("2015", "F", 0.0) == 0.0
    r10, r25, r50 = (rp.replacement_rate("2015", "F", q) for q in (0.10, 0.25, 0.50))
    assert 0 < r10 < r25 < r50
    assert rp.replacement_rate("2015", "F", 0.25, goals_only=True) < r25


def test_player_season_minutes_match_shot_data_goals():
    """The minutes table and the shot data come from the same source; goals agree."""
    pid, _ = laliga.resolve("messi")
    row = rp.season_row(pid, "2014")
    sh = laliga.shots()
    goals = int(sh[(sh["season"] == "2014") & (sh["player_id"] == pid) & sh["is_goal"]].shape[0])
    assert row["goals"] == goals and row["minutes"] > 2700


def test_zero_replacement_reproduces_the_original_counterfactual():
    r = laliga.report("messi", replacement_q=0.0)
    assert r["points_added_vs_replacement"] == r["points_added"]
    for s in r["seasons"].values():
        assert s["added_vs_replacement"] == s["added"]
        assert s["cf_position_vs_replacement"] == s["cf_position"]


def test_replacement_reduces_points_added_but_not_below_zero_for_a_scorer():
    r = laliga.report("messi")
    assert 0 < r["points_added_vs_replacement"] < r["points_added"]
    for s in r["seasons"].values():
        assert s["cf_position_vs_replacement"] <= s["cf_position"]


def test_tie_probability_at_zero_rate_matches_deterministic_result():
    legs = [{"venue": "H", "gf": 2, "ga": 1}, {"venue": "A", "gf": 1, "ga": 1}]
    tr = cl_results.tie_result
    assert rp.tie_advance_probability(legs, {}, 0.0, tr) == 1.0                    # 3-2 ADV
    assert rp.tie_advance_probability(legs, {"H": 1}, 0.0, tr) == 0.5              # 2-2, away 1-1 -> PENS
    assert rp.tie_advance_probability(legs, {"H": 2}, 0.0, tr) == 0.0              # 1-2 OUT
    assert 0.0 < rp.tie_advance_probability(legs, {"H": 2}, 0.3, tr) < 0.5
