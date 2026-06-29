"""
Dependency-free validation of the analytical core (no pytest needed).

    python selftest.py

Validates the win-probability/leverage model's mathematical behaviour, the
scoreline reconstruction, the finishing decomposition, the recipient diagnostic
and the percentile baseline -- all on synthetic data, so it needs no network.
"""
import sys
import math

from mri import winprob as wp
from mri import schema, leverage, metrics, creation, baseline
import pandas as pd

PASS, FAIL = "PASS", "FAIL"
results = []


def check(name, cond):
    results.append((name, bool(cond)))
    print(f"  [{PASS if cond else FAIL}] {name}")


def approx(a, b, tol=1e-9):
    return abs(a - b) <= tol


def raw_shot(**kw):
    """Build a raw Understat-style shot dict (only keys we use)."""
    d = dict(id="1", minute=10, result="Goal", situation="OpenPlay", xG="0.1",
             player="P", player_id="pid", h_a="h", player_assisted=None,
             lastAction="Pass", shotType="LeftFoot", match_id="m1",
             home_team="H", away_team="A", home_goals="1", away_goals="0",
             date="2016-01-01", season="2016")
    d.update(kw)
    return d


# ---------------------------------------------------------------- win prob
print("\nwin-probability model")
check("t=90 lead -> P(win)=1", approx(wp.win_prob(1, 0), 1.0))
check("t=90 level -> P(win)=0", approx(wp.win_prob(0, 0), 0.0))
check("t=90 trailing -> P(win)=0", approx(wp.win_prob(-1, 0), 0.0))
check("probabilities sum to 1", approx(sum(wp.outcome_probabilities(0, 45)), 1.0, 1e-9))

mono = all(
    wp.win_prob(d + 1, t) >= wp.win_prob(d, t) - 1e-12
    for d in range(-3, 4) for t in (0, 15, 45, 75, 89)
)
check("P(win) non-decreasing in goal margin", mono)

wpa_nonneg = all(
    wp.wpa_for_goal(d, t) >= -1e-12
    for d in range(-3, 4) for t in (5, 25, 55, 80, 89)
)
check("scoring never lowers P(win) (WPA>=0)", wpa_nonneg)

check("4-0 in 85' is garbage (WPA<0.01)", wp.wpa_for_goal(3, 85, "win") < 0.01)
check("go-ahead in 85' is huge (WPA>0.4)", wp.wpa_for_goal(0, 85, "win") > 0.40)
check("late equaliser worth ~1 pt (xPts WPA>0.6)", wp.wpa_for_goal(-1, 85, "xpts") > 0.60)
check("1st goal >> 4th goal at 80' (diminishing returns)",
      wp.wpa_for_goal(0, 80, "win") > wp.wpa_for_goal(3, 80, "win"))

sym = all(
    approx(wp.outcome_probabilities(d, t)[0], wp.outcome_probabilities(-d, t)[2], 1e-9)
    for d in range(-3, 4) for t in (10, 45, 80)
)
check("home P(win | +d) == away P(loss | -d) (symmetry)", sym)


# --------------------------------------------------------- scoreline / leverage
print("\nleverage: scoreline reconstruction")
# garbage match: home scorer 'pid' scores at 10,30,50,85; opponent never scores
garbage = schema.normalize_shots([
    raw_shot(minute=10, h_a="h", player_id="pid"),
    raw_shot(minute=30, h_a="h", player_id="pid"),
    raw_shot(minute=50, h_a="h", player_id="pid"),
    raw_shot(minute=85, h_a="h", player_id="pid"),
])
recs = leverage.reconstruct_pre_goal_margins(garbage, "pid")
check("reconstruct finds all 4 goals", len(recs) == 4)
check("pre-goal margins are [0,1,2,3]", [r["pre_margin"] for r in recs] == [0, 1, 2, 3])
scored = leverage.score_goals(recs)
check("85' 4th goal flagged garbage_time", bool(scored.iloc[-1]["garbage_time"]))
check("85' 4th goal not clutch", not bool(scored.iloc[-1]["clutch"]))

