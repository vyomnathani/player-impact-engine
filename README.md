# Messi vs Ronaldo — realised decisiveness & trophy impact (2014/15–2017/18)

A reproducible, **no-xG** model of how much two players' **actual goals and assists**
mattered to their clubs' results and trophies, weighted by competition, stage and
opponent — and counterfactuals that re-run La Liga and the Champions League
*without* them to see where their teams would have finished.

It began as a shot-level impact study (finishing premium, creation, win-probability
leverage — still in `mri/winprob.py`, `metrics.py`, `creation.py`, `leverage.py`,
`baseline.py`) and grew into the realised-decisiveness comparison below.

> **Window:** La Liga 2014/15–2017/18 — the only seasons with free shot-level data
> for both, and the years that decided four Ballon d'Ors. Champions League and cups
> added from public results/goal logs.

## Headline result

| | Messi | Ronaldo |
|---|--:|--:|
| Goals (all competitions) | 198 | 198 |
| Assists (all competitions) | **84** | 55 |
| **Combined weighted swing (final score)** | **131.0** | **🏆 144.7** |
| La Liga titles their goals+assists swung | **3** | 1 |
| Champions League titles their goals decided | 0 | **3** |

**Messi owned La Liga; Ronaldo owned Europe.** On the league, Messi's goals+assists
swung three titles and he led on total production (84 assists); in the Champions
League, Ronaldo's goals were the difference in **all three** of his titles — which is
why the stakes-weighted score lands at **Ronaldo 144.7 vs Messi 131.0** and why he
won the era's Ballon d'Ors. Both facts come out of the same model.

## How a goal/assist is valued (no xG)

`value = decisiveness × competition-stage × opponent` (assist = 0.75 × the goal it creates)

- **Decisiveness** — the minute-neutral league-points swing of the scoreline the
  goal produced (a 1-0 winner ≫ a 4-0 fourth goal), from the running score. No xG.
- **Competition × stage** (progressive): La Liga `1.0`; Champions League `group 1.0 →
  R16 1.5 → QF 2.0 → SF 2.6 → Final 3.2`; **Copa del Rey final 2.0 (= 2× La Liga)**;
  Supercopa 1.3, UEFA Super Cup 1.7, Club World Cup 1.3–1.7.
- **Opponent** — finishing-position band (`1st 1.5 / 2nd–5th 1.3 / 6th–10th 1.0 /
  11th–15th 0.8 / rest 0.6`) × league-quality coefficient (PL/La Liga 1.0,
  Bundesliga 0.95, Serie A 0.90, **Ligue 1 0.80**, smaller leagues 0.45–0.72). La
  Liga opponents use their real La Liga finish; CL opponents their big-5 domestic finish.

### Combined swing by competition

| | Messi (G / A) | Ronaldo (G / A) |
|---|--:|--:|
| La Liga | 59.4 / 17.5 | 59.6 / 12.7 |
| Champions League | 23.4 / 5.3 | **50.7 / 10.8** |
| Cups | 16.2 / 9.2 | 9.6 / 1.3 |
| **Total** | **131.0** | **144.7** |

La Liga goals are dead level once opponent-weighted; the entire gap is the
Champions League.

## Where their club finishes WITHOUT them

**La Liga** — remove their goals **and assists**, recompute the table:

| Season | Messi (Barça) | Ronaldo (Real) |
|---|---|---|
| 14/15 | 1st → **4th** | 2nd → 5th |
| 15/16 | 1st → **3rd** | 2nd → 3rd |
| 16/17 | 2nd → 5th | 1st → **3rd** |
| 17/18 | 1st → **4th** | 3rd → 7th |

**Champions League** — remove their goals, re-run group → knockouts (aggregate →
away-goals → penalties). *In every season both clubs still finish top-2 of their
group without the player, so neither is ever eliminated in the group; the impact is
entirely in the knockouts:*

| Season | Messi (Barça) | Ronaldo (Real) |
|---|---|---|
| 14/15 | Won → **still wins** | out SF → **out in R16** |
| 15/16 | out QF → out QF | **WON → out in QF** |
| 16/17 | out QF → **out in R16** | **WON → out in QF** |
| 17/18 | out QF → out R16 (pens) | **WON → out in R16 (pens)** |

Strip Ronaldo's goals and Real go out in the QF or R16 every title-winning year
(his Wolfsburg hat-trick, his 5 vs Bayern…). Strip Messi's and Barça still win
14/15 — he scored only in the semi-final; Suárez and Neymar delivered the rest.

## Full careers (2002–2023)

Because nothing here needs xG, the same realised-decisiveness engine runs over both
players' **entire club careers** (`python -m mri.career`; goal logs, all
competitions/seasons), with a **league-scoring adjustment**: a goal in a
lower-scoring league produces a bigger win-probability swing, so it weighs more —
each league's real goals/game (`data/raw/league_scoring.csv`, from football-data)
feeds the win-prob model as its scoring rate.

| Career (all comps, no xG) | Messi | Ronaldo |
|---|--:|--:|
| Club goals | 704 | 710 |
| Raw decisiveness (league-neutral) | 353.5 | 373.4 |
| League-scoring adjusted | 350.1 | 368.6 |
| **+ competition/stage weight** | **377.8** | **403.8** |

Over full careers **Ronaldo leads 403.8 vs 377.8**, on Champions League volume (140
goals to 129, heavily stakes-weighted) — the same pattern as the 2014–18 window.

**Does league scoring matter? Barely — and it corrects a myth.** The real average
goals/game of the leagues they actually played:

| League (in their seasons) | goals/game |
|---|--:|
| Serie A (Ronaldo, Juventus 2018–21) | **2.92** |
| Ligue 1 (Messi, PSG) | 2.81 |
| La Liga | 2.67 |
| Premier League (Ronaldo, Man Utd era) | 2.62 |

Serie A and Ligue 1 in *these players' eras* were the **highest**-scoring, not the
lowest — the "low-scoring Serie A" idea is a 2000s stereotype. Net, the adjustment
shifts both totals only slightly (Messi −3.4, Ronaldo −4.9) and nudges the gap
Messi's way (he played in marginally lower-scoring leagues), but it doesn't change
the verdict: they competed in near-identical scoring contexts (~2.8 g/g each).

## Reproduce it

```bash
pip install -r requirements.txt

# head-to-head for ANY two La Liga players — fully offline, no network needed
python -m mri.compare "messi" "ronaldo"
python -m mri.compare "bale" "neymar"
python -m mri.compare "griezmann" "isco"

# the full machinery
python -m mri.career         # entire-career decisiveness (all comps) + league-scoring adjustment
python -m mri.decisive       # weighted swing by competition + La Liga trophy counterfactual
python -m mri.cl_results     # Champions League knockout trophy counterfactual
python -m mri.run            # the original shot-level study (finishing, leverage, creation, baseline)
```

The **La Liga** section of `compare` runs **fully offline for any player** — it reads
the committed La Liga shot dataset (`data/raw/laliga_shots/`, every match & player
2014/15–2017/18) via `mri/laliga.py`, and even derives the league table from the
match results, so it needs no Understat API at all. Names resolve by substring with
whole-word preference (`"bale"` → Gareth Bale, not "Balenziaga"). The
all-competition swing and Champions League counterfactual need the bundled per-goal
logs (`data/raw/*_goals.csv`), which ship for Messi and Ronaldo; for other players
only the La Liga section runs. (`mri/run` and `mri/decisive` still pull live
Understat shot/standings data, cached to `data/cache/`, with retry + clean errors.)

## Data sources (all free, public)

- **La Liga shots, every match & player (offline):** [douglasbc/scraping-understat-dataset](https://github.com/douglasbc/scraping-understat-dataset)
  (Understat schema) → `data/raw/laliga_shots/` — committed, so `compare`'s La Liga
  section and the league table run with no network.
- **Live shot-level (for `run`/`decisive`):** [Understat](https://understat.com) via `understatapi`,
  cached to `data/cache/` (gitignored).
- **Per-goal logs (all competitions):** [azminewasi/Cristiano-Ronaldo-Club-Goals](https://github.com/azminewasi/Cristiano-Ronaldo-Club-Goals)
  and [azminewasi/Lionel-Messi-Club-Goals](https://github.com/azminewasi/Lionel-Messi-Club-Goals)
  (season, competition, stage, opponent, minute, running score) → `data/raw/*_goals.csv`.
- **Champions League results:** [footballcsv/europe-champions-league](https://github.com/footballcsv/europe-champions-league)
  (2014–16) + [openfootball/champions-league](https://github.com/openfootball/champions-league)
  (2016–18) → `data/raw/cl_*`.
- **League scoring (goals/game per league-season):** [footballcsv/cache.footballdata](https://github.com/footballcsv/cache.footballdata)
  (football-data.co.uk mirror) → `data/raw/league_scoring.csv` — real averages that drive the
  career league-scoring adjustment.
- **Assist counts (Opta):** messivsronaldo.app (La Liga figures cross-checked exactly
  against Understat: Messi 55, Ronaldo 38).
- **Penalty baseline 0.78:** industry-standard penalty xG / ~77–78% empirical conversion.

## Honest limits

- **CL/cup assists are season counts**, not per-match — they're in the *score* but
  not the *Champions League counterfactual* (the La Liga counterfactual includes
  assists). Adding them would slightly favour Ronaldo in Europe (15 CL assists to 10).
- **Cups beyond the Champions League** (Copa del Rey, etc.) have their goals+assists
  in the score but **no round-by-round counterfactual** — that needs each cup's full
  results data (only La Liga + CL results are ingested). Barça won the Copa all four
  years; that's the one "finish without him" not yet computed.
- **Penalty shootouts** are flagged as coin-flips ("to pens"), never assumed.
- **Counterfactuals hold everything else fixed** (standard) and all **weights are
  explicit and tunable** in `mri/decisive.py` — the verdict's *direction* (Ronaldo
  ahead on CL weight) is robust; the *magnitude* moves with the weights.
- Pre-shot xG (in the original shot study) underrates elite finishers, so the
  finishing premium there is a floor.

## Layout

```
mri/
  compare.py        reproducible head-to-head CLI  (python -m mri.compare A B)
  laliga.py         offline La Liga engine (any player, no network) from the committed shots
  career.py         entire-career decisiveness across all comps + league-scoring adjustment
  decisive.py       realised decisiveness + weights + La Liga trophy counterfactual
  cl_results.py     Champions League results parsing + knockout/group counterfactual
  opponent_strength.py  per-team attack/defence ratings from league standings
  points_added.py   minute-neutral points model, penalties, teammate-adjusted split
  winprob.py        in-game win-probability / points-value model (pure, tested)
  leverage.py       scoreline reconstruction + per-goal swing (pure, tested)
  metrics.py / creation.py / baseline.py   original shot-level study
  schema.py / ingest.py   Understat normalisation + network/cache layer
data/raw/           committed datasets: La Liga shots (laliga_shots/), per-goal logs, CL results
data/cache/         Understat pulls (gitignored; re-fetched on demand)
selftest.py         dependency-free validation of the whole core
tests/              pytest equivalents
```

## Tests

```bash
python selftest.py     # dependency-free, no network
pytest -q
```
