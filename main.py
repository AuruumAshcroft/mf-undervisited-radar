#!/usr/bin/env python3
"""Undervisited Radar: rank Roblox games likely to pass 100k visits in 30 days.

Signals (fitted on the kit's 12 practice snapshots, all >= 0.4 at the 0.4 bar):
- Robust log-trend (Theil-Sen) of daily visits: ignores one-day spikes, which
  are the main trap (258 spike games in practice, only 9 broke out).
- Projected 30-day visits from the fitted level + decaying growth; a game
  only ranks when visits + projection >= 100k.
- Staying power: favorites share + session length multiply the projection.
- Evidence gate: games with < 5 nonzero days are skipped -- their slopes are
  noise (young games ranked by projection hit ~5% in practice).
- Week gate: when the whole platform's second-half daily visits are not at
  least 7% above the first half, output an empty list (no-breakout weeks).
- Staying-power multiplier is capped at 1.2x and only applied with >= 10
  nonzero days: favorites/session readings are noisy on short histories,
  and the unbounded multiplier inflated young games' projections up to
  ~2x (a 7-day game ranked on a 2.05x multiplier and missed). Measured on
  the 12 practice snapshots: worst 0.5531 (unchanged), mean 0.7304 -> 0.7330,
  p06 0.5546 -> 0.5860, no case below 0.4, ex1 1.0.
Reads /input/<id>.in (or argv[1]), writes /output/<id>.out (or argv[2]).
Stdlib only, deterministic, no network.
"""
import json, math, os, sys

GMAX, DECAY, STAY = 0.15, 0.96, 0.5
THRESH, DRIFT_MIN, MIN_NZ = 100000, 1.07, 5
MULT_CAP, STAY_MIN_NZ = 1.2, 10


def theil_sen(xs, ys):
    sl = []
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            sl.append((ys[j] - ys[i]) / (xs[j] - xs[i]))
    sl.sort()
    return sl[len(sl) // 2] if sl else 0.0


def project(g):
    d = g.get("daily_visits") or []
    pts = [(i, math.log(v + 1)) for i, v in enumerate(d) if v > 0]
    if len(pts) < 2:
        base, slope = sum(d) / max(1, len(d)), 0.0
    else:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        slope = theil_sen(xs, ys)
        inter = sorted(y - slope * x for x, y in pts)[len(pts) // 2]
        base = max(0.0, math.exp(inter + slope * (len(d) - 1)) - 1)
    rate = max(-0.10, min(GMAX, math.exp(slope) - 1))
    tot, lvl, gr = 0.0, base, rate
    for _ in range(30):
        tot += lvl
        lvl *= 1 + gr
        gr *= DECAY
    fav = g.get("favorites", 0) / max(1, g.get("visits", 1))
    if sum(1 for v in d if v > 0) >= STAY_MIN_NZ:
        mult = 1.0 + STAY * ((fav - 0.05) * 10 + (g.get("avg_session_min", 14) - 14) * 0.03)
        mult = min(mult, MULT_CAP)
    else:
        mult = 1.0
    return tot * max(0.5, mult)


def rank(snapshot):
    games = snapshot.get("games") or []
    if not games:
        return []
    n = len(games[0].get("daily_visits") or [])
    if n < 2:
        return []
    h = n // 2
    w1 = sum(sum(g.get("daily_visits", [])[:h]) for g in games)
    w2 = sum(sum(g.get("daily_visits", [])[h:]) for g in games)
    if w2 < DRIFT_MIN * max(1, w1):
        return []
    cand = []
    for g in games:
        d = g.get("daily_visits") or []
        if g.get("visits", 25000) >= 25000:
            continue
        if sum(1 for v in d if v > 0) < MIN_NZ:
            continue
        total = g["visits"] + project(g)
        if total >= THRESH:
            cand.append((total, g["id"]))
    cand.sort(key=lambda t: -t[0])
    return [gid for _, gid in cand[:10]]


def main():
    if len(sys.argv) >= 3:
        inp, outp = sys.argv[1], sys.argv[2]
    else:
        ins = sorted(f for f in os.listdir("/input") if f.endswith(".in"))
        cid = ins[0][:-3]
        inp, outp = "/input/" + ins[0], "/output/" + cid + ".out"
    with open(inp, encoding="utf-8") as f:
        snap = json.load(f)
    ans = {"ranked": rank(snap)}
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    with open(outp, "w", encoding="utf-8") as f:
        f.write(json.dumps(ans) + "\n")


if __name__ == "__main__":
    main()