# clutch match: P on AWAY side scores two equalisers (40' to 1-1, 88' to 2-2)
clutch = schema.normalize_shots([
    raw_shot(minute=20, h_a="h", player_id="home1", player="Home1"),
    raw_shot(minute=40, h_a="a", player_id="pid", player="P"),
    raw_shot(minute=70, h_a="h", player_id="home1", player="Home1"),
    raw_shot(minute=88, h_a="a", player_id="pid", player="P"),
])
recs2 = leverage.reconstruct_pre_goal_margins(clutch, "pid")
check("away scorer both goals from -1 margin", [r["pre_margin"] for r in recs2] == [-1, -1])
scored2 = leverage.score_goals(recs2)
late = scored2[scored2["minute"] == 88].iloc[0]
check("88' equaliser flagged clutch", bool(late["clutch"]))
check("88' equaliser not garbage", not bool(late["garbage_time"]))
early = scored2[scored2["minute"] == 40].iloc[0]
check("40' equaliser not clutch (minute gate)", not bool(early["clutch"]))

# own goal credited to opponent
og = schema.normalize_shots([
    raw_shot(minute=20, h_a="a", result="OwnGoal", player_id="opp", player="Opp"),  # away OG -> home +1
    raw_shot(minute=50, h_a="h", player_id="pid", player="P"),
])
recs3 = leverage.reconstruct_pre_goal_margins(og, "pid")
check("own goal credited to opponent (pre_margin=1)", recs3[0]["pre_margin"] == 1)

# penalties advance the scoreline but earn the scorer no WPA credit (np-consistent)
pens = schema.normalize_shots([
    raw_shot(minute=20, h_a="h", player_id="pid", situation="Penalty"),   # 1-0, not credited
    raw_shot(minute=60, h_a="h", player_id="pid", situation="OpenPlay"),  # 2-0, credited
])
recs4 = leverage.reconstruct_pre_goal_margins(pens, "pid")
check("penalty goal not credited (only open-play goal scored)", len(recs4) == 1)
check("penalty still advanced scoreline (open-play goal pre_margin=1)",
      recs4 and recs4[0]["pre_margin"] == 1 and recs4[0]["minute"] == 60)


# ---------------------------------------------------------------- finishing
print("\nfinishing decomposition")
shots = schema.normalize_shots([
    raw_shot(result="Goal", situation="OpenPlay", xG="0.1", player_assisted="A"),
    raw_shot(result="MissedShots", situation="OpenPlay", xG="0.5",
             player_assisted=None, lastAction="TakeOn"),
    raw_shot(result="Goal", situation="Penalty", xG="0.76"),
    raw_shot(result="Goal", situation="OpenPlay", xG="0.2", player_assisted=None),
])
fp = metrics.finishing_profile(shots, minutes=900)
check("non-penalty shots = 3", fp["np_shots"] == 3)
check("non-penalty goals = 2", fp["np_goals"] == 2)
check("npxG = 0.8", approx(fp["np_xg"], 0.8, 1e-6))
check("finishing premium = 1.2", approx(fp["finishing_premium"], 1.2, 1e-6))
check("penalty goals = 1", fp["penalty_goals"] == 1)
check("assisted npxG = 0.1", approx(fp["assisted_np_xg"], 0.1, 1e-6))
check("self-made npxG = 0.7", approx(fp["selfmade_np_xg"], 0.7, 1e-6))
check("self-made xG share = 0.875", approx(fp["selfmade_xg_share"], 0.875, 1e-6))
check("np goals per90 scales (2 -> 0.2)", approx(fp["np_goals_per90"], 0.2, 1e-6))


