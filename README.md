# Messi vs Ronaldo — elite-career production & realised impact (no xG)

A reproducible, **no-xG** comparison of Lionel Messi and Cristiano Ronaldo across their **elite
careers** — **Inter Miami and Al-Nassr are excluded entirely** — in two tiers:

- **Tier 2 — complete production (neutral).** Every senior goal and assist for the elite clubs +
  country, to **July 2026**, sourced with full provenance. Presented even-handedly.
- **Tier 1 — realised decisiveness (the verdict).** Each *actual* goal valued by the league-points
  swing of the scoreline it produced × competition/stage × opponent × **penalty discount**; assists
  folded in **below** goals; plus trophy counterfactuals. Every international goal now carries its
  **real tournament round** and **penalty flag**.

> Elite clubs = Messi: Barcelona, PSG · Ronaldo: Sporting, Manchester United, Real Madrid, Juventus.
> Every headline figure is cross-verified in [`data/raw/PROVENANCE.md`](data/raw/PROVENANCE.md).

---

## Career production (elite clubs + country, to July 2026)

| | Messi | Ronaldo |
|---|--:|--:|
| **Goals** | **829** | **847** |
| — club | 704 | 701 |
| — country | 125 (Argentina) | 146 (Portugal) |
| **Assists** | **369** | 267 |
| — club | 304 | 225 |
| — country | 65 (record) | 42 |
| **Goals + assists** | **1,198** | 1,114 |

![Career output — goals, assists, G+A](reports/career_totals.png)

Goals are near-level (Ronaldo +18); Messi leads goal involvements by 84 and **assists by 102**.

![Goals — club vs country](reports/goals_club_vs_country.png)
![Goals by competition](reports/goals_by_competition.png)

**Messi goals by competition:** La Liga 474 · Champions League/continental 129 · Copa del Rey 56 ·
friendlies 54 · WC qualifiers 36 · Ligue 1 22 · World Cup 21 · Copa América 14.
**Ronaldo:** La Liga 311 · continental 143 · Premier League 103 · Serie A 81 · Euro qualifiers 41 ·
national cups 41 · WC qualifiers 41 · friendlies 22 · Nations League 15 · Euros 14 · World Cup 11.

*Goals are itemised by competition; assists are recorded at team level (see Limitations).*

---

<details open>
<summary><b>▶ The model's verdict — combined career decisiveness (click to collapse)</b></summary>

Goals are valued per-goal by real scoreline (swing × competition/stage × opponent × penalty
discount). **Assists are valued the same way — by the real scoreline of each assisted goal** — for
every assist with event-level data (Understat, all 5 major leagues 2014–22; StatsBomb: Messi's full
La Liga back to 2004, both World Cups, the Euros, Copa América, CL finals), then weighted at 0.75×
(goals stay superior). Assists in competitions/eras with **no open event data** (domestic cups,
qualifiers, friendlies, pre-Understat, CL group/knockout) are handled by resampling each player's
**own measured per-assist distribution** — reported as a 95% bootstrap CI, not a point guess.

![Combined career decisiveness — goals + assists with 95% CI](reports/decisiveness_axes.png)

| | Messi | Ronaldo |
|---|--:|--:|
| Goals decisiveness (100% real by scoreline) | 391.8 | **410.0** |
| Assists decisiveness (0.75×, real scoreline) | **133.2** | 104.7 |
| **COMBINED** | **525.0** | 514.6 |
| 95% CI (uncertainty from unobserved assists) | [515.4, 534.3] | [502.3, 526.5] |
| Assists valued by **real** score state | 176 / 369 (47%) | 59 / 267 (22%) |
| Measured assist leverage (real, vs goals) | ×1.02 | ×1.08 |

**Goals alone favour Ronaldo (410.0 > 391.8). Valuing assists by their real scorelines, Messi's
central estimate leads (525.0 > 514.6) — but the 95% confidence intervals overlap,** so the combined
verdict is *close, not decisive.* The empirical anchor is robust: across **235 assists with real
event-level score state**, per-assist decisiveness is ≈0.49 for both — statistically identical to
their goal decisiveness (assist leverage ≈ 1.0). Club decisiveness is dead-level (Messi 338.3 vs
Ronaldo 339.9).

### International record — real rounds & penalties

Every international goal now carries its sourced tournament round and penalty flag
(**Messi 25 international penalties, Ronaldo 22** — discounted like all penalties).

| Tournament (decisiveness) | Messi | Ronaldo |
|---|--:|--:|
| World Cup | **22.4** (21g) | 7.1 (11g) |
| WC qualifiers | 16.7 (36g) | 20.1 (41g) |
| European Championship | — | 13.6 (14g) |
| Euro qualifiers | — | 14.8 (41g) |
| Copa América | 8.1 (14g) | — |
| Nations League | — | 9.8 (15g) |
| Friendlies | 6.2 (54g) | 3.4 (22g) |
| **Country total** | **53.5** | **70.0** |

Messi's international value is concentrated in the **World Cup** (won it, top weight); Ronaldo's is
spread across more tournaments and qualifiers.

### Trophy counterfactuals — remove the player, re-run the competition

| Titles their contributions were **decisive** to | Messi | Ronaldo |
|---|--:|--:|
| **La Liga** (remove goals + assists, re-rank) | **3** | 1 |
| **Champions League** (re-run every knockout tie) | 0 | **3** |

Messi's goals+assists swung three La Liga titles (2014/15, 2015/16, 2017/18); Ronaldo's swung one
(2016/17). Ronaldo's goals were decisive to **all three** of Real Madrid's Champions League titles;
Messi's one CL title (2014/15) would still have been won without his goals.

</details>

---

## Limitations & honesty

- **Assist coverage is uneven and partly imputed.** 235 assists (Messi 176/47%, Ronaldo 59/22%) are
  valued by their **real** event-level scoreline; the rest sit in competitions/eras with no open
  event data (domestic cups, qualifiers, friendlies, pre-Understat, CL group/knockout, Ronaldo's
  2003–09 Man Utd). Those are resampled from each player's own real per-assist distribution and shown
  as a 95% CI — but the coverage asymmetry (Messi's prime is far better documented than Ronaldo's
  early career) means Ronaldo's assist figure leans more on imputation. The measured per-assist
  leverage (≈1.0 for both, from 235 real assists) is what makes the imputation defensible.
- **International opponent strength is not weighted** (a World Cup goal vs a minnow scores like one vs
  Brazil); the club model does weight opponent quality.
- The **2026 World Cup** uses a 48-team format with a Round of 32; a couple of 2026 knockout goals are
  classified as "Round of 16" (the nearest bracket the model encodes).
- Weights are **explicit, tunable assumptions** (`mri/decisive.py`), not calibrated against ground
  truth — there is no backtest for "decisiveness." The assist weight (0.75) is tunable; Messi leads
  the combined score at any assist weight ≥ ~0.5.

Full sourcing (Wikipedia international-goal lists with penalty daggers, career-statistics tables,
per-goal round research, cross-checks) is in [`data/raw/PROVENANCE.md`](data/raw/PROVENANCE.md).

---

## Reproduce

```bash
pip install -r requirements.txt

python -m mri.compare "messi" "ronaldo"   # career totals + La Liga + all-comp + UCL counterfactual
python -m mri.career_totals               # goals + assists by competition
python -m mri.career                      # combined career decisiveness (goals + assists)
python -m mri.decisive                    # weighted swing + La Liga trophy counterfactual
python -m mri.cl_results                  # Champions League trophy counterfactual
python -c "from mri import plots; plots.generate_all()"   # regenerate README plots

pytest -q          # full suite (offline)
```
