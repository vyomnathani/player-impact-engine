"""
Realised decisiveness across ALL competitions — no xG/xA, just actual goals and
how much they swung real results, then weighted by competition, stage and
opponent, and tied back to actual trophy outcomes.

Source: public goal logs (azminewasi "<player> Club Goals" datasets), which carry
per goal: Season, Competition, Matchday (stage), Opponent, Result (final), Minute,
At_score (running scoreline AFTER the goal, club first), Goal_assist.

Decisiveness of a goal = points_value(margin it was scored at), the same
minute-neutral league-points swing used elsewhere, but on the realised running
score from At_score rather than xG. It is then multiplied by:
  * COMPETITION weight   (a CL goal counts far more than a league goal)
  * STAGE weight         (final > semi > QF > R16 > group; group dead-rubbers low)
  * OPPONENT weight       (a heavyweight opponent counts more than a minnow)

The weights are explicit ASSUMPTIONS (the user's brief), tunable in one place.
The opponent tier is a coarse proxy for "how strong/prestigious" — it does NOT
capture year-specific title-favourite odds (not available free).
"""
from __future__ import annotations

import pandas as pd

from . import winprob

WINDOW = {"14/15", "15/16", "16/17", "17/18"}

# Combined competition x stage weight: a goal is worth more deeper in a knockout,
# and far more in the Champions League. Anchored to the brief: La Liga = 1.0; a
# Copa del Rey FINAL = 2.0 (= 2x La Liga); CL rises group->final; the other cups
# start much lower and stay lower overall.
COMP_STAGE_WEIGHT = {
    "LaLiga": {"_default": 1.0},
    "UEFA Champions League": {
        "Group Stage": 1.0, "Round of 16": 1.5, "Quarter-Finals": 2.0,
        "Semi-Finals": 2.6, "Final": 3.2, "_default": 1.0},
    "Copa del Rey": {
        "Round of 16": 0.5, "Quarter-Finals": 0.9, "Semi-Finals": 1.4,
        "Final": 2.0, "_default": 0.6},
    "Supercopa": {"_default": 1.3},          # domestic super cup (one/two-legged final)
    "UEFA Super Cup": {"_default": 1.7},     # European trophy, one-off final
    "FIFA Club World Cup": {"Final": 1.7, "Semi-Finals": 1.1, "_default": 1.3},
}


def comp_stage_weight(competition: str, canon_stage: str) -> float:
    t = COMP_STAGE_WEIGHT.get(competition, {"_default": 1.0})
    return t.get(canon_stage, t["_default"])


# International competition x stage weights, on the SAME scale as the club table
# (domestic league = 1.0, Champions League final = 3.2). These encode explicit,
# tunable user directives, defensible from first principles:
#   * World Cup > Champions League final: the World Cup is every 4 years (~7 games
#     to win) vs the CL every year (~13 games) -- a rarity premium.
#   * Euro > Copa America at every stage (an explicit stance on tournament depth).
#   * ladder descends by round; qualifiers ~ a league goal; friendlies low-stakes.
INTL_COMP_STAGE_WEIGHT = {
    "World Cup": {"Final": 5.0, "Semi-Finals": 4.0, "Quarter-Finals": 3.2,
                  "Round of 16": 2.4, "Group Stage": 1.6, "_default": 1.6},
    "European Championship": {"Final": 4.2, "Semi-Finals": 3.4, "Quarter-Finals": 2.7,
                              "Round of 16": 2.0, "Group Stage": 1.3, "_default": 1.3},
    "Copa America": {"Final": 3.0, "Semi-Finals": 2.4, "Quarter-Finals": 1.9,
                     "Group Stage": 1.1, "_default": 1.1},
    "UEFA Nations League": {"Final": 2.0, "Semi-Finals": 1.6, "Third Place": 1.2,
                            "Group Stage": 1.0, "_default": 1.0},
    "Confederations Cup": {"Final": 2.0, "Semi-Finals": 1.6, "Group Stage": 1.3, "_default": 1.3},
    "WC Qualifier": {"_default": 1.0},
    "Euro Qualifier": {"_default": 0.8},
    "Friendly": {"_default": 0.3},
}


def intl_comp_stage_weight(competition: str, stage: str) -> float:
    t = INTL_COMP_STAGE_WEIGHT.get(competition, {"_default": 1.0})
    return t.get(_canon_stage(stage), t["_default"])


PENALTY_P_CONV = 0.78   # baseline conversion; a scored penalty is credited (1 - p_conv) of the swing