# ---------------------------------------------------------------- creation
print("\nrecipient-finishing diagnostic")
team_shots = schema.normalize_shots([
    raw_shot(player="Suarez", player_id="s", result="Goal", xG="0.2", player_assisted="Creator"),
    raw_shot(player="Suarez", player_id="s", result="Goal", xG="0.1", player_assisted="Creator"),
    raw_shot(player="Benzema", player_id="b", result="MissedShots", xG="0.6", player_assisted="Creator"),
    raw_shot(player="Benzema", player_id="b", result="Goal", xG="0.5", player_assisted="Creator"),
    raw_shot(player="Other", player_id="o", result="Goal", xG="0.3", player_assisted="SomeoneElse"),
])
tbl, summ = creation.recipient_finishing(team_shots, "Creator")
su = tbl[tbl["recipient"] == "Suarez"].iloc[0]
be = tbl[tbl["recipient"] == "Benzema"].iloc[0]
check("Suarez over-finished creator's chances (delta>0)", su["finishing_delta"] > 0)
check("Benzema under-finished creator's chances (delta<0)", be["finishing_delta"] < 0)
check("creator chances filtered to assisted-by-creator (=4)", summ["chances_created"] == 4)
check("creator xA ~ 1.4", approx(summ["xa"], 1.4, 1e-6))
check("creator assists = 3", summ["assists"] == 3)


# ---------------------------------------------------------------- baseline
print("\npercentile baseline")
dist = pd.DataFrame({"npxg90": [0.2, 0.4, 0.6, 0.8, 1.0]})
check("percentile of 0.7 = 60", approx(baseline.percentile_of(dist, "npxg90", 0.7), 60.0, 1e-9))
check("value over median(0.6) of 0.7 = 0.1",
      approx(baseline.value_over(dist, "npxg90", 0.7, 0.5), 0.1, 1e-9))

seasons = schema.normalize_player_seasons([
    dict(id="1", player_name="Fwd1", season="2016", time="1800", npxG="9.0",
         xA="3.6", npg="8", xGChain="12.0", position="F"),
    dict(id="2", player_name="Fwd2", season="2016", time="1800", npxG="4.5",
         xA="1.8", npg="4", xGChain="6.0", position="F S"),
    dict(id="3", player_name="Keeper", season="2016", time="3000", npxG="0.0",
         xA="0.1", npg="0", xGChain="0.2", position="GK"),
])
adist = baseline.attacker_distribution(seasons, min_minutes=900)
check("attacker distribution excludes keeper (n=2)", len(adist) == 2)
fwd1 = adist[adist["player"] == "Fwd1"].iloc[0]
check("Fwd1 npxG90 = 0.45", approx(fwd1["npxg90"], 0.45, 1e-6))

# regression: Understat 'S' = Substitute, not Striker. Subbed defenders/mids
# must NOT count as attackers (this is what corrupted the real baseline pool).
sub_seasons = schema.normalize_player_seasons([
    dict(id="10", player_name="SubFwd", season="2016", time="1800", npxG="9.0",
         xA="1.0", npg="8", xGChain="10.0", position="F S"),     # forward + sub -> in
    dict(id="11", player_name="SubDef", season="2016", time="1800", npxG="0.5",
         xA="0.2", npg="0", xGChain="1.0", position="D S"),      # sub defender -> OUT
    dict(id="12", player_name="SubMid", season="2016", time="1800", npxG="1.0",
         xA="2.0", npg="1", xGChain="4.0", position="M S"),      # low-xG sub mid -> OUT
])
sub_dist = baseline.attacker_distribution(sub_seasons, min_minutes=900)
sub_names = set(sub_dist["player"])
check("'S'=Substitute excluded: subbed defender/mid not an attacker",
      sub_names == {"SubFwd"})


# ---------------------------------------------------------------- points added
print("\npoints added (minute-neutral, points currency)")
from mri import points_added as pa
pv = wp.points_value
check("points_value decreases with margin (go-ahead > padding)",
      pv(0) > pv(1) > pv(2) > pv(3))
check("points_value garbage (4-0->5-0) ~0", pv(4) < 0.05)
check("points_value is minute-neutral (margin-only signature)",
      approx(pv(0), pv(0)))  # callable with no minute arg at all

# goal points: penalties and other players excluded; sums points_value(margin)
gp_events = [
    {"scorer_id": "pid", "pre_margin": 0, "is_penalty": False, "is_owngoal": False},
    {"scorer_id": "pid", "pre_margin": 3, "is_penalty": False, "is_owngoal": False},
    {"scorer_id": "pid", "pre_margin": 0, "is_penalty": True,  "is_owngoal": False},
    {"scorer_id": "x",   "pre_margin": 0, "is_penalty": False, "is_owngoal": False},
]
gp = pa.goal_points(gp_events, "pid")
check("goal_points counts only non-pen goals by player (2)", gp["goals"] == 2)
check("goal_points sums points_value(margin)", approx(gp["points"], pv(0) + pv(3), 1e-3))

