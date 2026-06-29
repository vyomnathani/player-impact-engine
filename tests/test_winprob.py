"""pytest suite for the win-probability / leverage model. Run: pytest -q"""
import math
import pytest

from mri import winprob as wp


def approx(a, b, tol=1e-9):
    return abs(a - b) <= tol


def test_full_time_limits():
    assert approx(wp.win_prob(1, 0), 1.0)
    assert approx(wp.win_prob(0, 0), 0.0)
    assert approx(wp.win_prob(-1, 0), 0.0)


def test_probabilities_sum_to_one():
    for d in range(-2, 3):
        for t in (0, 30, 60, 89):
            assert approx(sum(wp.outcome_probabilities(d, 90 - t)), 1.0, 1e-9)


@pytest.mark.parametrize("t", [0, 15, 45, 75, 89])
@pytest.mark.parametrize("d", range(-3, 4))
def test_winprob_monotonic_in_margin(d, t):
    assert wp.win_prob(d + 1, t) >= wp.win_prob(d, t) - 1e-12


@pytest.mark.parametrize("t", [5, 25, 55, 80, 89])
@pytest.mark.parametrize("d", range(-3, 4))
def test_scoring_never_lowers_winprob(d, t):
    assert wp.wpa_for_goal(d, t) >= -1e-12


def test_garbage_time_goal_is_worthless():
    assert wp.wpa_for_goal(3, 85, "win") < 0.01


def test_late_go_ahead_is_huge():
    assert wp.wpa_for_goal(0, 85, "win") > 0.40


def test_late_equaliser_worth_about_a_point():
    assert wp.wpa_for_goal(-1, 85, "xpts") > 0.60


def test_diminishing_returns():
    assert wp.wpa_for_goal(0, 80, "win") > wp.wpa_for_goal(3, 80, "win")


@pytest.mark.parametrize("t", [10, 45, 80])
@pytest.mark.parametrize("d", range(-3, 4))
def test_home_away_symmetry(d, t):
    home_win = wp.outcome_probabilities(d, t)[0]
    away_loss = wp.outcome_probabilities(-d, t)[2]
    assert approx(home_win, away_loss, 1e-9)
