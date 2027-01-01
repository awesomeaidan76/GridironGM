"""
Careers over many seasons: does potential mean something, and do careers differ?

    python tools/career_probe.py [seasons] [seed] [--save file.pkl]
    python tools/career_probe.py --report file.pkl [file2.pkl ...]

Simulates a new league and follows every player from season to season (~20 s a season, no UI), then prints:
  1. talent levels each season (a stability check);
  2. prospects: how different the ceilings of young players with the same rating are;
  3. potential's worth: what it says about a career peak beyond the current rating;
  4. draft classes: how prospects finish against the ceiling they were drafted with;
  5. trajectories: when players peak, how steady growth is, how fast each development speed grows;
  6. what drives growth: work ethic, coaching, playing time, injuries;
  7. decline by age, and how far players of the same age differ;
  8. what clubs pay for potential: draft order, trade value and rookies' roster spots.
"""
import math
import os
import pickle
import random
import statistics as st
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)


def snapshot(lg):
    """{player id: row} for every rostered player and free agent."""
    import development as dev
    import staff
    import trades
    out = {}
    for t in list(lg.teams.values()) + [None]:
        for p in (t.roster if t else lg.free_agents):
            grow, prime, _ = p.curve()
            missed = sum(w for (y, _, w) in p.injury_history if y == lg.year - 1)
            lo, hi = p.scouted_pot_range(10)
            out[p.id] = {
                "age": p.age, "pos": p.position, "ca": p.ca, "pa": p.pa, "ovr": p.ovr, "pot": p.pot,
                "lo": lo, "hi": hi, "grow": grow, "prime": prime, "team": t.abbr if t else None,
                "ps": bool(getattr(p, "ps", False)), "pro": p.years_pro, "work": p.hidden.get("work_rate", 50),
                "share": dev.snap_share(p, p.last_season_gs), "missed": missed,
                "coach": staff.dev_rating(t, p.position) if t else 0,
                "draft": (p.draft or {}).get("year"), "pick": (p.draft or {}).get("pick"),
                "speed": p.dev_speed() if hasattr(p, "dev_speed") else None,
                "tv": trades.trade_value(p, lg) if t and p.age <= 26 else None,
            }
    return out


def simulate(n, seed, log=True):
    from season import advance
    from worldgen import new_league
    random.seed(seed)
    lg = new_league(user_abbr="DAL", seed=seed)
    snaps = [snapshot(lg)]
    for s in range(n):
        t0 = time.time()
        while True:
            advance(lg)
            if lg.phase == "regular" and lg.week == 0:
                break
        snaps.append(snapshot(lg))
        if log:
            print(f"season {s + 1}/{n} in {time.time() - t0:.0f}s", flush=True)
    return snaps


# ── Small statistics ──────────────────────────────────────────────────────────

def corr(xs, ys):
    if len(xs) < 3:
        return 0.0
    sx, sy = st.pstdev(xs), st.pstdev(ys)
    if not sx or not sy:
        return 0.0
    mx, my = st.mean(xs), st.mean(ys)
    return sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / len(xs) / sx / sy


def partial(xs, ys, zs):
    """Correlation of x and y with z held level."""
    a, b, c = corr(xs, ys), corr(xs, zs), corr(ys, zs)
    d = math.sqrt(max(1e-9, (1 - b * b) * (1 - c * c)))
    return (a - b * c) / d


def pct(vals, q):
    v = sorted(vals)
    return v[min(len(v) - 1, int(q * len(v)))] if v else float("nan")


def dist(vals):
    return f"p10 {pct(vals, .1):.0f}  p25 {pct(vals, .25):.0f}  p50 {pct(vals, .5):.0f}  " \
           f"p75 {pct(vals, .75):.0f}  p90 {pct(vals, .9):.0f}  (n {len(vals)})"


# ── Report ────────────────────────────────────────────────────────────────────

def field(x):
    return x["pos"] not in ("K", "P", "FB")


