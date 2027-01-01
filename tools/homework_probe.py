"""
Pre-draft homework over a few classes: how many prospects raise a question and how many of those are real, what a
visit is worth, what character, trouble and medicals cost on draft day, how often scouts split and who is right, and
how good the picks are. Every class is drafted twice, with and without the homework, to compare the same prospects.

    python tools/homework_probe.py [classes] [seed]     (~20 s for the first class, ~8 s for each one after)
"""
import copy
import os
import random
import statistics as st
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import draft                    # noqa: E402
import homework as hw           # noqa: E402
import staff                    # noqa: E402
from season import advance      # noqa: E402
from worldgen import new_league  # noqa: E402


def drafted(base, year, seed, homework):
    """One class of its own, scouted and drafted by CPU clubs: (league, its class as the media rank it)."""
    points = hw.board_points, hw.media_points
    if not homework:
        hw.board_points, hw.media_points = (lambda *a: 0.0), (lambda p: 0.0)
    try:
        lg = copy.deepcopy(base)
        random.seed(seed)
        lg.year = year
        draft.generate_class(lg)
        for _ in range(17):
            staff.weekly_scouting(lg)
        staff.combine_bump(lg)
        hw.combine_week(lg)
        cls = list(lg.draft_class)
        lg.phase = "draft"
        hw.record_arguments(lg)
        while lg.draft_index < len(lg.draft_order):
            draft.ai_pick(lg)
        return lg, cls
    finally:
        hw.board_points, hw.media_points = points


def main(n, seed):
    random.seed(seed)
    t0 = time.time()
    base = new_league(user_abbr=None, seed=seed)
    base.draft_class = []
    while base.phase != "season_end":
        advance(base)
    words, meds, splits, slot = Counter(), Counter(), Counter(), defaultdict(list)
    err, taken, right, late, trouble = defaultdict(list), defaultdict(list), Counter(), Counter(), Counter()
    for i in range(n):
        lg, cls = drafted(base, base.year + i, seed * 1000 + i, True)
        _lg, plain = drafted(base, base.year + i, seed * 1000 + i, False)
        for p, high, low, line in lg.scout_calls[-1]["rows"]:
            up = p.pa >= line
            right["believer"] += up
            right["doubter"] += not up
            right["better judge"] += (high if up else low).potential > (low if up else high).potential
            right["worse judge"] += (high if up else low).potential < (low if up else high).potential
        for p in cls[:250]:
            true = hw.character(p.hidden["work_rate"], p.hidden["temperament"])
            for t in list(lg.teams.values())[::4]:
                c, w = hw.read(lg, t, p)
                v = "visited" if hw.visited(lg, t, p) else "not visited"
                words[v, w] += 1
                err[v].append(abs(c - true))
                meds[hw.medical(lg, t, p)[1]] += 1
                splits[hw.split(lg, t, p)[0]] += 1
            if p.college_trouble:
                trouble[p.college_trouble[0]] += 1
        for p in plain[:250]:
            old = p.draft["pick"] if p.draft else 270
            q = next((x for x in cls if x.name + x.position + str(x.pa) == p.name + p.position + str(p.pa)), None)
            if q is None:
                continue
            new = q.draft["pick"] if q.draft else 270
            true = hw.character(q.hidden["work_rate"], q.hidden["temperament"])
            for name, yes in (("everybody", True), ("suspended", q.college_trouble and q.college_trouble[0] == "suspended"),
                              ("arrested", q.college_trouble and q.college_trouble[0] == "arrested"),
                              ("bad medical", q.old_injury and q.old_injury["risk"] >= 1.8),
                              ("poor character", true <= -15), ("fine character", true >= 15)):
                if yes:
                    slot[name].append(new - old)
        for name, c in (("with", cls), ("without", plain)):
            taken[name] += [(p.draft["pick"], p.pa, p.hidden["work_rate"]) for p in c if p.draft]
            late[name] += sum(1 for p in c if p.draft and p.overlooked)
    for v in ("not visited", "visited"):
        tot = sum(c for (a, _w), c in words.items() if a == v)
        print(f"character, {v}: " + ", ".join(f"{w} {words[v, w] / tot:.1%}" for _f, w in hw.GRADES)
              + f"; off by {st.mean(err[v]):.1f}")
    tot = sum(meds.values())
    print("medical: " + ", ".join(f"{w} {meds[w] / tot:.1%}" for _t, w, _c in hw.MEDICAL) + " (NFL: up to 6% fail)")
    print("scouts: " + ", ".join(f"{w} {splits[w] / tot:.1%}" for w in ("Agree", "Mixed", "Split")) + f"; {dict(right)}")
    print("trouble a class (top 250): " + ", ".join(f"{k} {v / n:.1f}" for k, v in trouble.items()))
    for k, rows in slot.items():
        print(f"{k:15} {len(rows) / n:5.1f} a class: {st.mean(rows):+.1f} picks later than without the homework")
    print("(NFL: suspended in college 25 picks later, charged with a crime 15)")
    for lo, hi in ((1, 32), (33, 64), (65, 128), (129, 262)):
        print(f"picks {lo}-{hi}: " + "; ".join(
            f"{name} ceiling {st.mean(r[1] for r in x):.1f}, work rate {st.mean(r[2] for r in x):.1f}"
            for name, x in ((k, [r for r in v if lo <= r[0] <= hi]) for k, v in taken.items())))
    print("sleepers drafted: " + ", ".join(f"{k} {v / n:.1f}" for k, v in late.items()) + f" ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    main(int(a[0]) if a else 4, int(a[1]) if len(a) > 1 else 1)
