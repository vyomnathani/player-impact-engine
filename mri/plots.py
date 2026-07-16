"""Static matplotlib plots for the README (dataviz). Writes PNGs to reports/.

Design follows the dataviz method: a fixed two-hue categorical identity
(Messi = blue, Ronaldo = orange; validated colourblind-safe, worst adjacent
CVD dE ~97), text in ink tokens (never the series colour), a recessive y-grid,
honest zero-based axes, direct value labels, and a legend for the two series.
"""
from __future__ import annotations

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt   # noqa: E402
import pandas as pd               # noqa: E402

from . import career_totals, career   # noqa: E402

# ---- dataviz palette (validated) --------------------------------------------
MESSI = "#2a78d6"     # categorical slot 1 (blue)
RON = "#eb6834"       # categorical slot 8 (orange)
INK = "#0b0b0b"       # primary text
INK2 = "#52514e"      # secondary text
MUTED = "#898781"     # axis / tick labels
GRID = "#e1e0d9"      # hairline gridline
BASE = "#c3c2b7"      # baseline / axis
SURFACE = "#fcfcfb"   # chart surface

TOTALS = {"Messi": "data/raw/career_totals_messi.csv",
          "Ronaldo": "data/raw/career_totals_ronaldo.csv"}
COLOR = {"Messi": MESSI, "Ronaldo": RON}


def _style(ax, title, ylabel=None):
    ax.set_facecolor(SURFACE)
    ax.figure.set_facecolor(SURFACE)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(BASE)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.set_title(title, color=INK, fontsize=13, fontweight="bold", loc="left", pad=12)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2, fontsize=10)


def _label_bars(ax, bars, fmt="{:.0f}", dy=0):
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + dy, fmt.format(h),
                ha="center", va="bottom", color=INK2, fontsize=9, fontweight="bold")


def _summaries():
    return {n: career_totals.career_summary(career_totals.load_totals(p))
            for n, p in TOTALS.items() if os.path.exists(p)}


def plot_totals(outdir="reports"):
    s = _summaries()
    if len(s) < 2:
        return None
    metrics = [("Goals", "goals"), ("Assists", "assists"), ("Goals + Assists", "ga")]
    x = range(len(metrics))
    w = 0.38
    fig, ax = plt.subplots(figsize=(8, 4.6))
    b1 = ax.bar([i - w / 2 for i in x], [s["Messi"][k] for _, k in metrics], w,
                label="Messi", color=MESSI, zorder=3)
    b2 = ax.bar([i + w / 2 for i in x], [s["Ronaldo"][k] for _, k in metrics], w,
                label="Ronaldo", color=RON, zorder=3)
    _label_bars(ax, b1, dy=6)
    _label_bars(ax, b2, dy=6)
    ax.set_xticks(list(x))
    ax.set_xticklabels([m for m, _ in metrics])
    _style(ax, "Career output — all competitions, club + country (to July 2026)")
    ax.legend(frameon=False, loc="upper right", fontsize=10, labelcolor=INK2)
    ax.margins(y=0.15)
    return _save(fig, outdir, "career_totals")


def plot_by_scope(outdir="reports"):
    s = _summaries()
    if len(s) < 2:
        return None
    names = ["Messi", "Ronaldo"]
    club = [s[n]["club_goals"] for n in names]
    country = [s[n]["country_goals"] for n in names]
    fig, ax = plt.subplots(figsize=(7, 4.6))
    # stacked club (solid) + country (lighter), 2px surface gap via edgecolor
    bc = ax.bar(names, club, 0.5, color=[COLOR[n] for n in names],
                edgecolor=SURFACE, linewidth=2, zorder=3, label="Club")
    bq = ax.bar(names, country, 0.5, bottom=club,
                color=[COLOR[n] for n in names], alpha=0.45,
                edgecolor=SURFACE, linewidth=2, zorder=3, label="Country")
    for n, c, q in zip(names, club, country):
        ax.text(n, c / 2, f"{c}", ha="center", va="center", color="white", fontsize=10, fontweight="bold")
        ax.text(n, c + q / 2, f"{q}", ha="center", va="center", color=INK, fontsize=10, fontweight="bold")
        ax.text(n, c + q + 8, f"{c + q}", ha="center", va="bottom", color=INK, fontsize=11, fontweight="bold")
    _style(ax, "Career goals — club vs country", "goals")
    # identity legend: club solid, country faded (patches)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(facecolor=MUTED, label="Club"),
                       Patch(facecolor=MUTED, alpha=0.45, label="Country")],
              frameon=False, loc="upper left", fontsize=9, labelcolor=INK2)
    ax.margins(y=0.15)
    return _save(fig, outdir, "goals_club_vs_country")


