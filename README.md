# Undervisited Radar — Rank the Next Roblox Breakout

Entry for the make.fun competition
`u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`.

## What it does

`main.py` reads one JSON snapshot of Roblox game records and writes a
ranked shortlist of at most 10 game ids — the games under 25,000 total
visits most likely to pass 100,000 visits within the following 30 days.

Each game is scored by a projected 30-day visit total divided by the
visits it still needs:

- **Recent level**: the median of the non-zero daily visits of the last
  5 days (robust to a single huge day).
- **Growth**: the game's own daily growth rate, from the median of the
  first 5 days to the median of the last 5, capped at +13%/day and
  floored at −3%/day, projected forward 30 days.
- **Staying power**: the score is weighted by favorites/visits and by
  average session length (each to the power 0.5). In the practice set,
  breakouts have median favorites ratio 0.069 vs 0.046 for other games,
  and median session 17 vs 13 minutes.
- **Spike penalty**: a game's biggest day divided by the median of its
  non-zero days. Genuine growers stay under ~7x; one-day spikes that
  fade reach 20–50x, so above 6x the score is scaled by (6/spike)².

**Week type** is read from the platform drift of the established games
(≥ 25,000 visits): last-3-days total over first-3-days total.

- Below 0.95 → a week where nothing breaks out: output `[]`
  (worth 5 points per hidden no-breakout test).
- At or above 1.20 → a viral week: 10 picks.
- In between → 5 picks when the eligible games' own drift is ≥ 2.5
  (a normal week), else 3 picks (a quiet week). With only 2–4
  breakouts in a quiet week, extra wrong picks dilute the DCG score,
  so few picks score better than ten.

Games that are flat at the snapshot and only start rising in the
following 30 days show nothing in the data; they are not chased.

## How to run

As the grader runs it (no arguments):

```
python3 main.py
```

It reads the single `*.in` file found in `/input` and writes
`/output/<id>.out`.

Locally:

```
python3 main.py <input.json> [<output.json>]
```

With no output path the answer goes to stdout.

## How to test

Against the kit's practice set (the checker prints each case's score
and whether it passes its bar of 0.4):

```
for id in ex1 p01 p02 p03 p04 p05 p06 p07 p08 p09 p10 p11 p12; do
  python3 main.py <kit>/examples/input/$id.in /tmp/$id.out
  node <kit>/examples/reference/checker/pack/main.ts \
    <kit>/examples/input/$id.in <kit>/examples/reference/$id.out /tmp/$id.out
done
```

Results on the public set: **13/13 pass** (ex1 scores 1.0; practice
cases 0.45–1.0, total DCG 9.30/13). Each case runs in ~0.05 s,
far under the 2 s cap. Two runs write byte-identical output:
pure arithmetic, no randomness, no network, Python 3.13 stdlib only.

## Files

- `main.py` — the program (Python 3.13, stdlib only).
- `README.md` — this file.
- `LICENSE` — MIT license.
