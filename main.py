#!/usr/bin/env python3
"""Undervisited Radar: rank the Roblox games most likely to break out.

Reads one JSON snapshot ({"snapshot_date": ..., "games": [...]}) and writes
{"ranked": [ids]} with at most 10 eligible games (visits < 25,000) most
likely to reach 100,000 visits within the next 30 days.

Usage (as the grader runs it):  python3 main.py
  - reads the single *.in file found in /input, writes /output/<id>.out.
Usage (local):  python3 main.py <input.json> [<output.json>]
  - with no output path the answer is written to stdout.

Method (tuned on the 12 public practice snapshots):
  * For each eligible game estimate a 30-day visit projection: a robust
    recent level (median of the non-zero daily visits of the last 5 days)
    grown at the game's own daily growth rate (median of the last 5 days
    vs median of the first 5, capped at +13%/day), and divide by the
    visits still needed to reach 100,000.
  * Weight by staying power: favorites/visits and average session length,
    each to the power 0.5 (both correlate with breakouts in the practice
    set, medians 0.069 vs 0.046 and 17 vs 13 minutes).
  * Penalise one-day spikes: a game's biggest day divided by the median of
    its non-zero days. Genuine growers stay under ~7x; spike games that
    fade reach 20-50x, so above 6x the score is scaled by (6/spike)^2.
  * Week type from the platform drift of established games (>= 25,000
    visits): last-3-days total over first-3-days total. Below 0.95 the
    week is a no-breakout week -> output []. Above 1.20 it is viral ->
    10 picks. In between, 5 picks when the eligible games' own drift is
    >= 2.5 (a normal week), else 3 picks (a quiet week). Few picks matter:
    with only 2-4 breakouts, extra wrong picks dilute the DCG score.
  * Games flat at the snapshot that only start rising in the following
    30 days show nothing in the data; they are not chased.

Deterministic: pure arithmetic, no randomness, no network, stdlib only.
Ties break on game id, so two runs write identical bytes.
"""

import json
import math
import os
import statistics
import sys

ELIGIBLE_VISITS = 25000
BREAKOUT_VISITS = 100000
FORECAST_DAYS = 30
MAX_PICKS = 10

# Tuned constants (practice set: 12/12 pass at bar 0.4, total DCG 8.30).
GROWTH_CAP = 0.13          # max daily growth rate used in the projection
GROWTH_FLOOR = -0.03       # min daily growth rate (fading games)
FAVOR_EXPONENT = 0.5       # weight of favorites/visits
SESSION_EXPONENT = 0.5     # weight of avg session length
FAVOR_REF = 0.05           # reference favorites ratio
SESSION_REF = 13.0         # reference session length (minutes)
SPIKE_START = 6.0          # spike ratio above which the penalty applies
SPIKE_EXPONENT = 2.0
NO_BREAKOUT_DRIFT = 0.95   # established-games drift below this -> []
VIRAL_DRIFT = 1.20         # established-games drift at/above this -> 10 picks
NORMAL_ELIGIBLE_DRIFT = 2.5  # eligible-games drift at/above this -> 5 picks
QUIET_PICKS = 3
NORMAL_PICKS = 5


def median(values):
    return statistics.median(values) if values else 0.0


def platform_drift(games, n_days=14):
    """Sum of daily visits, last 3 days over first 3 days, for a group."""
    if not games:
        return 1.0
    first = sum(sum(g["daily_visits"][:3]) for g in games)
    last = sum(sum(g["daily_visits"][-3:]) for g in games)
    return last / first if first > 0 else 1.0


def game_score(game):
    """Projected 30-day visits / visits still needed, quality-weighted."""
    daily = game["daily_visits"]
    visits = game["visits"]
    need = BREAKOUT_VISITS - visits
    if need <= 0:
        return 0.0
    nonzero = [v for v in daily if v > 0]
    if not nonzero:
        return 0.0
    recent = [v for v in daily[-5:] if v > 0]
    early = [v for v in daily[:5] if v > 0]
    level = median(recent)
    if level <= 0:
        return 0.0
    # Daily growth rate from the medians of the first and last windows.
    # The window centres are 9 days apart for a 14-day series.
    if len(early) >= 3 and len(recent) >= 3:
        first_level = median(early)
        if first_level > 0:
            growth = (level / first_level) ** (1.0 / 9.0) - 1.0
        else:
            growth = 0.0
    else:
        growth = 0.0
    growth = min(max(growth, GROWTH_FLOOR), GROWTH_CAP)
    if growth <= 0.001:
        projected = level * FORECAST_DAYS
    else:
        projected = level * ((1.0 + growth) ** FORECAST_DAYS - 1.0) / growth
    score = projected / need
    # Staying power: favorites ratio and session length.
    fav_ratio = game["favorites"] / visits if visits > 0 else 0.0
    score *= (max(fav_ratio, 0.005) / FAVOR_REF) ** FAVOR_EXPONENT
    session = max(float(game["avg_session_min"]), 1.0)
    score *= (session / SESSION_REF) ** SESSION_EXPONENT
    # One-day spike that fades: biggest day vs median non-zero day.
    med_nonzero = median(nonzero)
    spike = max(daily) / med_nonzero if med_nonzero > 0 else 1.0
    if spike > SPIKE_START:
        score *= (SPIKE_START / spike) ** SPIKE_EXPONENT
    return score


def rank(snapshot):
    games = snapshot.get("games", [])
    established = [g for g in games if g["visits"] >= ELIGIBLE_VISITS]
    eligible = [g for g in games if g["visits"] < ELIGIBLE_VISITS]
    drift = platform_drift(established)
    if drift < NO_BREAKOUT_DRIFT:
        return []
    scored = [(game_score(g), g["id"]) for g in eligible]
    scored.sort(key=lambda item: (-item[0], item[1]))
    if drift >= VIRAL_DRIFT:
        picks = MAX_PICKS
    elif platform_drift(eligible) >= NORMAL_ELIGIBLE_DRIFT:
        picks = NORMAL_PICKS
    else:
        picks = QUIET_PICKS
    return [gid for _, gid in scored[:picks]]


def find_case_files():
    """Locate the grader's input file: the single *.in file under /input."""
    input_dir = "/input"
    try:
        names = sorted(n for n in os.listdir(input_dir) if n.endswith(".in"))
    except OSError:
        return None, None
    if not names:
        return None, None
    stem = names[0][:-3]
    return os.path.join(input_dir, names[0]), os.path.join("/output", stem + ".out")


def main(argv):
    if len(argv) >= 2:
        in_path, out_path = argv[1], argv[2] if len(argv) >= 3 else None
    else:
        in_path, out_path = find_case_files()
        if in_path is None:
            in_path, out_path = "/dev/stdin", None
    with open(in_path, "r", encoding="utf-8") as fh:
        snapshot = json.load(fh)
    answer = json.dumps({"ranked": rank(snapshot)}, separators=(",", ":"))
    if out_path is None:
        sys.stdout.write(answer + "\n")
    else:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(answer + "\n")


if __name__ == "__main__":
    main(sys.argv)