# creation points: realised embeds finishing, neutral does not, gap = striker quality
cre = schema.normalize_shots([
    raw_shot(minute=30, h_a="h", player="Suarez", player_id="s", result="Goal",
             xG="0.3", player_assisted="Creator"),
    raw_shot(minute=60, h_a="h", player="Benzema", player_id="b", result="MissedShots",
             xG="0.7", player_assisted="Creator"),
    raw_shot(minute=70, h_a="a", player="Opp", player_id="o", result="Goal",
             xG="0.4", player_assisted="Someone"),
])
cp = pa.creation_points(cre, "Creator")
check("creation: 2 chances created, 1 became a goal",
      cp["chances"] == 2 and cp["assisted_goals"] == 1)
check("creation realised = points_value of the assisted goal (margin 0)",
      approx(cp["realized_points"], pv(0), 1e-3))
check("creation neutral = Σ xg*points_value(state)",
      approx(cp["neutral_points"], 0.3 * pv(0) + 0.7 * pv(1), 1e-3))
check("over-finished chance -> positive striker_quality_effect",
      cp["striker_quality_effect"] > 0)

# points above replacement arithmetic
par_dist = pd.DataFrame({"npg90": [0.1, 0.2, 0.3, 0.4, 0.5],
                         "ast90": [0.0, 0.1, 0.1, 0.2, 0.2]})
par = pa.points_above(5.0, par_dist, minutes=900, points_per_goal=0.5, q=0.5)
check("replacement_points = (npg90+ast90)*ppg*min/90", approx(par["replacement_points"], 2.0, 1e-6))
check("points_above_replacement = player - replacement", approx(par["points_above_replacement"], 3.0, 1e-6))

# goals split by game state -> trailing/comeback goals are credited (any result)
gp_state = pa.goal_points([
    {"scorer_id": "pid", "pre_margin": -1, "is_penalty": False, "is_owngoal": False},  # equaliser (behind)
    {"scorer_id": "pid", "pre_margin": 0,  "is_penalty": False, "is_owngoal": False},  # go-ahead
    {"scorer_id": "pid", "pre_margin": 2,  "is_penalty": False, "is_owngoal": False},  # padding the lead
], "pid")
check("goal scored while trailing is counted (points_trailing>0)", gp_state["points_trailing"] > 0)
check("trailing goal count = 1", gp_state["goals_trailing"] == 1)
check("trailing/level/leading sum to total",
      approx(gp_state["points_trailing"] + gp_state["points_level"] + gp_state["points_leading"],
             gp_state["points"], 1e-3))

# penalties: baseline p_conv=0.78 (industry-standard penalty xG / ~77-78% empirical)
pv0 = pv(0)
pr = pa.penalty_points([
    {"is_goal": True,  "xg": 0.78, "pre_margin": 0},
    {"is_goal": False, "xg": 0.78, "pre_margin": 0},
])
check("scored penalty credited (1-p)*points_value, p=0.78", approx(pr["scored_points"], 0.22 * pv0, 1e-3))
check("missed penalty costs -p*points_value, p=0.78", approx(pr["missed_points"], -0.78 * pv0, 1e-3))
check("scored penalty (0.22) << open-play goal (1.0) of same state", pr["scored_points"] < 0.5 * pv0)
won = pa.penalty_points([], pens_won=[{"pre_margin": 0}])   # won needs only pre_margin
check("penalty won = +p*points_value (~78% of a goal)", approx(won["won_points"], 0.78 * pv0, 1e-3))


# ---------------------------------------------------------- teammate-adjusted
print("\nteammate-adjusted (own contribution only)")
from mri import wowy

fv_shots = [
    {"is_goal": True,  "xg": 0.2, "pre_margin": 0, "assisted": True},
    {"is_goal": False, "xg": 0.5, "pre_margin": 0, "assisted": False},
]
check("finishing_value = Σ (goal-xG)*pv", approx(pa.finishing_value(fv_shots), (0.8 - 0.5) * pv0, 1e-6))

