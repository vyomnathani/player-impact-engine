"""
Points Added — attacking impact in the currency of league points.

Every other metric here is in goals/xG; this one converts a player's output into
*table points* and benchmarks it against a replacement attacker, so the headline
reads "player X added N points more than a median La Liga attacker would have".

Design choices (all driven by what 'impact on team results' should mean):

  * Minute-neutral valuation. A goal is worth winprob.points_value(margin): it
    depends ONLY on the scoreline it was scored at, never on the minute. An early
    go-ahead goal that wins a match 1-0 is weighed the same as a late one; a
    4-0 -> 5-0 padding goal is ~0. No late-goal premium.

  * Goals AND creation. A creator is credited for goals scored from his passes,
    not just his own finishes.

  * Striker quality counts. Creation is credited on REALISED assisted goals, so a
    creator served by a clinical finisher (Suarez) banks more points than one
    served by a wasteful one (Benzema) for the same chances. The finisher-neutral
    expectation (chance xG * points_value) is reported alongside; the gap is the
    teammate-finishing effect, expressed in points.

  * Points Above Replacement (PAR). The same goal+assist *volume*, produced by a
    median ("replacement") or 75th-pct ("elite") attacker over the player's
    minutes, priced at the league-average points-per-goal. PAR = player - that.

All functions are pure (frames/events in, numbers out) so the whole thing is
testable offline.
"""
from __future__ import annotations

import pandas as pd

from . import winprob, leverage, opponent_strength


# --------------------------------------------------------------- goals
def goal_points(events: list[dict], scorer_id: str) -> dict:
    """Points added by a player's own non-penalty goals, split by the game state
    they were scored in.

    Because the valuation is minute-neutral and outcome-INDEPENDENT, goals scored
    while trailing are fully credited whether or not the team went on to win: a
    goal at 2-0 down counts (points_value(-2)), the equaliser to 2-2 counts
    (points_value(-1)), and two goals in a 3-2 loss still score positive. The
    trailing/level/leading split makes that visible.

    `events` is a flat list from leverage.reconstruct_goal_events over the matches
    the player featured in (own goals and penalties are handled separately)."""
    rows = [(e["pre_margin"], winprob.points_value(e["pre_margin"])) for e in events
            if e["scorer_id"] == scorer_id and not e["is_penalty"] and not e["is_owngoal"]]
    total = float(sum(v for _, v in rows))
    trailing = float(sum(v for m, v in rows if m < 0))   # comeback / chasing goals
    level = float(sum(v for m, v in rows if m == 0))     # go-ahead / opening goals
    leading = float(sum(v for m, v in rows if m > 0))    # extending a lead
    return {
        "goals": len(rows),
        "points": round(total, 3),
        "points_per_goal": round(total / len(rows), 3) if rows else float("nan"),
        "goals_trailing": sum(1 for m, _ in rows if m < 0),
        "points_trailing": round(trailing, 3),
        "points_level": round(level, 3),
        "points_leading": round(leading, 3),
    }


# --------------------------------------------------------------- penalties
def _margin_at_shot(match_shots: pd.DataFrame, minute: int, side: str) -> int:
    """Scoreline margin (from `side`'s perspective) just before `minute`."""
    timeline = [(e["minute"], e["scoring_side"]) for e in leverage.reconstruct_goal_events(match_shots)]
    return _margin_before(timeline, minute, side)


def penalty_records(player_penalty_shots: pd.DataFrame, match_shots_by_id: dict) -> list[dict]:
    """For each penalty the player TOOK, look up the pre-penalty margin from its
    match replay. `match_shots_by_id` maps match_id -> that match's shot frame."""
    recs = []
    for _, ps in player_penalty_shots.iterrows():
        mdf = match_shots_by_id.get(ps["match_id"])
        if mdf is None:
            continue
        recs.append({
            "is_goal": bool(ps["is_goal"]),
            "xg": float(ps["xg"]),                       # Understat's per-penalty conversion baseline (~0.745)
            "pre_margin": _margin_at_shot(mdf, int(ps["minute"]), ps["team_side"]),
        })
    return recs


