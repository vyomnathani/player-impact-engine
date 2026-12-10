"""Export the engine's results to one JSON file for the portfolio site.

Every number comes from calling the engine's own functions on the committed data.
Nothing is typed in by hand. The output has no timestamps, so running the script
twice on the same commit gives the same file, and `--check` can be used in CI.

Usage:
    python scripts/export_site_data.py              # write exports/site_data.json
    python scripts/export_site_data.py --check      # exit 1 if the committed file is stale
    python scripts/export_site_data.py --out PATH   # write somewhere else

The schema is documented in README.md ("Site data export").
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "exports" / "site_data.json"
SCHEMA_VERSION = 2

# La Liga comparator roster, in display order. Each query is resolved by
# mri.laliga.resolve against the committed 2014/15-2017/18 shot data.
LALIGA_ROSTER = [
    "messi", "cristiano ronaldo", "luis suarez", "neymar", "benzema",
    "gareth bale", "griezmann", "iniesta", "modric", "isco",
    "james rodriguez", "aduriz",
]

# Players with full-career data in data/raw/.
CAREER_PLAYERS = {
    "messi": {"name": "Lionel Messi", "key": "Messi"},
    "ronaldo": {"name": "Cristiano Ronaldo", "key": "Ronaldo"},
}


def _r1(x: float) -> float:
    return round(float(x), 1)


def laliga_section() -> dict:
    from mri import laliga
    from mri import replacement as rp
    players = []
    for q in LALIGA_ROSTER:
        r = laliga.report(q)
        players.append({
            "query": q,
            "name": r["name"],
            "goals": r["goals"],
            "assists": r["assists"],
            "points_added": r["points_added"],
            "points_added_vs_replacement": r["points_added_vs_replacement"],
            "seasons": [
                {"season": label,
                 "team": s["team"],
                 "points_added": s["added"],
                 "actual_position": s["actual_position"],
                 "actual_points": s["actual_points"],
                 "without_position": s["cf_position"],
                 "without_points": s["cf_points"],
                 "minutes": s["minutes"],
                 "replacement_ga_per90": s["replacement_ga_per90"],
                 "replacement_ga": s["replacement_ga"],
                 "points_added_vs_replacement": s["added_vs_replacement"],
                 "without_position_vs_replacement": s["cf_position_vs_replacement"],
                 "without_points_vs_replacement": s["cf_points_vs_replacement"]}
                for label, s in r["seasons"].items()
            ],
        })
    return {
        "competition": "La Liga",
        "seasons": list(laliga._LABEL.values()),
        "method": ("Goals and assists from the committed Understat shot data. points_added = "
                   "league points the team would lose if the player's goals and assists in "
                   "each match were removed. without_position re-ranks the table with only "
                   "that team's points reduced. The *_vs_replacement fields instead credit a "
                   "replacement-level player over the same minutes (expected points; see "
                   "replacement)."),
        "replacement": {
            "quantile": rp.REPLACEMENT_Q,
            "min_minutes": rp.MIN_MINUTES,
            "definition": ("Goals + assists per 90 at this quantile among La Liga players in the "
                           "same position group with at least min_minutes that season."),
        },
        "players": players,
    }


def career_section() -> dict:
    from mri import career, career_totals
    out = {}
    for pid, meta in CAREER_PLAYERS.items():
        totals_df = career_totals.load_totals(f"data/raw/career_totals_{pid}.csv")
        s = career_totals.career_summary(totals_df)
        by_comp = (totals_df.groupby("competition", as_index=False)["goals"].sum()
                   .sort_values(["goals", "competition"], ascending=[False, True]))
        by_team = career_totals.by_team(totals_df)

        club = career.load(f"data/raw/{pid}_goals.csv")
        intl = career.load_intl(f"data/raw/intl_goals_{pid}.csv")
        ci = career.combined_decisiveness_ci(meta["key"], club, intl,
                                             s["club_assists"], s["country_assists"])
        intl_by = (intl.groupby("Competition")
                   .agg(goals=("weighted", "size"), decisiveness=("weighted", "sum"))
                   .sort_values("decisiveness", ascending=False))

        out[pid] = {
            "name": meta["name"],
            "totals": {k: s[k] for k in ("goals", "assists", "ga", "club_goals", "country_goals",
                                         "club_assists", "country_assists")},
            "goals_by_competition": [{"competition": c, "goals": int(g)}
                                     for c, g in zip(by_comp["competition"], by_comp["goals"])],
            "by_team": [{"team": t, "scope": sc, "goals": int(g), "assists": int(a)}
                        for t, sc, g, a in zip(by_team["team"], by_team["scope"],
                                               by_team["goals"], by_team["assists"])],
            "decisiveness": {
                "club_goals": _r1(club["weighted"].sum()),
                "country_goals": _r1(intl["weighted"].sum()),
                "goals": ci["goals"],
                "assists": ci["assists"],
                "combined": ci["combined"],
                "combined_ci95": [ci["lo"], ci["hi"]],
                "assist_leverage": ci["leverage"],
                "assists_with_real_scoreline": ci["n_real"],
                "assists_total": s["assists"],
            },
            "international_by_tournament": [
                {"competition": c, "goals": int(r["goals"]), "decisiveness": _r1(r["decisiveness"])}
                for c, r in intl_by.iterrows()
            ],
            "international_penalties": int(intl["penalty"].sum()),
        }
    m, r = out["messi"]["decisiveness"], out["ronaldo"]["decisiveness"]
    return {
        "scope": ("Elite clubs and country, to July 2026. Inter Miami and Al-Nassr excluded. "
                  "Assists are recorded per team, not per competition."),
        "assist_weight": career.decisive.ASSIST_WEIGHT,
        "players": out,
        "combined_ci95_overlap": not (m["combined_ci95"][1] < r["combined_ci95"][0]
                                      or r["combined_ci95"][1] < m["combined_ci95"][0]),
    }


def window_section(laliga_players: list[dict]) -> dict:
    """2014/15-2017/18: all-competition weighted swing and trophy counterfactuals."""
    from mri import compare
    positions = compare.build_positions()
    players = {}
    for pid, meta in CAREER_PLAYERS.items():
        a = compare.all_comps(meta["name"], positions)
        ll = next(p for p in laliga_players if p["name"] == meta["name"])
        ucl_p = a["ucl_title_prob_vs_replacement"]
        ucl = [{"season": s, "actual": act, "without": wo,
                **({"p_title_vs_replacement": round(ucl_p[s], 4)} if s in ucl_p else {})}
               for s, (act, wo) in a["ucl"].items()]
        ucl_won = [u for u in ucl if u["actual"] == "won"]
        liga_won = [s for s in ll["seasons"] if s["actual_position"] == 1]
        players[pid] = {
            "name": meta["name"],
            "combined_swing": a["combined_swing"],
            "laliga_titles": {
                "won": len(liga_won),
                "lost_without": sum(1 for s in liga_won if s["without_position"] > 1),
                "lost_vs_replacement": sum(1 for s in liga_won
                                           if s["without_position_vs_replacement"] > 1),
            },
            "ucl_titles": {
                "won": len(ucl_won),
                "lost_without": sum(1 for u in ucl_won if u["without"].startswith("out")
                                    and "pens" not in u["without"]),
                "to_penalties_without": sum(1 for u in ucl_won if "pens" in u["without"]),
                "expected_retained_vs_replacement": round(sum(ucl_p.values()), 2),
            },
            "ucl_counterfactual": ucl,
        }
    return {
        "seasons": list(compare._SEASONS),
        "method": ("combined_swing: every goal valued by the league-points swing of its "
                   "scoreline x competition/stage x opponent x penalty discount, plus assists "
                   "at 0.75x. Title counterfactuals remove the player's contributions and "
                   "re-rank the league or re-run each Champions League tie."),
        "players": players,
    }


def sensitivity_section() -> dict:
    from mri import sensitivity
    return {
        "method": ("Each weighting choice changed one at a time and the headline numbers "
                   "recomputed (mri/sensitivity.py)."),
        "weights": sensitivity.weight_scenarios(),
        "replacement": sensitivity.replacement_scenarios(),
    }


def build() -> dict:
    laliga = laliga_section()
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_by": "scripts/export_site_data.py",
        "laliga_comparator": laliga,
        "career": career_section(),
        "window_2014_18": window_section(laliga["players"]),
        "sensitivity": sensitivity_section(),
        "sources": [
            "Understat (shot data via douglasbc/scraping-understat-dataset; league player tables)",
            "StatsBomb open data",
            "Wikipedia",
            "azminewasi/Lionel-Messi-Club-Goals, azminewasi/Cristiano-Ronaldo-Club-Goals",
            "footballcsv/cache.footballdata (CC0)",
            "footballcsv/europe-champions-league, openfootball/champions-league (CC0)",
        ],
    }


def render(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Export engine results as JSON for the site.")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--check", action="store_true",
                    help="compare with the existing file instead of writing it")
    args = ap.parse_args(argv)
    out = args.out.resolve()

    os.chdir(ROOT)                      # the engine reads data/raw/ by relative path
    sys.path.insert(0, str(ROOT))
    text = render(build())

    if args.check:
        if out.exists() and out.read_text(encoding="utf-8") == text:
            print(f"{out} is up to date")
            return 0
        print(f"{out} is missing or stale: run python scripts/export_site_data.py")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