def plot_by_competition(outdir="reports"):
    if not all(os.path.exists(p) for p in TOTALS.values()):
        return None
    frames = {}
    for n, p in TOTALS.items():
        d = career_totals.by_competition(career_totals.load_totals(p))[["competition", "goals"]]
        frames[n] = d.set_index("competition")["goals"]
    merged = pd.DataFrame(frames).fillna(0)
    merged["tot"] = merged.sum(axis=1)
    merged = merged.sort_values("tot", ascending=True).tail(9)   # top competitions
    fig, ax = plt.subplots(figsize=(8.5, 6))
    y = range(len(merged))
    h = 0.38
    b1 = ax.barh([i + h / 2 for i in y], merged["Messi"], h, color=MESSI, label="Messi", zorder=3)
    b2 = ax.barh([i - h / 2 for i in y], merged["Ronaldo"], h, color=RON, label="Ronaldo", zorder=3)
    for bars in (b1, b2):
        for b in bars:
            wv = b.get_width()
            if wv > 0:
                ax.text(wv + 3, b.get_y() + b.get_height() / 2, f"{wv:.0f}",
                        va="center", color=INK2, fontsize=8, fontweight="bold")
    ax.set_yticks(list(y))
    ax.set_yticklabels(merged.index)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8, zorder=0)
    ax.yaxis.grid(False)
    ax.set_facecolor(SURFACE); ax.figure.set_facecolor(SURFACE)
    for sname in ("top", "right"):
        ax.spines[sname].set_visible(False)
    for sname in ("left", "bottom"):
        ax.spines[sname].set_color(BASE)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.set_axisbelow(True)
    ax.set_title("Goals by competition (club categories + international)", color=INK,
                 fontsize=13, fontweight="bold", loc="left", pad=12)
    ax.legend(frameon=False, loc="lower right", fontsize=10, labelcolor=INK2)
    ax.margins(x=0.12)
    return _save(fig, outdir, "goals_by_competition")


def plot_decisiveness(outdir="reports"):
    try:
        dfs = {n: career.load(p) for n, p in
               {"Messi": "data/raw/messi_goals.csv", "Ronaldo": "data/raw/ronaldo_goals.csv"}.items()}
        intl = {n: career.load_intl(f"data/raw/intl_goals_{n.lower()}.csv") for n in dfs}
    except FileNotFoundError:
        return None
    cd = {n: career.career_decisiveness(dfs[n], intl[n]) for n in dfs}
    names = ["Messi", "Ronaldo"]
    club = [cd[n]["club"] for n in names]
    country = [cd[n]["country"] for n in names]
    x = range(len(names))
    w = 0.38
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    b1 = ax.bar([i - w / 2 for i in x], club, w, color=[COLOR[n] for n in names], zorder=3)
    b2 = ax.bar([i + w / 2 for i in x], country, w, color=[COLOR[n] for n in names],
                alpha=0.45, edgecolor=SURFACE, linewidth=1.5, zorder=3)
    _label_bars(ax, b1, dy=3)
    _label_bars(ax, b2, dy=3)
    ax.set_xticks(list(x)); ax.set_xticklabels(names)
    _style(ax, "Realised decisiveness — club vs country (separate axes)", "weighted decisiveness")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(facecolor=MUTED, label="Club (2002–2023, penalties discounted)"),
                       Patch(facecolor=MUTED, alpha=0.45, label="Country (tournament-weighted)")],
              frameon=False, loc="upper left", fontsize=8.5, labelcolor=INK2)
    ax.margins(y=0.18)
    cap = ("Club and country are different populations; a single combined score is "
           "assumption-dependent.\nCombined (mid): "
           + "   ".join(f"{n} {cd[n]['combined']}" for n in names))
    fig.text(0.5, -0.02, cap, ha="center", va="top", color=MUTED, fontsize=8.5)
    return _save(fig, outdir, "decisiveness_axes")


def _save(fig, outdir, name):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, f"{name}.png")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    return path


def generate_all(outdir="reports"):
    paths = []
    for fn in (plot_totals, plot_by_scope, plot_by_competition, plot_decisiveness):
        try:
            p = fn(outdir)
        except Exception as e:   # a missing data file shouldn't crash the whole run
            print(f"  skipped {fn.__name__}: {e}")
            p = None
        if p:
            paths.append(p)
    return paths


if __name__ == "__main__":
    print("wrote:", generate_all())