def is_penalty(goal_type) -> bool:
    return "penalt" in str(goal_type).strip().lower()


def goal_type_multiplier(goal_type, p_conv: float = PENALTY_P_CONV) -> float:
    """Open play / header / free kick = 1.0; a penalty is credited only at its edge
    over an average taker (so an open-play goal counts far more than a penalty, even
    on the biggest stage)."""
    return (1.0 - p_conv) if is_penalty(goal_type) else 1.0
# the public logs use inconsistent stage labels ("last 16", lowercase "final", ...)
STAGE_ALIAS = {
    "last 16": "Round of 16", "round of 16": "Round of 16", "last16": "Round of 16",
    "quarter-finals": "Quarter-Finals", "quarter finals": "Quarter-Finals",
    "semi-finals": "Semi-Finals", "semi finals": "Semi-Finals",
    "final": "Final", "group stage": "Group Stage",
}


def _canon_stage(m) -> str:
    return STAGE_ALIAS.get(str(m).strip().lower(), str(m))
ASSIST_WEIGHT = 0.75   # an assist is credited 75% of the swing of the goal it creates

# League quality coefficients (UEFA-coefficient era ranking) — used to weight a
# goal/assist by how strong the OPPONENT's league was. The user's brief: Ligue 1
# rates below the Premier League; Bundesliga (Bayern) above Ligue 1 (PSG).
LEAGUE_COEF = {
    "Premier League": 1.00, "LaLiga": 1.00, "Bundesliga": 0.95, "Serie A": 0.90,
    "Ligue 1": 0.80, "Primeira Liga": 0.72, "Eredivisie": 0.70, "Russian PL": 0.70,
    "Scottish PL": 0.55, "Super League Greece": 0.55, "Ukrainian PL": 0.62,
    "Allsvenskan": 0.50, "Swiss SL": 0.55, "First League (BUL)": 0.45, "Cypriot First": 0.45,
}
# Champions-League opponents in the window -> their domestic league.
CL_OPPONENT_LEAGUE = {
    "Arsenal FC": "Premier League", "Chelsea FC": "Premier League", "Liverpool FC": "Premier League",
    "Manchester City": "Premier League", "Tottenham Hotspur": "Premier League",
    "Atletico de Madrid": "LaLiga", "Bayern Munich": "Bundesliga", "Borussia Dortmund": "Bundesliga",
    "Bayer 04 Leverkusen": "Bundesliga", "Borussia Mönchengladbach": "Bundesliga",
    "FC Schalke 04": "Bundesliga", "VfL Wolfsburg": "Bundesliga", "Juventus FC": "Serie A",
    "AS Roma": "Serie A", "Paris Saint-Germain": "Ligue 1", "Sporting CP": "Primeira Liga",
    "Ajax Amsterdam": "Eredivisie", "Shakhtar Donetsk": "Ukrainian PL", "Celtic FC": "Scottish PL",
    "Olympiacos Piraeus": "Super League Greece", "Malmö FF": "Allsvenskan", "FC Basel 1893": "Swiss SL",
    "Ludogorets Razgrad": "First League (BUL)", "APOEL Nicosia": "Cypriot First",
}
# La Liga opponent name (goal log) -> Understat standings title, incl. mojibake variants.
LALIGA_ALIAS = {
    "Athletic Bilbao": "Athletic Club", "Atletico de Madrid": "Atletico Madrid",
    "CA Osasuna": "Osasuna", "CD Leganes": "Leganes", "Celta de Vigo": "Celta Vigo",
    "Córdoba CF": "Cordoba", "CÃ³rdoba CF": "Cordoba", "Deportivo Alaves": "Alaves",
    "Deportivo de La Coruña": "Deportivo La Coruna", "Deportivo de La CoruÃ±a": "Deportivo La Coruna",
    "Deportivo de La Coruaa": "Deportivo La Coruna", "Elche CF": "Elche", "Getafe CF": "Getafe",
    "Girona FC": "Girona", "Granada CF": "Granada", "Levante UD": "Levante", "Malaga CF": "Malaga",
    "RCD Espanyol Barcelona": "Espanyol", "Rayo Vallecano": "Rayo Vallecano",
    "Real Betis Balompie": "Real Betis", "SD Eibar": "Eibar", "Sevilla FC": "Sevilla",
    "Sporting Gijón": "Sporting Gijon", "Sporting GijÃ³n": "Sporting Gijon",
    "UD Almeria": "Almeria", "UD Almera": "Almeria", "UD Las Palmas": "Las Palmas",
    "Valencia CF": "Valencia", "Villarreal CF": "Villarreal", "Real Madrid": "Real Madrid",
    "FC Barcelona": "Barcelona", "Real Sociedad": "Real Sociedad",
}


