"""
Draft class identities: how different the classes are from one another, whether the media name them well, and
that league talent is the same on average as with uniform classes. No seasons are played.

    python tools/class_probe.py [classes per identity] [seed] [--baseline]      (~15 s for 40, all cores)

Every identity (draft_classes.IDENTITIES) gets the same number of classes and is weighted by how often it comes
up, which settles the averages far sooner than rolling them. "uniform" is the setting at 0: every class alike.
Counts use true potential (Player.pot). --baseline prints the tables describe() compares a board with
(BOARD_NORM, STRENGTH_NORM, ELITE_NORM): refit them after changing how classes are made.
"""
import collections
import math
import os
import random
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import draft                                  # noqa: E402
import draft_classes as dc                    # noqa: E402
from worldgen import new_league               # noqa: E402

POS = dc.POSITIONS
CUTS = (99, 90, 84, 77)


def short(rec):
    """A class's name for counting: one named after its best man counts as that kind."""
    if " far above everyone" in rec["blurb"] or " stands alone" in rec["blurb"]:
        return "(named after two rivals)" if " stand far" in rec["blurb"] else "(named after one man)"
    return rec["label"]


def job(args):
    kind, n, seed = args
    random.seed(seed)
    lg = new_league(user_abbr="DAL", seed=seed)
    lg.pipeline = {g: 0.0 for g in lg.pipeline}        # no position running hot or cold
    real, v = ("ordinary", 0.0) if kind == "uniform" else (kind, 1.0)
    dc.step_era = lambda lg_: None                      # themes and flavors alone
    dc.roll = lambda lg_, rng=random: dc.build(real, v, rng, dc.pick_flavor(v, rng) if v else None)
    out = []
    for _ in range(n):
        lg.news = []
        cls = draft.generate_class(lg)
        s = dc.board_stats(cls)
        out.append({"n": {(c, p): sum(x.pot >= c for x in cls if x.position == p) for c in CUTS for p in POS},
                    "r1": s["r1"], "t100": s["t100"], "pro": s["pro"], "strength": s["strength"], "elite": len(s["elite"]),
                    "label": short(lg.draft_classes[lg.year + 1]),
                    "blurb": lg.draft_classes[lg.year + 1]["blurb"]})
    return kind, out


def ms(pairs):
    """Weighted mean and spread of [(value, weight)]."""
    w = sum(b for _, b in pairs)
    m = sum(a * b for a, b in pairs) / w
    return m, math.sqrt(sum(b * (a - m) ** 2 for a, b in pairs) / w)


def main(n=40, seed=1, baseline=False):
    cores = os.cpu_count() or 1
    kinds = list(dc.IDENTITIES)
    jobs = [(k, n, seed + i) for i, k in enumerate(kinds)]
    jobs += [("uniform", n, seed + 100 + i) for i in range(5)]
    with Pool(cores) as pool:
        res = collections.defaultdict(list)
        for k, out in pool.imap_unordered(job, jobs):
            res[k] += out
    tot = sum(dc.IDENTITIES[k]["weight"] for k in kinds)
    now = [(c, dc.IDENTITIES[k]["weight"] / tot / n) for k in kinds for c in res[k]]
    old = [(c, 1.0) for c in res["uniform"]]

    def count(c, cut, pos):
        return sum(c["n"][cut, p] for p in POS) if pos == "all" else c["n"][cut, pos]
    print("Prospects a class at each potential: uniform classes -> now (spread from class to class)")
    print("     " + "".join(f"{str(c) + '+':^30}" for c in CUTS))
    for pos in POS + ["all"]:
        cells = []
        for cut in CUTS:
            a, b = ms([(count(c, cut, pos), w) for c, w in old]), ms([(count(c, cut, pos), w) for c, w in now])
            cells.append(f"{a[0]:6.2f} -> {b[0]:6.2f} ({a[1]:4.1f} -> {b[1]:4.1f})")
        print(f"{pos:5}" + "  ".join(cells))
    print("\n84+ potential in an average class of each identity (all = 90+ / 84+)")
    print(" " * 11 + "".join(f"{p:>6}" for p in POS) + "     all")
    for k in ["uniform"] + kinds:
        print(f"{k:11}" + "".join(f"{sum(c['n'][84, p] for c in res[k]) / len(res[k]):6.1f}" for p in POS)
              + "   " + " / ".join(f"{sum(count(c, cut, 'all') for c in res[k]) / len(res[k]):.0f}" for cut in (90, 84)))
    print("\nWhat the media call each identity")
    for k in ["uniform"] + kinds:
        lab = collections.Counter(c["label"] for c in res[k])
        print(f"{k:12}" + ", ".join(f"{x} {100 * v / len(res[k]):.0f}%" for x, v in lab.most_common(5)))
    share = collections.Counter()
    for c, w in now:
        share[c["label"]] += w
    print("all classes: " + ", ".join(f"{x} {100 * v:.0f}%" for x, v in share.most_common(30))
          + f"; {len(share)} different names")
    if baseline:
        def f(get):
            return "({:.1f}, {:.1f})".format(*ms([(get(c), w) for c, w in now]))
        print("\nBOARD_NORM = {")
        for p in POS:
            print(f'    "{p}": ({f(lambda c: c["r1"][p])}, {f(lambda c: c["t100"][p])}, {f(lambda c: c["pro"][p])}),')
        print("}\nSTRENGTH_NORM = " + f(lambda c: c["strength"]) + "\nELITE_NORM = " + f(lambda c: c["elite"]))
    else:
        print("\nExamples")
        for k in kinds:
            print(f"  {k}: {res[k][0]['label']}. {res[k][0]['blurb']}")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(int(a[0]) if a else 40, int(a[1]) if len(a) > 1 else 1, "--baseline" in sys.argv)
