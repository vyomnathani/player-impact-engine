# Player Impact Engine

[![tests](https://github.com/vyomnathani/player-impact-engine/actions/workflows/tests.yml/badge.svg)](https://github.com/vyomnathani/player-impact-engine/actions/workflows/tests.yml)

A Python engine that measures how much a footballer's goals and assists changed results, without
using xG. Each goal is valued by the league points its scoreline was worth to the team, weighted by
competition, stage, opponent strength and whether it was a penalty. Removing a player's goals and
assists and recomputing tables or knockout ties gives the title counterfactuals.

Two parts:

- **La Liga comparator (any player).** Every La Liga player from 2014/15 to 2017/18: goals, assists,
  league points added, and where their team would have finished without them, both with nobody
  in their place and with a replacement-level player. Runs offline from
  the committed shot data.
- **Career case study: Lionel Messi and Cristiano Ronaldo.** Every senior goal and assist for their
  elite clubs and national teams to July 2026 (Inter Miami and Al-Nassr are excluded), with a
  combined career decisiveness score and a 95% confidence interval.

All figures below are printed by the code in this repo from the committed data. Sourcing for the
career data is in [`data/raw/PROVENANCE.md`](data/raw/PROVENANCE.md).

## Quick start

Needs Python 3.11 or newer. CI runs on 3.12 and 3.13.

```bash
git clone https://github.com/vyomnathani/player-impact-engine.git
cd player-impact-engine
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

pytest -q                                   # 144 tests, offline
python -m mri.compare "messi" "ronaldo"     # any two La Liga players, 2014/15-2017/18
python -m mri.compare "griezmann" "bale"
python -m mri.career                        # career decisiveness, goals + assists, with CI
python -m mri.career_totals                 # career goals and assists by competition
python -m mri.cl_results                    # Champions League counterfactual, 2014/15-2017/18
python -m mri.sensitivity                   # how the results move when the weights change
python -c "from mri import plots; plots.generate_all()"   # regenerate the charts in reports/
python scripts/export_site_data.py          # write exports/site_data.json
```

Everything above runs without network access. `python -m mri.decisive` is an older entry point
that fetches live data from Understat. Understat has been refusing these requests, so expect it
to fail unless you already have a `data/cache/`. `mri.compare` produces the same 2014–18 results
offline.

## La Liga comparator, 2014/15–2017/18

`python -m mri.compare "messi" "ronaldo"`:

| | Lionel Messi | Cristiano Ronaldo |
|---|--:|--:|
| Goals | 140 | 134 |
| Assists | 55 | 38 |
| League points added, nobody replacing them | 82 | 74 |
| League points added, vs a replacement-level player | 61.1 | 55.4 |

Removing a player's goals and assists and giving his team nothing in return overstates him,
because somebody else would have played. So the engine also credits a replacement-level player
over the same minutes: the 25th percentile of goals + assists per 90 among La Liga regulars
(900+ minutes) in the same position group that season. For forwards that is 0.21–0.30 per 90,
against about 1.6 for Messi. The replacement's output is added as Poisson-distributed team goals,
so each match gives expected points (`mri/replacement.py`).

League position: actual → without the player → with a replacement-level player instead (points
added in brackets):

| Season | Barcelona (Messi) | Real Madrid (Ronaldo) |
|---|---|---|
| 14/15 | 1st → 4th (+18) → 2nd (+13.3) | 2nd → 5th (+19) → 5th (+16.5) |
| 15/16 | 1st → 3rd (+16) → 3rd (+11.2) | 2nd → 3rd (+18) → 3rd (+11.6) |
| 16/17 | 2nd → 5th (+24) → 4th (+18.6) | 1st → 3rd (+18) → 2nd (+13.4) |
| 17/18 | 1st → 4th (+24) → 3rd (+18.0) | 3rd → 7th (+19) → 4th (+13.9) |

Names resolve by whole word first, then substring, with ties broken by shot volume, so `"bale"`
finds Gareth Bale.

## Career case study: Messi and Ronaldo

### Production (elite clubs and country, to July 2026)

| | Messi | Ronaldo |
|---|--:|--:|
| Goals | 829 | 847 |
| Club goals | 704 | 701 |
| Country goals | 125 | 146 |
| Assists | 369 | 267 |
| Club assists | 304 | 225 |
| Country assists | 65 | 42 |
| Goals + assists | 1,198 | 1,114 |

![Career output: goals, assists, G+A](reports/career_totals.png)
![Goals, club vs country](reports/goals_club_vs_country.png)
![Goals by competition](reports/goals_by_competition.png)

Goals by competition. Messi: La Liga 474, Continental 129, National Cup 56, Friendly 54,
WC Qualifier 36, Other 23, Ligue 1 22, World Cup 21, Copa America 14. Ronaldo: La Liga 311,
Continental 143, Premier League 103, Serie A 81, Euro Qualifier 41, National Cup 41,
WC Qualifier 41, Friendly 22, Other 15, Nations League 15, European Championship 14, World Cup 11,
League Cup 4, Primeira Liga 3, Confederations Cup 2.

Assists are recorded per team, not per competition (see Limitations).

### Career decisiveness

`python -m mri.career`. Goals are valued one by one from their real scorelines. Assists are valued
from the real scoreline of the assisted goal where event data exists (Understat for the big-five
leagues 2014–22; StatsBomb for Messi's La Liga back to 2004/05, the 2018 and 2022 World Cups,
Euro 2020 and 2024, Copa America 2024, and Champions League finals), then weighted at 0.75 of a
goal. Assists with no event data are handled by resampling each player's measured per-assist
values, which is where the confidence interval comes from.

![Combined career decisiveness with 95% CI](reports/decisiveness_axes.png)

| | Messi | Ronaldo |
|---|--:|--:|
| Club goals | 338.3 | 339.9 |
| Country goals | 53.5 | 70.0 |
| Goals | 391.8 | 410.0 |
| Assists (0.75×) | 133.2 | 104.7 |
| Combined | 525.0 | 514.6 |
| 95% CI | 515.4 – 534.3 | 502.3 – 526.5 |
| Assists valued from a real scoreline | 176 of 369 | 59 of 267 |
| Measured assist leverage vs goals | 1.021 | 1.08 |

Ronaldo is ahead on goals. Messi's combined central estimate is higher once assists are added,
but the two confidence intervals overlap, so the model does not separate them.

### International goals by tournament

| Tournament | Messi | Ronaldo |
|---|--:|--:|
| World Cup | 22.4 (21 goals) | 7.1 (11 goals) |
| WC Qualifier | 16.7 (36) | 20.1 (41) |
| Copa America | 8.1 (14) | – |
| European Championship | – | 13.6 (14) |
| Euro Qualifier | – | 14.8 (41) |
| Nations League | – | 9.8 (15) |
| Confederations Cup | – | 1.1 (2) |
| Friendly | 6.2 (54) | 3.4 (22) |
| Total | 53.5 (125) | 70.0 (146) |

International penalties, discounted like all penalties: Messi 25, Ronaldo 22.

### 2014/15–2017/18 trophy counterfactuals

From `python -m mri.compare "messi" "ronaldo"`. The all-competition weighted swing for the window
is Messi 119.1, Ronaldo 123.1.

| | Messi | Ronaldo |
|---|--:|--:|
| La Liga titles won | 3 | 1 |
| ...lost without the player's goals and assists | 3 | 1 |
| Champions League titles won | 1 | 3 |
| ...lost without the player's goals | 0 | 2 |
| ...decided on penalties without the player's goals | 0 | 1 |
| Champions League titles kept with a replacement-level forward (expected) | 1.0 | 0.04 |

The Champions League counterfactual re-runs every knockout tie with the player's goals removed
(aggregate, then away goals, then penalties). Without Ronaldo's goals Real Madrid go out in the
quarter-finals in 2015/16 and 2016/17, and the 2017/18 round of 16 goes to penalties. With a
replacement-level forward playing every leg instead, Real Madrid keep those titles with
probability 3.2%, 0.2% and 0.4%: in 2016/17 Ronaldo scored 5 of their 6 goals against Bayern and
3 of 4 against Atlético.

## How much do the results depend on the assumptions?

`python -m mri.sensitivity` changes one weighting choice at a time and recomputes everything.

| Scenario | Career goals M / R | Career combined M / R | 2014–18 swing M / R |
|---|--:|--:|--:|
| As published | 391.8 / 410.0 | 525.0 / 514.6 | 119.1 / 123.1 |
| Assists at 0.5 of a goal | 391.8 / 410.0 | 480.6 / 479.7 | 109.4 / 116.1 |
| Assists equal to goals | 391.8 / 410.0 | 569.4 / 549.5 | 128.8 / 130.1 |
| Penalties count in full | 445.0 / 481.4 | 596.7 / 604.3 | 131.0 / 144.7 |
| Penalties count half | 410.9 / 435.6 | 550.7 / 546.8 | 123.4 / 131.1 |
| No competition/stage weighting | 365.6 / 377.7 | 490.2 / 474.0 | 108.3 / 97.2 |
| No opponent weighting | 391.8 / 410.0 | 525.0 / 514.6 | 125.4 / 119.8 |
| No league-scoring adjustment | 395.5 / 415.4 | 529.9 / 521.4 | 119.1 / 123.1 |
| International goals ×0.5 | 365.1 / 374.9 | 487.6 / 471.4 | 119.1 / 123.1 |
| International goals ×1.5 | 418.5 / 445.0 | 562.4 / 557.8 | 119.1 / 123.1 |

The career 95% intervals overlap in every scenario. Opponent weighting only applies to the
2014–18 swing.

| Replacement level | La Liga points added M / R | La Liga titles lost M / R | CL titles kept M / R |
|---|--:|--:|--:|
| None | 82.0 / 74.0 | 3 of 3 / 1 of 1 | 1.0 of 1 / 0.0 of 3 |
| 10th percentile | 69.2 / 62.5 | 3 of 3 / 1 of 1 | 1.0 of 1 / 0.01 of 3 |
| 25th percentile (default) | 61.1 / 55.4 | 3 of 3 / 1 of 1 | 1.0 of 1 / 0.04 of 3 |
| Median regular | 49.9 / 45.7 | 3 of 3 / 1 of 1 | 1.0 of 1 / 0.11 of 3 |

What holds and what doesn't:

- **Holds under every scenario:** Ronaldo is ahead on goal decisiveness; the career combined
  scores are statistically level; Messi's goals and assists swung his 3 La Liga titles and
  Ronaldo's swung his 1, even against a median replacement; Ronaldo's goals carried Real Madrid's
  three Champions League titles.
- **Depends on the weights:** who leads the combined career score (penalty weighting flips it)
  and who leads the 2014–18 swing (removing competition or opponent weighting flips it).

## Limitations

- Assist coverage is uneven. 176 of Messi's assists and 59 of Ronaldo's have event-level data. The
  rest (domestic cups, qualifiers, friendlies, Champions League group and knockout games, Ronaldo's
  2003–09 Manchester United years) are imputed from each player's measured values. Ronaldo's
  figure leans on imputation more than Messi's.
- International opponents are not weighted by strength. Club opponents are.
- The 2026 World Cup round of 32 is folded into the round of 16, the nearest stage the model
  encodes.
- The weights in `mri/decisive.py` are explicit assumptions, not fitted to anything. There is no
  ground truth for "decisiveness" to calibrate against. The sensitivity tables above show which
  conclusions depend on them. The 95% interval reflects assist imputation only, not the weights.
- The replacement baseline counts goals + assists only, so it undervalues midfielders whose
  contribution is elsewhere (Modric comes out near zero). The replacement's output is spread
  evenly over the season's matches. In the Champions League it plays the full 90 minutes of
  every leg, and group-stage goals are not re-simulated. Opponents are assumed to play the same
  way whoever is on the pitch.
- Career assists are recorded per team, so the by-competition view covers goals only.

## Site data export

`python scripts/export_site_data.py` writes [`exports/site_data.json`](exports/site_data.json) by
calling the engine on the committed data. Nothing in it is entered by hand, it has no
timestamps, and CI fails if the committed file no longer matches the engine
(`--check`).

```text
schema_version            int, currently 2 (2 added the replacement and sensitivity fields)
generated_by              "scripts/export_site_data.py"
laliga_comparator
  competition             "La Liga"
  seasons                 ["14/15", "15/16", "16/17", "17/18"]
  method                  string
  replacement             {quantile (0.25), min_minutes (900), definition}
  players[]               12 players, in this order: Messi, Cristiano Ronaldo, Luis Suárez,
                          Neymar, Benzema, Bale, Griezmann, Iniesta, Modric, Isco,
                          James Rodríguez, Aduriz
    query                 search string passed to mri.laliga.resolve
    name                  player name as it appears in the data
    goals, assists        int, La Liga 2014/15-2017/18
    points_added          int, league points the team loses without his goals + assists
    points_added_vs_replacement  float, same against a replacement-level player
    seasons[]             only seasons the player appears in
      season              "14/15" ...
      team                string
      points_added        int
      actual_position     int, final league position
      actual_points       int
      without_position    int, position after removing the player's points
      without_points      int
      minutes             int, La Liga minutes that season
      replacement_ga_per90  float, replacement level for his position group
      replacement_ga      float, replacement's expected goals + assists over his minutes
      points_added_vs_replacement      float
      without_position_vs_replacement  int, re-ranked on expected points
      without_points_vs_replacement    float
career
  scope                   string
  assist_weight           float (0.75)
  combined_ci95_overlap   bool, whether the two players' 95% intervals overlap
  players.messi | players.ronaldo
    name                  string
    totals                goals, assists, ga, club_goals, country_goals,
                          club_assists, country_assists (all int)
    goals_by_competition[] {competition, goals}
    by_team[]             {team, scope: "club"|"country", goals, assists}
    decisiveness          club_goals, country_goals, goals, assists, combined (float, 1 dp),
                          combined_ci95 [lo, hi], assist_leverage (float),
                          assists_with_real_scoreline (int), assists_total (int)
    international_by_tournament[] {competition, goals, decisiveness}
    international_penalties int
window_2014_18
  seasons                 ["14/15", "15/16", "16/17", "17/18"]
  method                  string
  players.messi | players.ronaldo
    name                  string
    combined_swing        float, all-competition weighted swing
    laliga_titles         {won, lost_without, lost_vs_replacement}
    ucl_titles            {won, lost_without, to_penalties_without,
                           expected_retained_vs_replacement}
    ucl_counterfactual[]  {season, actual, without, p_title_vs_replacement (title seasons only)},
                          strings as printed by mri.compare
sensitivity
  method                  string
  weights[]               one per scenario: scenario, description,
                          career_goals {messi, ronaldo}, career_combined {messi, ronaldo},
                          career_combined_ci95 {messi: [lo, hi], ronaldo: [lo, hi]},
                          career_combined_leader, career_ci95_overlap,
                          window_swing {messi, ronaldo}, window_swing_leader
  replacement[]           one per level: replacement_quantile,
                          players.messi | players.ronaldo: laliga_points_added,
                          laliga_titles_won, laliga_titles_lost_without, ucl_titles_won,
                          ucl_expected_titles_retained
sources[]                 strings
```

## Data and attribution

The code is MIT licensed (see [LICENSE](LICENSE)). The data in `data/raw/` comes from the sources
below and stays under their terms, not the MIT license.

| Files | Source | Terms |
|---|---|---|
| `laliga_player_seasons.csv` | [Understat](https://understat.com) La Liga player tables (minutes, goals, assists), built by `scripts/build_laliga_player_seasons.py` | Understat publishes no data license. |
| `laliga_shots/` | [Understat](https://understat.com), via [douglasbc/scraping-understat-dataset](https://github.com/douglasbc/scraping-understat-dataset) | Understat publishes no data license and the mirror repo has none. Included so the repo runs offline. |
| `assist_scorelines_*.csv` | Derived from Understat and [StatsBomb open data](https://github.com/statsbomb/open-data) | StatsBomb asks that work using its open data credit StatsBomb as the source and use its logo. Understat as above. |
| `messi_goals.csv`, `ronaldo_goals.csv` | [azminewasi/Lionel-Messi-Club-Goals](https://github.com/azminewasi/Lionel-Messi-Club-Goals), [azminewasi/Cristiano-Ronaldo-Club-Goals](https://github.com/azminewasi/Cristiano-Ronaldo-Club-Goals) | No license stated upstream. |
| `intl_goals_*.csv`, `career_totals_*.csv` | Wikipedia (international goal lists, career statistics tables), cross-checked against the sites listed in PROVENANCE.md | Wikipedia text is CC BY-SA 4.0. |
| `league_standings.csv` | [footballcsv/cache.footballdata](https://github.com/footballcsv/cache.footballdata) (football-data.co.uk results), rebuilt by `scripts/build_league_standings.py` | CC0 |
| `league_scoring.csv` | [footballcsv/cache.footballdata](https://github.com/footballcsv/cache.footballdata) | CC0 |
| `cl_2014-15.csv`, `cl_2015-16.csv` | [footballcsv/europe-champions-league](https://github.com/footballcsv/europe-champions-league) | CC0 |
| `cl_2016-17.txt`, `cl_2017-18.txt` | [openfootball/champions-league](https://github.com/openfootball/champions-league) | CC0 |

Shot and event data: Understat and StatsBomb.

## Repository layout

```text
mri/            engine (compare, laliga, career, career_totals, decisive, cl_results, ...)
tests/          pytest suite (offline)
scripts/        export_site_data.py, build_league_standings.py, build_laliga_player_seasons.py
exports/        site_data.json for the portfolio site
data/raw/       committed input data (see Data and attribution)
reports/        charts used in this README
```