# Champions-League opponents -> (league for its coefficient, Understat standings
# title) so we can read their domestic finishing position that season.
CL_OPPONENT_DOMESTIC = {
    "Arsenal FC": ("Premier League", "Arsenal"), "Chelsea FC": ("Premier League", "Chelsea"),
    "Liverpool FC": ("Premier League", "Liverpool"), "Manchester City": ("Premier League", "Manchester City"),
    "Tottenham Hotspur": ("Premier League", "Tottenham"), "Atletico de Madrid": ("LaLiga", "Atletico Madrid"),
    "Bayern Munich": ("Bundesliga", "Bayern Munich"), "Borussia Dortmund": ("Bundesliga", "Borussia Dortmund"),
    "Bayer 04 Leverkusen": ("Bundesliga", "Bayer Leverkusen"),
    "Borussia Mönchengladbach": ("Bundesliga", "Borussia M.Gladbach"),
    "FC Schalke 04": ("Bundesliga", "Schalke 04"), "VfL Wolfsburg": ("Bundesliga", "Wolfsburg"),
    "Juventus FC": ("Serie A", "Juventus"), "AS Roma": ("Serie A", "Roma"),
    "Paris Saint-Germain": ("Ligue 1", "Paris Saint Germain"),
}


def position_weight(pos: int) -> float:
    """Banded by finishing position: champion highest, then 2nd-5th, 6th-10th,
    11th-15th, then the rest."""
    if pos <= 1:
        return 1.5
    if pos <= 5:
        return 1.3
    if pos <= 10:
        return 1.0
    if pos <= 15:
        return 0.8
    return 0.6


def opponent_weight(competition: str, opponent: str, season: str, positions: dict) -> float:
    """Opponent quality = banded finishing position x league-quality coefficient.
    La Liga (and Copa vs La Liga clubs): their La Liga finish. CL/European
    opponents: their domestic finish (big-5, ingested) x league coef. Falls back
    to league coef when the standing isn't available."""
    opp = str(opponent)
    title = LALIGA_ALIAS.get(opp)                       # La Liga / Spanish-cup opponent
    if title and (season, title) in positions:
        return position_weight(positions[(season, title)])      # La Liga coef = 1.0
    if opp in CL_OPPONENT_DOMESTIC:                     # CL opponent from a big-5 league
        league, t = CL_OPPONENT_DOMESTIC[opp]
        pos = positions.get((season, t))
        return (position_weight(pos) if pos else 1.3) * LEAGUE_COEF.get(league, 0.7)
    league = CL_OPPONENT_LEAGUE.get(opp)               # smaller-league CL opponent (no standings)
    return 1.2 * LEAGUE_COEF[league] if league in LEAGUE_COEF else 0.8


def _parse_score(s) -> tuple[int, int] | None:
    try:
        a, b = str(s).split(":")
        return int(a), int(b)
    except (ValueError, AttributeError):
        return None


def _club_opp(score_str, venue) -> tuple[int, int] | None:
    """Scores are recorded home:away. Return (club, opponent) using the venue."""
    p = _parse_score(score_str)
    if p is None:
        return None
    home, away = p
    return (home, away) if venue == "H" else (away, home)