ta_shots = [
    {"is_goal": True, "xg": 0.3, "pre_margin": 0, "assisted": False},  # self-created goal
    {"is_goal": True, "xg": 0.6, "pre_margin": 0, "assisted": True},   # finished a team-mate's chance
]
ta = pa.teammate_adjusted_points(ta_shots, creation_for_others_value=1.0)
check("self-created goal -> full value", approx(ta["self_created_value"], pv0, 1e-3))
check("assisted goal -> finishing value only ((1-xG)*pv)", approx(ta["assisted_finishing_value"], 0.4 * pv0, 1e-3))
check("teammate-adjusted total = self + finishing + creation-for-others",
      approx(ta["teammate_adjusted_open_play"], pv0 + 0.4 * pv0 + 1.0, 1e-3))

# creator_share: s=1 gives chance value to passer; s=0 to shooter positioning
ta_s0 = pa.teammate_adjusted_points(ta_shots, creation_for_others_value=1.0, creator_share=0.0)
check("assisted chance value = Σ xg*pv on served shots", approx(ta["assisted_chance_value"], 0.6 * pv0, 1e-3))
check("s=0: shooter gets positioning (1-0)*chance, creation->0",
      approx(ta_s0["teammate_adjusted_open_play"], pv0 + 0.4 * pv0 + 0.6 * pv0, 1e-3))
check("s=0 positioning credit = full assisted chance value", approx(ta_s0["positioning_value"], 0.6 * pv0, 1e-3))

# cast quality: team-mates' general output (own team only; opponents excluded)
cast_team = schema.normalize_shots([
    raw_shot(player="P",    player_id="p",  h_a="h", home_team="MyTeam", away_team="Opp", result="Goal",        xG="0.4", player_assisted=None),
    raw_shot(player="Mate", player_id="m",  h_a="h", home_team="MyTeam", away_team="Opp", result="Goal",        xG="0.3", player_assisted="P"),
    raw_shot(player="Mate2",player_id="m2", h_a="h", home_team="MyTeam", away_team="Opp", result="MissedShots", xG="0.2", player_assisted="Mate"),
    raw_shot(player="Enemy",player_id="e",  h_a="a", home_team="MyTeam", away_team="Opp", result="Goal",        xG="0.5", player_assisted=None),
])
cq = pa.cast_quality(cast_team, "P", "MyTeam")
check("cast goals exclude the player and the opponent", cq["cast_goals"] == 1)
check("cast npxG = team-mates' shot xG (0.3+0.2)", approx(cq["cast_npxg"], 0.5, 1e-6))
check("cast chances xG excludes player's own assists (0.2)", approx(cq["cast_chances_xg"], 0.2, 1e-6))

# teammate context: service received vs self-created, share of team
ctx_player = schema.normalize_shots([
    raw_shot(player="P", player_id="p", xG="0.3", player_assisted=None),       # self-created
    raw_shot(player="P", player_id="p", xG="0.5", player_assisted="Mate"),     # served by Mate
])
ctx_team = schema.normalize_shots([
    raw_shot(player="P", player_id="p", xG="0.3", player_assisted=None),
    raw_shot(player="P", player_id="p", xG="0.5", player_assisted="Mate"),
    raw_shot(player="Mate", player_id="m", xG="0.4", player_assisted="P"),      # P created for Mate
])
ctx = pa.teammate_context(ctx_player, ctx_team, "P")
check("service received xG = chances team-mates made for him", approx(ctx["service_received_xg"], 0.5, 1e-6))
check("self-created share = 0.3/0.8", approx(ctx["self_created_share"], 0.375, 1e-3))
check("share of team shot-xG = 0.8/1.2", approx(ctx["share_of_team_shot_xg"], 0.667, 1e-3))

# WOWY: team record with vs without the player
wres = wowy.on_off(
    [{"match_id": "1", "gf": 2, "ga": 0}, {"match_id": "2", "gf": 1, "ga": 1},
     {"match_id": "3", "gf": 0, "ga": 2}],
    played_match_ids={"1", "2"})