def penalty_points(penalties: list[dict], pens_won: list[dict] | None = None,
                   p_conv: float = 0.78) -> dict:
    """Penalty impact, valued as edge over an AVERAGE penalty taker (so a tap-in
    from the spot is worth far less than an open-play goal, but a miss is a real
    cost and a hard-won penalty is real value).

        scored -> +(1 - p) * points_value(margin)   (you beat the baseline)
        missed -> -p       * points_value(margin)   (you blew a high-% chance)
        won    -> +p       * points_value(margin)   (you created a ~p goal)

    `p_conv` is the baseline conversion of an average taker. Default 0.78 is the
    industry-standard penalty xG and the empirical ~77-78% conversion across the
    top European leagues (all takers) — verified against multiple sources — so the
    credit is value over a *typical* taker, not over these elite ones. Pass
    p_conv=None to fall back to each penalty's own Understat xG (~0.745).

    Understat carries no 'penalty won' field (and FBref's PKwon is gone), so
    `pens_won` (each {'pre_margin': int}) must be supplied externally; it defaults
    to none and is reported N/A.
    """
    def p_of(rec):
        return rec["xg"] if p_conv is None else p_conv

    scored = [p for p in penalties if p["is_goal"]]
    missed = [p for p in penalties if not p["is_goal"]]
    scored_pts = sum((1.0 - p_of(p)) * winprob.points_value(p["pre_margin"]) for p in scored)
    missed_pts = sum((0.0 - p_of(p)) * winprob.points_value(p["pre_margin"]) for p in missed)
    won_pts = sum(p_of(p) * winprob.points_value(p["pre_margin"]) for p in (pens_won or []))
    return {
        "p_conv": p_conv,
        "pens_taken": len(penalties),
        "pens_scored": len(scored),
        "pens_missed": len(missed),
        "pens_won": len(pens_won or []),
        "scored_points": round(scored_pts, 3),
        "missed_points": round(missed_pts, 3),
        "won_points": round(won_pts, 3),
        "net_points": round(scored_pts + missed_pts + won_pts, 3),
    }


def goal_points_opponent_adjusted(events: list[dict], scorer_id: str,
                                  ratings: dict, league_avg_by_season: dict) -> float:
    """Open-play goal points, each weighted by the defensive strength of the
    opponent it was scored against (goal vs a stingy defence > vs a leaky one)."""
    total = 0.0
    for e in events:
        if e["scorer_id"] == scorer_id and not e["is_penalty"] and not e["is_owngoal"]:
            opp = e["away_team"] if e["scoring_side"] == "h" else e["home_team"]
            factor = opponent_strength.defensive_factor(
                ratings, e["season"], opp, league_avg_by_season.get(e["season"], float("nan")))
            total += winprob.points_value(e["pre_margin"]) * factor
    return round(total, 3)


def league_points_per_goal(events: list[dict]) -> float:
    """Average points_value over all real goals (both teams) in `events` — the
    value of a 'typical' goal, used to price replacement-level volume. This is an
    estimate from the supplied match sample; a fuller league sample tightens it."""
    vals = [winprob.points_value(e["pre_margin"]) for e in events if not e["is_owngoal"]]
    return float(sum(vals) / len(vals)) if vals else float("nan")


# --------------------------------------------------------------- creation
def _margin_before(timeline: list[tuple[int, str]], minute: int, side: str) -> int:
    """Scoreline margin (from `side`'s perspective) just before `minute`, given a
    timeline of (minute, scoring_side) goal events."""
    same = sum(1 for m, s in timeline if m < minute and s == side)
    opp = sum(1 for m, s in timeline if m < minute and s != side)
    return same - opp