def report(runs):
    """runs: a list of simulated leagues, each a list of snapshots."""
    print("\n1. TALENT (rostered, average league)   90+  82+  74+  mean OVR 26-30   mean OVR all")
    for i in range(min(len(r) for r in runs)):
        v = [x for r in runs for x in r[i].values() if x["team"] and x["pos"] not in ("K", "P")]
        pr = [x["ovr"] for x in v if 26 <= x["age"] <= 30]
        n = len(runs)
        print(f"   {i:3d}  {sum(x['ovr'] >= 90 for x in v) / n:14.0f} {sum(x['ovr'] >= 82 for x in v) / n:4.0f} "
              f"{sum(x['ovr'] >= 74 for x in v) / n:4.0f}   {st.mean(pr):5.1f}   {st.mean(x['ovr'] for x in v):5.1f}")

    print("\n2. PROSPECTS: potential of rostered players aged 21-23 with the same rating")
    for lo in (50, 56, 62, 68, 74):
        v = [x["pot"] for r in runs for s in r[2:] for x in s.values()
             if x["team"] and field(x) and x["age"] <= 23 and lo <= x["ovr"] < lo + 4]
        if len(v) > 10:
            print(f"   OVR {lo}-{lo + 3}: {dist(v)}  spread (sd) {st.pstdev(v):.1f}  "
                  f"85+ {sum(a >= 85 for a in v) / len(v):.0%}  little room (<6) "
                  f"{sum(a < lo + 8 for a in v) / len(v):.0%}")

    # Peaks actually reached by young players followed for at least five seasons
    rows = []
    for r in runs:
        for i, s in enumerate(r[:-5]):
            if i < 1:
                continue
            for pid, x in s.items():
                if not field(x) or x["pro"] != 0 or x["age"] > 24:
                    continue
                later = [r[j][pid] for j in range(i, len(r)) if pid in r[j]]
                if any(y["pos"] != x["pos"] for y in later):
                    continue
                rows.append((x, later))
    print(f"\n3. WHAT POTENTIAL SAYS about the best rating a rookie later reached ({len(rows)} rookies)")
    if len(rows) > 20:
        o, p = [x["ovr"] for x, _ in rows], [x["pot"] for x, _ in rows]
        m = [(x["lo"] + x["hi"]) / 2 for x, _ in rows]
        k = [max(y["ovr"] for y in l) for _, l in rows]
        print(f"   correlation with his peak: rating today {corr(o, k):.2f}, true potential {corr(p, k):.2f}, "
              f"scouted potential {corr(m, k):.2f}")
        print(f"   ...with the rating held level: true potential {partial(p, k, o):.2f}, "
              f"scouted potential {partial(m, k, o):.2f}")
        kept = [(x, l) for x, l in rows if len(l) >= 6 or l[-1]["age"] >= x["grow"]]
        print(f"\n4. DRAFT CLASSES: best rating reached minus the potential he came in with "
              f"({len(kept)} rookies who stayed in football)")
        for name, f in (("everyone", lambda x: True), ("top-40 picks", lambda x: (x["pick"] or 999) <= 40),
                        ("picks 41-140", lambda x: 40 < (x["pick"] or 999) <= 140),
                        ("later and undrafted", lambda x: (x["pick"] or 999) > 140)):
            d = [max(y["ovr"] for y in l) - x["pot"] for x, l in kept if f(x)]
            if len(d) < 5:
                continue
            n = len(d)
            print(f"   {name:20s} beat it by 4+ {sum(a >= 4 for a in d) / n:4.0%} | near it "
                  f"{sum(-4 < a < 4 for a in d) / n:4.0%} | 4-11 short {sum(-12 < a <= -4 for a in d) / n:4.0%} | "
                  f"12+ short {sum(a <= -12 for a in d) / n:4.0%}  (n {n})")
        late = [x["ovr"] for x, l in kept for y in [max(l, key=lambda z: z["ovr"])] if (x["pick"] or 999) > 140
                and y["ovr"] >= 82]
        print(f"   late-round and undrafted players who became 82+: {len(late)}")

    print("\n5. TRAJECTORIES")
    peaks, gr = [], []
    yearly = defaultdict(list)
    speeds = defaultdict(list)
    drivers = []
    for r in runs:
        seen = defaultdict(list)
        for i, s in enumerate(r):
            for pid, x in s.items():
                seen[pid].append(x)
        for l in seen.values():
            if not field(l[0]) or any(y["pos"] != l[0]["pos"] for y in l):
                continue
            ch = [(a, b, b["ovr"] - a["ovr"]) for a, b in zip(l, l[1:]) if b["age"] == a["age"] + 1]
            for a, b, d in ch:
                yearly[min(33, b["age"])].append(d)
                if a["age"] < a["grow"] - 1 and a["pa"] - a["ca"] >= 8 and a["team"]:
                    drivers.append((d, a["pa"] - a["ca"], a["work"], a["coach"], b["share"], b["missed"]))
                    if a["speed"]:
                        speeds[a["speed"]].append(d)
            young = [d for a, b, d in ch if a["age"] < a["grow"] - 1]
            gr += list(zip(young, young[1:]))
            if len(l) >= 7 and l[0]["age"] <= 25 and l[-1]["age"] >= 29 and l[-1]["ovr"] < max(y["ovr"] for y in l):
                peaks.append(max(l, key=lambda y: y["ovr"])["age"])
    if peaks:
        print("   age of a career peak: " + dist(peaks))
    if gr:
        print(f"   yearly growth carries over to next year: r = {corr([a for a, _ in gr], [b for _, b in gr]):.2f} "
              "(0 = every year is a fresh draw)")
    for sp, v in sorted(speeds.items(), key=lambda kv: -st.mean(kv[1])):
        print(f"   {sp:10s} development: {st.mean(v):+.1f} OVR a year while growing (n {len(v)})")

    print("\n6. WHAT DRIVES GROWTH (OVR a year, room left held level; lowest third against highest third)")
    for name, k in (("work ethic", 2), ("coaching", 3), ("playing time", 4)):
        base = sorted(drivers, key=lambda d: d[k])
        n = len(base) // 3
        if n < 10:
            continue
        r = partial([d[k] for d in drivers], [d[0] for d in drivers], [d[1] for d in drivers])
        print(f"   {name:13s} {st.mean(d[0] for d in base[:n]):+.1f} -> {st.mean(d[0] for d in base[-n:]):+.1f}"
              f"   partial r {r:.2f}")
    hurt = [d[0] for d in drivers if d[5] >= 8]
    fine = [d[0] for d in drivers if d[5] < 2]
    if len(hurt) > 10:
        print(f"   missed 8+ weeks {st.mean(hurt):+.1f} (n {len(hurt)}), healthy {st.mean(fine):+.1f}")
    r = corr([d[1] for d in drivers], [d[0] for d in drivers])
    print(f"   room left to grow: r {r:.2f}")

    print("\n7. YEARLY CHANGE BY AGE: mean and spread (p10 to p90)")
    for a in range(22, 34):
        v = yearly[a]
        if len(v) >= 8:
            print(f"   turning {a}{'+' if a == 33 else ' '}: {st.mean(v):+5.1f}   {pct(v, .1):+3.0f} to {pct(v, .9):+3.0f}")

    print("\n8. WHAT CLUBS PAY FOR: rookies, with the rating held level")
    rk = [x for r in runs for s in r[2:] for x in s.values() if x["pro"] == 0 and field(x) and x["pick"] and x["team"]]
    if len(rk) > 20:
        o = [x["ovr"] for x in rk]
        pk = [-math.log(x["pick"]) for x in rk]
        print(f"   draft position follows: rating {corr(o, pk):.2f}, true potential {corr([x['pot'] for x in rk], pk):.2f} "
              f"(rating held level {partial([x['pot'] for x in rk], pk, o):.2f})")
    for lo in (62, 68, 74):
        v = [x for r in runs for s in r[2:] for x in s.values() if x["tv"] and field(x) and x["age"] <= 24
             and lo <= x["ovr"] < lo + 4]
        a = [x["tv"] for x in v if x["pot"] - x["ovr"] < 6]
        b = [x["tv"] for x in v if x["pot"] - x["ovr"] >= 14]
        if len(a) > 5 and len(b) > 5:
            print(f"   trade value at OVR {lo}-{lo + 3}, 24 or younger: little room {st.mean(a):.1f} (n {len(a)}), "
                  f"14+ points of room {st.mean(b):.1f} (n {len(b)})")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--report":
        report([pickle.load(open(f, "rb")) for f in args[1:]])
        sys.exit()
    save = None
    if "--save" in args:
        i = args.index("--save")
        save = args[i + 1]
        del args[i:i + 2]
    n = int(args[0]) if args else 10
    sd = int(args[1]) if len(args) > 1 else 7
    snaps = simulate(n, sd)
    if save:
        with open(save, "wb") as f:
            pickle.dump(snaps, f)
    report([snaps])