check("WOWY on: 2 games, 2.0 ppg", wres["on"]["games"] == 2 and approx(wres["on"]["ppg"], 2.0, 1e-9))
check("WOWY off: 1 game, 0 ppg", wres["off"]["games"] == 1 and approx(wres["off"]["ppg"], 0.0, 1e-9))
check("WOWY ppg_delta = 2.0", approx(wres["ppg_delta"], 2.0, 1e-9))


# ---------------------------------------------------------- opponent strength
print("\nopponent strength adjustment")
from mri import opponent_strength as ost

team_data = {"2016": {
    "1": {"title": "StrongDef", "history": [{"npxGA": "0.5", "npxG": "2.0", "scored": 2, "missed": 0}] * 2},
    "2": {"title": "WeakDef",   "history": [{"npxGA": "2.0", "npxG": "1.0", "scored": 1, "missed": 2}] * 2},
}}
rat = ost.team_ratings(team_data)
lavg = ost.league_avg_npxga(rat, "2016")
check("league avg npxGA/game = 1.25", approx(lavg, 1.25, 1e-9))
check("tough defence factor > 1 (1.25/0.5=2.5)", approx(ost.defensive_factor(rat, "2016", "StrongDef", lavg), 2.5, 1e-6))
check("leaky defence factor < 1 (1.25/2.0=0.625)", approx(ost.defensive_factor(rat, "2016", "WeakDef", lavg), 0.625, 1e-6))
check("unknown opponent -> factor 1.0", approx(ost.defensive_factor(rat, "2016", "Nobody", lavg), 1.0, 1e-9))
check("opponent GD/game read back (+2)", approx(ost.opponent_gd_pg(rat, "2016", "StrongDef"), 2.0, 1e-9))

oa_events = [
    {"scorer_id": "p", "is_penalty": False, "is_owngoal": False, "pre_margin": 0,
     "scoring_side": "h", "home_team": "Mine", "away_team": "StrongDef", "season": "2016"},
    {"scorer_id": "p", "is_penalty": False, "is_owngoal": False, "pre_margin": 0,
     "scoring_side": "a", "home_team": "WeakDef", "away_team": "Mine", "season": "2016"},
]
oa = pa.goal_points_opponent_adjusted(oa_events, "p", rat, {"2016": lavg})
check("opp-adjusted goals weight by defence faced (2.5+0.625)*pv",
      approx(oa, (2.5 + 0.625) * pv0, 1e-3))

# WOWY opponent adjustment can flip a schedule-driven raw delta
wadj = wowy.on_off([
    {"match_id": "1", "gf": 3, "ga": 0, "opp_gd_pg": -1.0},   # beat weak team, played
    {"match_id": "2", "gf": 1, "ga": 1, "opp_gd_pg": 1.0},    # drew strong team, played
    {"match_id": "3", "gf": 2, "ga": 0, "opp_gd_pg": -1.0},   # beat weak team, MISSED
], played_match_ids={"1", "2"})
check("raw WOWY says worse with him (off vs weak team)", wadj["gd_delta"] < 0)
check("opponent-adjusted WOWY flips positive", wadj["adj_gd_delta"] > 0)


# ---------------------------------------------------- all-competition decisiveness
print("\nall-competition decisiveness (public goal logs, no xG)")
from mri import decisive as dec

check("scores are home:away -> away club score is 2nd number", dec._club_opp("0:05", "A") == (5, 0))
check("home club score is 1st number", dec._club_opp("3:00", "H") == (3, 0))
check("stage label 'last 16' -> Round of 16", dec._canon_stage("last 16") == "Round of 16")
check("stage label lowercase 'final' -> Final", dec._canon_stage("final") == "Final")