def creation_points(team_shots: pd.DataFrame, creator_name: str) -> dict:
    """Points a creator added via the chances he set up.

      realized_points : Σ points_value(margin) over goals ACTUALLY scored from his
                        passes — embeds who finished them (striker quality).
      neutral_points  : Σ chance_xg * points_value(margin) over ALL his chances —
                        what a league-average finisher would have yielded.
      striker_quality_effect = realized - neutral
                        > 0 : his finishers beat the chances (a Suarez)
                        < 0 : they wasted them (a Benzema)

    Needs the creator's TEAM shot data (every team player's shots), because the
    `player_assisted` field lives on the shooter's row.
    """
    realized = neutral = 0.0
    chances = assisted_goals = 0
    if team_shots.empty:
        return {"chances": 0, "assisted_goals": 0, "realized_points": 0.0,
                "neutral_points": 0.0, "striker_quality_effect": 0.0}

    for _, mdf in team_shots.groupby("match_id"):
        events = leverage.reconstruct_goal_events(mdf)
        timeline = [(e["minute"], e["scoring_side"]) for e in events]

        # realized: goals actually scored off this creator's passes
        for e in events:
            if e["assister"] == creator_name and not e["is_penalty"] and not e["is_owngoal"]:
                realized += winprob.points_value(e["pre_margin"])
                assisted_goals += 1

        # neutral: every chance he created, valued at its xG and game state
        chs = mdf[(mdf["player_assisted"] == creator_name) & (~mdf["is_penalty"])]
        for _, sh in chs.iterrows():
            margin = _margin_before(timeline, int(sh["minute"]), sh["team_side"])
            neutral += float(sh["xg"]) * winprob.points_value(margin)
            chances += 1

    return {
        "chances": chances,
        "assisted_goals": assisted_goals,
        "realized_points": round(realized, 3),
        "neutral_points": round(neutral, 3),
        "striker_quality_effect": round(realized - neutral, 3),
    }


# --------------------------------------------------- teammate-adjusted (own contribution)
def _assisted(value) -> bool:
    return value is not None and str(value).strip() not in ("", "None", "nan", "<NA>")


def shots_with_margin(player_shots: pd.DataFrame, match_shots_by_id: dict) -> list[dict]:
    """Attach pre-shot scoreline margin + assisted flag to each non-penalty shot."""
    out = []
    for _, s in player_shots.iterrows():
        if s["is_penalty"]:
            continue
        mdf = match_shots_by_id.get(s["match_id"])
        if mdf is None:
            continue
        out.append({
            "is_goal": bool(s["is_goal"]),
            "xg": float(s["xg"]),
            "pre_margin": _margin_at_shot(mdf, int(s["minute"]), s["team_side"]),
            "assisted": _assisted(s["player_assisted"]),
        })
    return out


def finishing_value(shots: list[dict]) -> float:
    """Σ (goal − xG)·points_value(margin) over the player's shots — his OWN
    finishing skill expressed in points, independent of who created the chance."""
    return float(sum(((1.0 if s["is_goal"] else 0.0) - s["xg"]) * winprob.points_value(s["pre_margin"])
                     for s in shots))


def teammate_adjusted_points(shots: list[dict], creation_for_others_value: float,
                             creator_share: float = 1.0) -> dict:
    """Credit the player for his own contribution to each goal, with a tunable
    split of a CHANCE's value between the passer (on-ball creation) and the
    shooter (off-ball movement to get into the position).

    A goal of pre-shot xG q at game-state value pv decomposes as:
      finishing      = (goal − q)·pv                 -> always to the shooter
      chance value   = q·pv, split:
          creator_share·q·pv      -> the passer (on-ball creation)
          (1−creator_share)·q·pv  -> the shooter (getting into the position)

      self-created shots -> full realised value (he is passer AND shooter)
      assisted-to-him    -> finishing + (1−creator_share) of the chance (his
                            positioning is rewarded instead of given wholly to
                            the team-mate who passed)
      chances for others -> creator_share of their xG value

    creator_share=1.0 credits all chance value to the passer (rewards a pure
    on-ball creator like Messi); lower values reward the shooter's movement
    (a poacher like Ronaldo). It is an assumption, not measurable from shot data,
    so the headline is reported across a range.
    """
    self_shots = [s for s in shots if not s["assisted"]]
    asst_shots = [s for s in shots if s["assisted"]]
    self_value = sum((1.0 if s["is_goal"] else 0.0) * winprob.points_value(s["pre_margin"]) for s in self_shots)
    asst_fin = sum(((1.0 if s["is_goal"] else 0.0) - s["xg"]) * winprob.points_value(s["pre_margin"]) for s in asst_shots)
    asst_chance = sum(s["xg"] * winprob.points_value(s["pre_margin"]) for s in asst_shots)
    positioning = (1.0 - creator_share) * asst_chance
    creation = creator_share * creation_for_others_value
    return {
        "creator_share": creator_share,
        "self_created_value": round(self_value, 3),
        "assisted_finishing_value": round(asst_fin, 3),
        "assisted_chance_value": round(asst_chance, 3),
        "positioning_value": round(positioning, 3),
        "creation_for_others": round(creation, 3),
        "teammate_adjusted_open_play": round(self_value + asst_fin + positioning + creation, 3),
        "n_self_shots": len(self_shots),
        "n_assisted_shots": len(asst_shots),
    }