def normalize_goals(df: pd.DataFrame, positions: dict | None = None) -> pd.DataFrame:
    """Filter to the window and add margin / decisiveness / weight columns.
    `positions` maps (season, Understat title) -> La Liga finishing position."""
    positions = positions or {}
    df = df[df["Season"].isin(WINDOW)].copy()
    df["competition"] = df["Competition"].replace({"Champions League": "UEFA Champions League"})
    co = [_club_opp(a, v) for a, v in zip(df["At_score"], df["Venue"])]
    df = df[[c is not None for c in co]].copy()
    co = [c for c in co if c is not None]
    df["club_score"] = [c for c, _ in co]
    df["opp_score"] = [o for _, o in co]
    df["pre_margin"] = df["club_score"] - 1 - df["opp_score"]    # his goal added 1 to club
    df["decisiveness"] = df["pre_margin"].map(winprob.points_value)
    df["comp_stage_w"] = [comp_stage_weight(c, _canon_stage(m))
                          for c, m in zip(df["competition"], df["Matchday"])]
    df["opp_w"] = [opponent_weight(c, o, s, positions)
                   for c, o, s in zip(df["competition"], df["Opponent"], df["Season"])]
    types = df["Type"] if "Type" in df.columns else pd.Series([""] * len(df), index=df.index)
    df["type_mult"] = [goal_type_multiplier(t) for t in types]
    df["weighted"] = df["decisiveness"] * df["comp_stage_w"] * df["opp_w"] * df["type_mult"]
    return df


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Per-competition: goals, raw decisiveness, weighted decisiveness."""
    g = (df.groupby("competition")
           .agg(goals=("decisiveness", "size"),
                decisiveness=("decisiveness", "sum"),
                weighted=("weighted", "sum"))
           .round(2)
           .sort_values("weighted", ascending=False))
    return g


# ----------------------------------------------------- La Liga trophy counterfactual
def _match_points(gf: int, ga: int) -> int:
    return 3 if gf > ga else (1 if gf == ga else 0)


def laliga_points_added(df: pd.DataFrame) -> dict:
    """Realised league points his GOALS added: per match, remove his goals and
    recompute the result; sum the points difference. Grouped by (season, matchday,
    opponent, result) which uniquely identifies a league match."""
    ll = df[df["competition"] == "LaLiga"]
    per_season = {}
    for season, s in ll.groupby("Season"):
        added = 0
        for _, m in s.groupby(["Matchday", "Opponent", "Result"]):
            co = _club_opp(m.iloc[0]["Result"], m.iloc[0]["Venue"])
            if co is None:
                continue
            gf, ga = co
            his = len(m)                       # his goals in this match
            added += _match_points(gf, ga) - _match_points(max(0, gf - his), ga)
        per_season[season] = added
    return per_season


def trophy_counterfactual(points_by_team: dict, team_title: str, points_added: int) -> dict:
    def table(pts):
        return sorted(pts.items(), key=lambda kv: (-kv[1], kv[0]))

    def pos(tbl):
        return next(i for i, (t, _) in enumerate(tbl, 1) if t == team_title)

    actual_pts = points_by_team[team_title]
    actual = table(points_by_team)
    actual_pos = pos(actual)
    cf = dict(points_by_team)
    cf[team_title] = actual_pts - points_added
    cf_pos = pos(table(cf))
    runner_up = actual[1][1] if actual_pos == 1 and len(actual) > 1 else None
    champ = actual[0][1]
    return {
        "actual_position": actual_pos, "actual_points": actual_pts,
        "points_added": points_added, "cf_points": actual_pts - points_added,
        "cf_position": cf_pos, "positions_dropped": cf_pos - actual_pos,
        "title_margin_over_2nd": (actual_pts - runner_up) if runner_up is not None else None,
        "deficit_to_champion": (champ - actual_pts) if actual_pos > 1 else 0,
    }


# assists per competition, window totals (Opta, via messivsronaldo.app — La Liga
# figures cross-check Understat exactly: Messi 55, Ronaldo 38).
ASSIST_COUNTS = {
    "Messi":   {"LaLiga": 55, "UEFA Champions League": 10, "cups": 19},
    "Ronaldo": {"LaLiga": 38, "UEFA Champions League": 15, "cups": 2},
}
PLAYERS = {  # name -> (goal csv, La Liga title in standings, Understat team code)
    "Messi": ("data/raw/messi_goals.csv", "Barcelona", "Barcelona"),
    "Ronaldo": ("data/raw/ronaldo_goals.csv", "Real Madrid", "Real_Madrid"),
}
_SEASON_OF = {"2014": "14/15", "2015": "15/16", "2016": "16/17", "2017": "17/18"}
_CUPS = {"Copa del Rey", "Supercopa", "UEFA Super Cup", "FIFA Club World Cup"}


def laliga_positions(tables: dict) -> dict:
    """{season: {title: points}} -> {(season, title): final position}."""
    out = {}
    for season, pts in tables.items():
        for i, (team, _) in enumerate(sorted(pts.items(), key=lambda kv: -kv[1]), 1):
            out[(season, team)] = i
    return out


def combined_swing(df: pd.DataFrame, assists: dict) -> dict:
    """Weighted goals (all comps) + weighted assists (counts x the competition's
    average weighted-goal value x ASSIST_WEIGHT)."""
    goals_w = df.groupby(df["competition"].where(~df["competition"].isin(_CUPS), "cups"))["weighted"]
    by = {c: {"goals": int(n), "goal_pts": round(s, 1)}
          for c, (s, n) in goals_w.agg(["sum", "size"]).iterrows()}
    total = 0.0
    for comp, a in assists.items():
        avg = (by.get(comp, {}).get("goal_pts", 0) / by[comp]["goals"]) if by.get(comp, {}).get("goals") else 0.0
        a_pts = a * avg * ASSIST_WEIGHT
        by.setdefault(comp, {"goals": 0, "goal_pts": 0.0})
        by[comp]["assists"] = a
        by[comp]["assist_pts"] = round(a_pts, 1)
    for comp in by:
        by[comp].setdefault("assists", 0)
        by[comp].setdefault("assist_pts", 0.0)
        total += by[comp]["goal_pts"] + by[comp]["assist_pts"]
    return {"by_competition": by, "combined_swing": round(total, 1)}


def main():
    from . import ingest, schema   # I/O layer, kept out of the pure core
    tables = {}
    for start, season in _SEASON_OF.items():
        d = ingest.league_team_data(start)
        tables[season] = {t["title"]: sum(int(m["pts"]) for m in t["history"]) for t in d.values()}
    positions = laliga_positions(tables)
    # big-5 standings too, for Champions League opponents' domestic finish
    for code in ("EPL", "Bundesliga", "Serie_A", "Ligue_1"):
        for start, season in _SEASON_OF.items():
            d = ingest.league_team_data(start, league=code)
            pts = {t["title"]: sum(int(m["pts"]) for m in t["history"]) for t in d.values()}
            for i, (team, _) in enumerate(sorted(pts.items(), key=lambda kv: -kv[1]), 1):
                positions[(season, team)] = i

    print("WEIGHTS — every goal's value = decisiveness x comp_stage x opponent; assist x0.75\n")
    print("  competition x stage (deeper rounds & bigger competitions weigh more):")
    for comp, st in COMP_STAGE_WEIGHT.items():
        print(f"    {comp:<24} {st}")
    print("  opponent: finishing-position band (1st 1.5 / 2-5 1.3 / 6-10 1.0 / 11-15 0.8 / rest 0.6)")
    print(f"            x league coef {LEAGUE_COEF}\n")

    norm = {n: normalize_goals(pd.read_csv(p), positions) for n, (p, _, _) in PLAYERS.items()}

    print("COMBINED WEIGHTED SWING — all competitions, goals + assists\n")
    for name in PLAYERS:
        cs = combined_swing(norm[name], ASSIST_COUNTS[name])
        print(f"== {name}:  COMBINED SWING = {cs['combined_swing']} ==")
        for comp, b in sorted(cs["by_competition"].items(), key=lambda kv: -(kv[1]["goal_pts"] + kv[1]["assist_pts"])):
            print(f"   {comp:<24} goals {b['goals']:>3} -> {b['goal_pts']:>5} pts | "
                  f"assists {b['assists']:>2} -> {b['assist_pts']:>4} pts")
        print()

    print("LA LIGA TROPHY COUNTERFACTUAL — remove his goals AND assists, recompute table\n")
    for name, (_, title, code) in PLAYERS.items():
        pid = ingest.resolve_player_id("Lionel Messi" if name == "Messi" else "Cristiano Ronaldo")
        shots = ingest.player_shots_df(pid)
        team_shots = ingest.team_shots_df(code)
        print(f"== {name} ({title}) ==")
        for start, season in _SEASON_OF.items():
            res = {r["match_id"]: r for r in ingest.team_results(code, start)}
            his_g = shots[(shots["season"] == start) & shots["is_goal"]].groupby("match_id").size()
            his_a = (team_shots[(team_shots["season"] == start) & team_shots["is_goal"]
                                & (team_shots["player_assisted"] == ("Lionel Messi" if name == "Messi" else "Cristiano Ronaldo"))]
                     .groupby("match_id").size())
            added = 0
            for mid, r in res.items():
                contrib = int(his_g.get(mid, 0)) + int(his_a.get(mid, 0))
                added += _match_points(r["gf"], r["ga"]) - _match_points(max(0, r["gf"] - contrib), r["ga"])
            cf = trophy_counterfactual(tables[season], title, added)
            tag = (f"won by {cf['title_margin_over_2nd']}" if cf["actual_position"] == 1
                   else f"{cf['deficit_to_champion']} behind champ")
            print(f"  {season}: +{added} pts (G+A) | {cf['actual_position']} ({cf['actual_points']}) "
                  f"-> without him {cf['cf_position']} ({cf['cf_points']}) | {tag}")
        print()


if __name__ == "__main__":
    main()