gdf = pd.DataFrame([
    {"Season": "15/16", "Competition": "UEFA Champions League", "Matchday": "last 16",
     "Venue": "A", "Opponent": "Bayern Munich", "At_score": "0:01", "Result": "0:02"},
    {"Season": "15/16", "Competition": "LaLiga", "Matchday": "5",
     "Venue": "H", "Opponent": "Getafe", "At_score": "1:00", "Result": "3:00"},
    {"Season": "10/11", "Competition": "LaLiga", "Matchday": "1",     # out of window
     "Venue": "H", "Opponent": "X", "At_score": "1:00", "Result": "1:00"},
])
n = dec.normalize_goals(gdf)
check("out-of-window goals dropped (n=2)", len(n) == 2)
cl = n[n["competition"] == "UEFA Champions League"].iloc[0]
check("CL away-vs-Bayern goal: club score=1, pre_margin=0", cl["club_score"] == 1 and cl["pre_margin"] == 0)
check("CL R16 vs Bundesliga(Bayern) weighted = pv(0)*1.5*(1.3*0.95)",
      approx(cl["weighted"], pv(0) * 1.5 * (1.3 * 0.95), 1e-6))
check("position bands 1st1.5 / 2-5 1.3 / 6-10 1.0 / 11-15 0.8 / rest 0.6",
      dec.position_weight(1) == 1.5 and dec.position_weight(3) == 1.3 and dec.position_weight(8) == 1.0
      and dec.position_weight(13) == 0.8 and dec.position_weight(18) == 0.6)
check("Ligue 1 (PSG) opponent weight < Bundesliga (Bayern)",
      dec.opponent_weight("UEFA Champions League", "Paris Saint-Germain", "15/16", {})
      < dec.opponent_weight("UEFA Champions League", "Bayern Munich", "15/16", {}))
check("Copa final = 2x La Liga; CL final > CL group (progressive)",
      approx(dec.comp_stage_weight("Copa del Rey", "Final"), 2.0, 1e-9)
      and dec.comp_stage_weight("UEFA Champions League", "Final")
      > dec.comp_stage_weight("UEFA Champions League", "Group Stage"))


# ---------------------------------------------------- CL trophy counterfactual
print("\nCL knockout tie counterfactual")
from mri import cl_results as clr
check("tie ADV on aggregate", clr.tie_result([2, 1], [1, 0], ["A", "H"]) == "ADV")
check("tie OUT on aggregate", clr.tie_result([0, 1], [2, 1], ["A", "H"]) == "OUT")
check("away-goals rule decides a level aggregate", clr.tie_result([2, 0], [1, 1], ["A", "H"]) == "ADV")
check("level on agg & away goals -> penalties", clr.tie_result([1, 1], [1, 1], ["A", "H"]) == "PENS")
_tie = {"legs": [{"venue": "A", "gf": 0, "ga": 2}, {"venue": "H", "gf": 3, "ga": 0}]}
_a, _cf = clr.counterfactual_tie(_tie, {"H": 3})    # remove his 3 home goals -> 0-2 down
check("removing his goals flips a tie ADV -> OUT", _a == "ADV" and _cf == "OUT")
check("team_key matches names across sources",
      clr.team_key("Bayern München (GER)") == clr.team_key("Bayern Munich"))

la = dec.normalize_goals(pd.DataFrame([
    {"Season": "15/16", "Competition": "LaLiga", "Matchday": "1", "Venue": "H",
     "Opponent": "X", "At_score": "1:00", "Result": "1:00"},   # only goal in a 1-0 win
]))
check("La Liga points added: lone goal in 1-0 = +2 (win vs draw)",
      dec.laliga_points_added(la)["15/16"] == 2)

tbl = {"A": 90, "B": 88, "C": 80}
cf_lose = dec.trophy_counterfactual(tbl, "A", 5)    # 90-5=85 < 88 -> 2nd
cf_safe = dec.trophy_counterfactual(tbl, "A", 1)    # 90-1=89 > 88 -> still 1st
check("trophy counterfactual: removing 5 (margin 2) costs the title", cf_lose["cf_position"] == 2)
check("trophy counterfactual: removing 1 keeps the title", cf_safe["cf_position"] == 1)
check("title margin over 2nd = 2", cf_lose["title_margin_over_2nd"] == 2)


# ---------------------------------------------------------------- summary
n_pass = sum(1 for _, ok in results if ok)
n_total = len(results)
print("\n" + "=" * 60)
print(f"{n_pass}/{n_total} checks passed")
print("=" * 60)
sys.exit(0 if n_pass == n_total else 1)
