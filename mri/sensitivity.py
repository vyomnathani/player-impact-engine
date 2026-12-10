"""How much do the headline results depend on the weighting choices?

The weights in mri/decisive.py and mri/career.py are assumptions, not estimates.
This module re-runs the headline numbers with each choice changed, one at a time,
so the reader can see which conclusions survive and which do not.

    python -m mri.sensitivity

Two tables:
  * weights: career decisiveness (goals, combined with 95% CI) and the 2014-18
    all-competition swing, under alternative weighting scenarios;
  * replacement: La Liga points added, La Liga titles lost and expected Champions
    League titles retained, at different replacement levels (0 = no replacement).

Overrides are applied temporarily and always restored.
"""
from __future__ import annotations

import contextlib

from . import career, career_totals, compare, decisive, laliga
from . import replacement as rp

PLAYERS = {"Messi": "Lionel Messi", "Ronaldo": "Cristiano Ronaldo"}
REPLACEMENT_LEVELS = (0.0, 0.10, 0.25, 0.50)


@contextlib.contextmanager
def _override(patches: list[tuple[object, str, object]]):
    saved = [(obj, attr, getattr(obj, attr)) for obj, attr, _ in patches]
    try:
        for obj, attr, value in patches:
            setattr(obj, attr, value)
        yield
    finally:
        for obj, attr, value in saved:
            setattr(obj, attr, value)


def _penalty_credit(credit: float) -> list:
    """A scored penalty is credited `credit` x the swing (baseline 1 - 0.78 = 0.22)."""
    return [(decisive, "PENALTY_P_CONV", 1.0 - credit),
            (decisive, "goal_type_multiplier",
             lambda t, p_conv=None: credit if decisive.is_penalty(t) else 1.0)]


# name -> (description, patches, assist_weight, country_scale)
SCENARIOS = {
    "baseline": ("Weights as published", [], decisive.ASSIST_WEIGHT, 1.0),
    "assist_0.5": ("Assists at 0.5 of a goal", [], 0.5, 1.0),
    "assist_1.0": ("Assists equal to goals", [], 1.0, 1.0),
    "penalty_full": ("Penalties count as open-play goals", _penalty_credit(1.0),
                     decisive.ASSIST_WEIGHT, 1.0),
    "penalty_half": ("Penalties count half", _penalty_credit(0.5), decisive.ASSIST_WEIGHT, 1.0),
    "flat_competition": ("No competition/stage weighting (every goal 1.0)",
                         [(career, "comp_weight", lambda c, m: 1.0),
                          (decisive, "intl_comp_stage_weight", lambda c, s: 1.0),
                          (decisive, "comp_stage_weight", lambda c, s: 1.0)],
                         decisive.ASSIST_WEIGHT, 1.0),
    "no_opponent": ("No opponent-strength weighting (2014-18 swing only)",
                    [(decisive, "opponent_weight", lambda c, o, s, p: 1.0)],
                    decisive.ASSIST_WEIGHT, 1.0),
    "no_league_scoring": ("No league-scoring adjustment",
                          [(career, "league_avg", lambda c, s, sc: 2.7)],
                          decisive.ASSIST_WEIGHT, 1.0),
    "country_half": ("International goals weighted x0.5", [], decisive.ASSIST_WEIGHT, 0.5),
    "country_1.5": ("International goals weighted x1.5", [], decisive.ASSIST_WEIGHT, 1.5),
}


def _career_scores(assist_weight: float, country_scale: float) -> dict:
    out = {}
    for key in PLAYERS:
        s = career_totals.career_summary(
            career_totals.load_totals(f"data/raw/career_totals_{key.lower()}.csv"))
        club = career.load(f"data/raw/{key.lower()}_goals.csv")
        intl = career.load_intl(f"data/raw/intl_goals_{key.lower()}.csv")
        intl["weighted"] = intl["weighted"] * country_scale
        ci = career.combined_decisiveness_ci(key, club, intl, s["club_assists"],
                                             s["country_assists"], assist_weight=assist_weight)
        out[key] = {"goals": ci["goals"], "combined": ci["combined"],
                    "combined_ci95": [ci["lo"], ci["hi"]]}
    return out