def cast_quality(team_shots: pd.DataFrame, player_name: str, team_title: str) -> dict:
    """Supporting-cast output: goals / npxG / chances-created by EVERYONE on the
    team except the player — 'how good are his team-mates in general', the
    playstyle-independent read on team-mate quality. (team_shots holds both teams'
    shots, so first restrict to the team's own.)"""
    tnp = team_shots[~team_shots["is_penalty"]]
    own = tnp[(((tnp["team_side"] == "h") & (tnp["home_team"] == team_title)) |
               ((tnp["team_side"] == "a") & (tnp["away_team"] == team_title)))]
    cast = own[own["player"] != player_name]
    cast_created = own[own["player_assisted"].apply(_assisted) & (own["player_assisted"] != player_name)]
    return {
        "cast_goals": int(cast["is_goal"].sum()),
        "cast_npxg": round(float(cast["xg"].sum()), 1),
        "cast_chances_xg": round(float(cast_created["xg"].sum()), 1),   # xA created by team-mates
        "player_goals": int(own[(own["player"] == player_name) & own["is_goal"]].shape[0]),
    }


def teammate_context(player_shots: pd.DataFrame, team_shots: pd.DataFrame, player_name: str) -> dict:
    """How much team-mate help the player got, and how self-reliant he was — the
    inputs for judging 'is this player boosted by better team-mates?'."""
    his = player_shots[~player_shots["is_penalty"]]
    serviced = his["player_assisted"].apply(_assisted)
    service_xg = float(his[serviced]["xg"].sum())          # chances team-mates created FOR him
    self_xg = float(his[~serviced]["xg"].sum())            # chances he created himself
    his_xg = float(his["xg"].sum())

    tnp = team_shots[~team_shots["is_penalty"]]
    team_xg = float(tnp["xg"].sum())
    team_chance_xg = float(tnp[tnp["player_assisted"].apply(_assisted)]["xg"].sum())
    his_creation_xg = float(tnp[tnp["player_assisted"] == player_name]["xg"].sum())
    return {
        "service_received_xg": round(service_xg, 2),
        "self_created_xg": round(self_xg, 2),
        "self_created_share": round(self_xg / his_xg, 3) if his_xg else float("nan"),
        "share_of_team_shot_xg": round(his_xg / team_xg, 3) if team_xg else float("nan"),
        "share_of_team_creation": round(his_creation_xg / team_chance_xg, 3) if team_chance_xg else float("nan"),
    }


# --------------------------------------------------------------- replacement / PAR
def replacement_points(npg90: float, ast90: float, minutes: float, points_per_goal: float) -> float:
    """Points a player producing these per-90 goal+assist rates would add over
    `minutes`, each goal/assist priced at the league-average points-per-goal."""
    return float((npg90 + ast90) * points_per_goal * minutes / 90.0)


def points_above(player_points: float, dist: pd.DataFrame, minutes: float,
                 points_per_goal: float, q: float = 0.5) -> dict:
    """Player points minus what a q-quantile attacker would add over the same
    minutes. q=0.5 -> 'above replacement'; q=0.75 -> 'above elite'."""
    npg90_q = float(dist["npg90"].quantile(q))
    ast90_q = float(dist["ast90"].quantile(q))
    repl = replacement_points(npg90_q, ast90_q, minutes, points_per_goal)
    return {
        "quantile": q,
        "repl_npg90": round(npg90_q, 3),
        "repl_ast90": round(ast90_q, 3),
        "replacement_points": round(repl, 3),
        "points_above_replacement": round(player_points - repl, 3),
    }
