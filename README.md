# Messi vs Ronaldo — complete career production & realised impact (no xG)

A reproducible, **no-xG** comparison of Lionel Messi and Cristiano Ronaldo built in two tiers:

- **Tier 2 — complete career production (neutral).** Every senior goal and assist, club **and**
  country, brought to **July 2026** and sourced with full provenance. This is the headline, presented
  even-handedly with no "winner" claim.
- **Tier 1 — realised decisiveness (the model's verdict).** A rigorous, minute-neutral model that
  values each *actual* goal by the league-points swing of the scoreline it produced, weighted by
  competition, stage, opponent and goal type (penalties discounted), plus **trophy counterfactuals**
  that re-run La Liga and the Champions League *without* each player. Kept honest and clearly scoped;
  tucked into an expandable section below.

> Every headline figure is cross-verified and recorded in [`data/raw/PROVENANCE.md`](data/raw/PROVENANCE.md).
> Where sources disagree, the gap is written down rather than averaged away.

---

## Career production (all competitions, club + country, to July 2026)

| | Messi | Ronaldo |
|---|--:|--:|
| **Goals** | **919** | **976** |
| — club | 794 | 830 |
| — country | 125 (Argentina) | 146 (Portugal) |
| **Assists** | **419** | 306 |
| — club | 354 | 264 |
| — country | 65 (record) | 42 |
| **Goals + assists** | **1,338** | 1,282 |

![Career output — goals, assists, G+A](reports/career_totals.png)

Messi leads on total goal involvements (1,338 vs 1,282) and **decisively on assists** (419 vs 306);
Ronaldo leads on raw goals (976 vs 919), carried by a longer career and international volume.

![Goals — club vs country](reports/goals_club_vs_country.png)
![Goals by competition](reports/goals_by_competition.png)

*Goals are itemised by competition (Wikipedia career-statistics tables + the per-goal international
lists). Assists are recorded at the **team** level and are not split per competition — see Limitations.*

---

<details>
<summary><b>▶ The model's verdict — realised decisiveness &amp; trophy counterfactuals (click to expand)</b></summary>

This is the opinionated layer. It is deliberately separated from the neutral numbers above because it
encodes explicit, tunable assumptions about how much different goals *mattered*.

### Combined career decisiveness — goals + assists

The single weighted-impact score. Goals are valued per-goal (scoreline swing × competition/stage ×
opponent × penalty discount); **assists are folded in at 0.75× the average goal in the same scope**, so
a goal always outweighs an assist.

![Combined career decisiveness — goals + assists](reports/decisiveness_axes.png)

| | Messi | Ronaldo |
|---|--:|--:|
| Goals decisiveness (club 2002–2023 + country) | 398.2 | **419.7** |
| Assists decisiveness (0.75× weight) | **151.0** | 112.2 |
| **COMBINED** | **549.2** | 531.9 |
| — club goals + assists | 338.3 + 127.6 | 343.0 + 95.7 |
| — country goals + assists | 59.9 + 23.4 | 76.7 + 16.5 |

**Goals alone favour Ronaldo (419.7 > 398.2); once assists are added — even weighted below goals — it
flips to Messi (549.2 > 531.9),** because Messi's assist edge (419 vs 306) is large. The flip holds at
any assist weight ≥ ~0.5. Club decisiveness is near-level (Messi 338.3 vs Ronaldo 343.0); the club
weighting is 2002–2023 with penalties discounted, and internationals are tournament-weighted.

### Trophy counterfactuals — remove the player, re-run the competition

The sharpest, most honest result. Re-running the actual results without each player's contributions:

| Titles their contributions were **decisive** to | Messi | Ronaldo |
|---|--:|--:|
| **La Liga** (remove goals + assists, re-rank the table) | **3** | 1 |
| **Champions League** (re-run every knockout tie) | 0 | **3** |

- **La Liga (2014/15–2017/18):** without Messi's goals+assists Barcelona drop from champions to 3rd–4th
  in **three** title seasons; without Ronaldo, Real Madrid lose only their 2016/17 title.
- **Champions League:** Ronaldo's goals were decisive to **all three** Real Madrid titles (out in the QF
  in 2015/16 & 2016/17, the 2017/18 R16 to penalties without him); Messi's one title (2014/15) **would
  still have been won** without his goals (Suárez/Neymar carried the knockouts).