def _window_swing(assist_weight: float) -> dict:
    positions = compare.build_positions()
    with _override([(decisive, "ASSIST_WEIGHT", assist_weight)]):
        return {key: compare.all_comps(name, positions)["combined_swing"]
                for key, name in PLAYERS.items()}


def _leader(m: float, r: float) -> str:
    return "Messi" if m > r else "Ronaldo" if r > m else "level"


def weight_scenarios() -> list[dict]:
    rows = []
    for name, (desc, patches, aw, cs) in SCENARIOS.items():
        with _override(patches):
            c = _career_scores(aw, cs)
            w = _window_swing(aw)
        m, r = c["Messi"], c["Ronaldo"]
        overlap = not (m["combined_ci95"][1] < r["combined_ci95"][0]
                       or r["combined_ci95"][1] < m["combined_ci95"][0])
        rows.append({
            "scenario": name, "description": desc,
            "career_goals": {"messi": m["goals"], "ronaldo": r["goals"]},
            "career_combined": {"messi": m["combined"], "ronaldo": r["combined"]},
            "career_combined_ci95": {"messi": m["combined_ci95"], "ronaldo": r["combined_ci95"]},
            "career_combined_leader": _leader(m["combined"], r["combined"]),
            "career_ci95_overlap": overlap,
            "window_swing": {"messi": w["Messi"], "ronaldo": w["Ronaldo"]},
            "window_swing_leader": _leader(w["Messi"], w["Ronaldo"]),
        })
    return rows


def replacement_scenarios(levels=REPLACEMENT_LEVELS) -> list[dict]:
    positions = compare.build_positions()
    rows = []
    for q in levels:
        row = {"replacement_quantile": q, "players": {}}
        for key, name in PLAYERS.items():
            rep = laliga.report(name, replacement_q=q)
            won = [s for s in rep["seasons"].values() if s["actual_position"] == 1]
            ucl = compare.all_comps(name, positions, replacement_q=q)["ucl_title_prob_vs_replacement"]
            row["players"][key.lower()] = {
                "laliga_points_added": rep["points_added_vs_replacement"],
                "laliga_titles_won": len(won),
                "laliga_titles_lost_without": sum(1 for s in won
                                                  if s["cf_position_vs_replacement"] > 1),
                "ucl_titles_won": len(ucl),
                "ucl_expected_titles_retained": round(sum(ucl.values()), 2),
            }
        rows.append(row)
    return rows


def main():
    print("WEIGHT SENSITIVITY — career decisiveness and 2014-18 swing\n")
    print(f"  {'scenario':<20}{'goals M':>9}{'goals R':>9}{'comb. M':>9}{'comb. R':>9}"
          f"{'CI overlap':>12}{'swing M':>9}{'swing R':>9}")
    for r in weight_scenarios():
        print(f"  {r['scenario']:<20}{r['career_goals']['messi']:>9}{r['career_goals']['ronaldo']:>9}"
              f"{r['career_combined']['messi']:>9}{r['career_combined']['ronaldo']:>9}"
              f"{('yes' if r['career_ci95_overlap'] else 'no'):>12}"
              f"{r['window_swing']['messi']:>9}{r['window_swing']['ronaldo']:>9}")
    print("\nREPLACEMENT SENSITIVITY — 2014/15-2017/18 (quantile of La Liga regulars, per 90)\n")
    print(f"  {'level':<8}{'pts M':>8}{'pts R':>8}{'Liga lost M':>13}{'Liga lost R':>13}"
          f"{'UCL kept M':>12}{'UCL kept R':>12}")
    for r in replacement_scenarios():
        m, ro = r["players"]["messi"], r["players"]["ronaldo"]
        print(f"  {r['replacement_quantile']:<8}{m['laliga_points_added']:>8}{ro['laliga_points_added']:>8}"
              f"{m['laliga_titles_lost_without']:>8}/{m['laliga_titles_won']:<4}"
              f"{ro['laliga_titles_lost_without']:>8}/{ro['laliga_titles_won']:<4}"
              f"{m['ucl_expected_titles_retained']:>8}/{m['ucl_titles_won']:<3}"
              f"{ro['ucl_expected_titles_retained']:>8}/{ro['ucl_titles_won']:<3}")


if __name__ == "__main__":
    main()
