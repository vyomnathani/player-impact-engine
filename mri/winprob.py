"""
In-game win-probability model used to weight goals by leverage.

The model is deliberately *context-neutral*: it answers "for a generic match,
how much did this goal change the scoring team's probability of winning?".
That is exactly what a leverage index should be (cf. baseball's generic WPA by
base-out-score-inning state) -- you do not want a 4-0 garbage-time tap-in to be
worth as much as a 1-1 equalizer in the 88th, and you do not want the answer to
depend on which specific opponent was on the pitch.

Mechanics (a thin live Dixon-Coles / bivariate-Poisson approximation):
  - At minute t with the scoring team leading by `margin` goals (can be < 0),
    model each team's remaining goals as Poisson with rate scaled by the
    fraction of the match left:  lambda_rem = lambda_full * (minutes_left / 90).
  - Convolve the two remaining-goal distributions to get the distribution of the
    final margin, then read off P(win), P(draw), P(loss) for the scoring team.
  - Win-probability added (WPA) of a goal = WP(margin+1, t) - WP(margin, t).

By default both teams use the same league-average goal rate, so WP depends only
on (margin, minute). You can pass asymmetric rates if you ever want a
team-strength-adjusted version -- the code supports it, the headline does not use
it (keeping the leverage index clean and comparable across both players).
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

# La Liga averaged ~2.6-2.7 goals per game over 2014-2018 -> ~1.35 per team.
DEFAULT_LAMBDA = 1.35
MAX_GOALS = 15          # remaining-goals support; 15 is far into the tail
FULL_MATCH = 90.0


def _poisson_pmf(lmbda: float, kmax: int = MAX_GOALS) -> np.ndarray:
    """Poisson pmf over k = 0..kmax, with leftover tail mass folded into kmax."""
    ks = np.arange(0, kmax + 1)
    if lmbda <= 0:
        p = np.zeros(kmax + 1)
        p[0] = 1.0
        return p
    log_fact = np.array([math.lgamma(k + 1) for k in ks])
    logp = -lmbda + ks * math.log(lmbda) - log_fact
    p = np.exp(logp)
    p[-1] += max(0.0, 1.0 - p.sum())   # keep it a proper distribution
    return p


@lru_cache(maxsize=20000)
def outcome_probabilities(
    margin: int,
    minutes_remaining: float,
    lambda_for: float = DEFAULT_LAMBDA,
    lambda_against: float = DEFAULT_LAMBDA,
    full_match: float = FULL_MATCH,
    kmax: int = MAX_GOALS,
) -> tuple[float, float, float]:
    """(P(win), P(draw), P(loss)) for the team currently ahead by `margin`."""
    frac = max(0.0, minutes_remaining) / full_match
    pf = _poisson_pmf(lambda_for * frac, kmax)
    pa = _poisson_pmf(lambda_against * frac, kmax)

    p_win = p_draw = p_loss = 0.0
    for a in range(kmax + 1):
        pa_row = pf[a]
        if pa_row == 0.0:
            continue
        for b in range(kmax + 1):
            pr = pa_row * pa[b]
            final = margin + a - b
            if final > 0:
                p_win += pr
            elif final == 0:
                p_draw += pr
            else:
                p_loss += pr
    return p_win, p_draw, p_loss


def win_prob(margin: int, minutes_remaining: float, **kw) -> float:
    return outcome_probabilities(margin, minutes_remaining, **kw)[0]


def expected_points(margin: int, minutes_remaining: float, **kw) -> float:
    """3*P(win) + 1*P(draw): captures the value of *equalisers*, which pure
    win-probability understates (a late equaliser may not win the game but is
    worth ~a point)."""
    w, d, _ = outcome_probabilities(margin, minutes_remaining, **kw)
    return 3.0 * w + 1.0 * d


def wpa_for_goal(pre_margin: int, minute: float, value: str = "win", **kw) -> float:
    """Leverage of a goal: the swing it produces for the scoring team.

    value="win"  -> change in P(win)        (impact on *winning*, the headline)
    value="xpts" -> change in expected pts  (credits late equalisers properly)

    NOTE: this is the *time-dependent* in-game leverage index (a late goal swings
    more than an early one). For a points-currency impact metric that deliberately
    does NOT reward lateness, use points_value() below.
    """
    m_rem = max(0.0, FULL_MATCH - minute)
    if value == "win":
        f = win_prob
    elif value == "xpts":
        f = expected_points
    else:
        raise ValueError("value must be 'win' or 'xpts'")
    return f(pre_margin + 1, m_rem, **kw) - f(pre_margin, m_rem, **kw)


@lru_cache(maxsize=4096)
def expected_final_points(margin: int, **kw) -> float:
    """Minute-NEUTRAL expected league points for a team that is `margin` goals
    ahead, evaluated as if a full match remained.

    This is the building block for a points-currency impact metric that values a
    goal by *how decisive the scoreline it produced is* and NOT by *when* it was
    scored. A team that goes 1-0 up in the 5th minute and one that goes 1-0 up in
    the 85th are both, on average, in the same league position from that goal --
    so the goal is worth the same. (Contrast wpa_for_goal, which is larger for the
    late goal.)
    """
    w, d, _ = outcome_probabilities(margin, FULL_MATCH, **kw)
    return 3.0 * w + 1.0 * d


def points_value(pre_margin: int, **kw) -> float:
    """Expected league points a (non-penalty) goal adds, as a function ONLY of the
    margin it was scored at -- no minute term, so no late-goal premium.

      pre_margin =  0 (go-ahead)   -> large  (~0.7: turns a coin-flip into a lead)
      pre_margin = -1 (equaliser)  -> large  (rescues a likely loss)
      pre_margin >= +2 (padding)   -> ~0     (already winning; garbage-time)

    An early go-ahead goal that holds up for a 1-0 win is therefore weighed the
    same as a late one -- exactly the "a game-winner is a game-winner" intent --
    while a 4-0 -> 5-0 tap-in is still ~0. This is the EXPECTED value of such a
    goal (not every 1-0 lead holds); the realised, outcome-conditioned value is a
    separate, higher-variance view.
    """
    return expected_final_points(pre_margin + 1, **kw) - expected_final_points(pre_margin, **kw)