- **Stakes-weighted window swing (2014–18, penalties discounted):** Messi 119.1 vs Ronaldo 123.1 — dead
  level on La Liga, the gap is entirely the Champions League.

**The one-line verdict:** *Messi owned La Liga and leads career creation; Ronaldo owned Europe.* Both
facts fall out of the same model.

### How a goal/assist is valued

`value = decisiveness(scoreline) × competition-stage × opponent × goal-type` (assist = 0.75× the goal it creates)

- **Decisiveness** — the minute-neutral league-points swing of the scoreline the goal produced (a 1–0
  winner ≫ a 4–0 fourth goal), from the running score. No xG.
- **Competition × stage** — La Liga `1.0`; Champions League `group 1.0 → final 3.2`; **World Cup final
  `5.0` > CL final** (rarity premium); **Euro > Copa América** at every stage; qualifiers `1.0`,
  friendlies `0.3`.
- **Goal type** — an open-play goal counts full; a **penalty is credited only at its edge over an
  average taker** (≈0.22× the swing), so an open-play CL goal ≫ a World-Cup-final penalty.
- **Opponent** — finishing-position band × league-quality coefficient.

</details>

---

## Limitations & honesty

- **Tier 1 club decisiveness covers 2002–2023** (the committed per-goal club logs with real running
  scores — the competitive peak). Recent MLS/Saudi seasons are low-weight and are captured in the
  complete Tier 2 totals; they are **not** back-filled into the per-goal model, because sourcing ~200
  accurate per-goal running scores would mean inventing data.
- **International penalties are not flagged per goal** (Wikipedia's international-goal tables don't mark
  them), so the international axis treats them as open play — which **overcredits penalty-heavy
  international scorers (notably Ronaldo)**. The **club** verdict uses real per-goal penalty flags and is
  the primary honest verdict; the international axis is caveated context.
- **Intra-tournament rounds below the final aren't inferred** — a World Cup semifinal goal is weighted at
  the tournament base, not a knockout premium, unless the source labels it a final. Conservative by design.
- **Assists are recorded at the team level**, not split per competition (per-competition assist data
  isn't uniformly sourceable). Club/country totals are authoritative; per-club splits beyond the
  well-documented ones (Barcelona 269, Real Madrid 131, Inter Miami 50, Argentina 65, Portugal 42) are
  reconciled to the authoritative club total.
- The weights are **explicit assumptions**, tunable in one place (`mri/decisive.py`), and were **not**
  reverse-engineered to make either player win. The combined club+country scalar is assumption-dependent;
  the separate axes are the honest view.

Full sourcing, retrieval dates, and every reconciliation are in [`data/raw/PROVENANCE.md`](data/raw/PROVENANCE.md).

---

## Reproduce

```bash
pip install -r requirements.txt

python -m mri.compare "messi" "ronaldo"   # career totals + La Liga + all-comp + UCL counterfactual
python -m mri.career_totals               # complete goals + assists by competition/team
python -m mri.career                      # club vs country decisiveness axes + combined + sensitivity
python -m mri.decisive                    # weighted swing + La Liga trophy counterfactual
python -m mri.cl_results                  # Champions League trophy counterfactual
python -c "from mri import plots; plots.generate_all()"   # regenerate the README plots

pytest -q          # full suite (offline)
python selftest.py # dependency-light core checks
```

`compare.py` also runs a generic La Liga (2014/15–2017/18) comparison for **any** two players via the
committed shot dataset — e.g. `python -m mri.compare "bale" "griezmann"`.

## Data sources

- **Historical / peak-years:** committed per-goal club logs (2002–2023) and the La Liga shot dataset.
- **Complete career (2023–2026 + internationals + assists):** Wikipedia career-statistics and
  international-goal-list tables (parsed deterministically), cross-checked against Transfermarkt,
  messivsronaldo.app, cristiano1000goals.com and messixronaldo.com. See `data/raw/PROVENANCE.md`.
