"""
draft_classes.py — every draft class is its own generation.

A class is rolled with a personality before its prospects are made. The theme (IDENTITIES) is what it is rich in:
one position (the quarterback class, the safety class), a combination (a passing class, a ground-game class, the
trenches), or a shape (one generational prospect, two rivals, a weak class with a few franchise talents, a deep class
without stars, a class whose best men nobody sees coming), or most often nothing special. A flavor (FLAVORS) is what
kind of players they are: raw, pro-ready, fast or powerful. Together they make more than a hundred kinds of class.
Every class also gets a little random texture at every position.

Eras (MOVEMENTS) are stretches of years with a common thread, and the game flows freely between them. Nothing is
scheduled: movements start, gather heat, overlap and fade year by year, and what the league rewards decides which and
for how long (pass-happy seasons, a famous star, sacks, a hot talent pipeline). The players they bring then change how
the league plays (eras.py), which calls for something else. The media notice an era once it has shown itself, and the
league's history keeps it.

Over many classes every position gets the same talent as before (the expectations are divided back out), so
league talent is unchanged on average; only the class-to-class swings grow. The "Draft class variety" setting
scales all of it (0 = the old, uniform classes).

Nobody is told the personality. The media name the class from their consensus board (describe), which usually
gets it right and sometimes does not. Years later each class is judged again on how its players actually turned
out (judge): billed as the quarterback class, it may be remembered for its pass rushers.

Plain tables and small functions, for the port.
"""
import collections
import math
import random
from functools import lru_cache

from settings import settings

POSITIONS = ["QB", "RB", "WR", "TE", "OT", "IOL", "DT", "EDGE", "LB", "CB", "S"]
OFFENSE = ["QB", "RB", "WR", "TE", "OT", "IOL"]
DEFENSE = ["DT", "EDGE", "LB", "CB", "S"]

# How each personality shapes a class.
#   weight     how often it comes up (out of all the weights), before the pipelines move it
#   pipes      position groups (eras.GROUPS) whose pipeline makes it likelier
#   deep       {position: (how many more prospects than usual, how much higher their ceilings, CA points)}
#   stars      [(position, fewest, most)] headline prospects with ceilings far above the rest; position None
#              picks one from STAR_POS for each
#   star_lift  how far above an average prospect's ceiling a headline prospect's is (CA points: low, high)
#   thin       (positions it may leave thin, fewest, most)
#   strength   the whole class, better (+) or worse (-) than usual (CA points of ceiling)
#   elite      how many of the usual scattered elite ceilings the class has (share)
THIN = (0.62, -4.0)          # a thin position: share of the usual number of prospects, ceiling change
STAR_LIFT = (45.0, 65.0)
STAR_EQUIV = 1.7             # scattered elite ceilings one headline prospect replaces (he is better than they are)
IDENTITIES = {
    "ordinary":  dict(weight=22, pipes=(), deep={}, stars=[], thin=(POSITIONS, 0, 1)),
    # one position or unit
    "qb":        dict(weight=7, pipes=("QB",), deep={"QB": (1.7, 9.0)}, stars=[("QB", 2, 3)], thin=(POSITIONS, 1, 2)),
    "receiver":  dict(weight=5, pipes=("WR",), deep={"WR": (1.7, 5.0)}, stars=[("WR", 3, 4)], thin=(POSITIONS, 1, 2)),
    "backfield": dict(weight=4, pipes=("RB",), deep={"RB": (1.8, 6.0)}, stars=[("RB", 2, 2)], thin=(POSITIONS, 1, 2)),
    "tight_end": dict(weight=3, pipes=("TE",), deep={"TE": (2.0, 6.0)}, stars=[("TE", 1, 2)], thin=(POSITIONS, 1, 1)),
    "tackle":    dict(weight=3, pipes=("OL",), deep={"OT": (1.9, 7.0)}, stars=[("OT", 2, 3)], thin=(POSITIONS, 1, 2)),
    "interior":  dict(weight=2, pipes=("OL",), deep={"IOL": (1.9, 6.0)}, stars=[("IOL", 1, 2)], thin=(POSITIONS, 1, 2)),
    "trenches":  dict(weight=3, pipes=("OL",), deep={"OT": (1.7, 5.0), "IOL": (1.5, 4.0)},
                      stars=[("OT", 2, 2), ("IOL", 0, 1)], thin=(POSITIONS, 1, 2)),
    "edge":      dict(weight=4, pipes=("DL",), deep={"EDGE": (1.9, 7.0)}, stars=[("EDGE", 2, 4)], thin=(POSITIONS, 1, 2)),
    "d_tackle":  dict(weight=3, pipes=("DL",), deep={"DT": (1.9, 6.0)}, stars=[("DT", 2, 2)], thin=(POSITIONS, 1, 2)),
    "linebacker": dict(weight=3, pipes=("LB",), deep={"LB": (1.9, 6.0)}, stars=[("LB", 2, 2)], thin=(POSITIONS, 1, 2)),
    "corner":    dict(weight=3, pipes=("DB",), deep={"CB": (1.8, 6.0)}, stars=[("CB", 2, 3)], thin=(POSITIONS, 1, 2)),
    "safety":    dict(weight=2.5, pipes=("DB",), deep={"S": (2.0, 6.0)}, stars=[("S", 2, 2)], thin=(POSITIONS, 1, 2)),
    "secondary": dict(weight=3, pipes=("DB",), deep={"CB": (1.5, 5.0), "S": (1.5, 4.0)},
                      stars=[("CB", 2, 2), ("S", 0, 1)], thin=(POSITIONS, 1, 2)),
    # combinations
    "defense":   dict(weight=4, pipes=("DL", "LB"), deep={"EDGE": (1.6, 5.0), "DT": (1.4, 4.0), "LB": (1.6, 4.0)},
                      stars=[("EDGE", 2, 3), ("DT", 0, 1)], thin=(OFFENSE, 1, 2)),
    "passing":   dict(weight=4, pipes=("QB", "WR"), deep={"QB": (1.5, 7.0), "WR": (1.45, 5.0)},
                      stars=[("QB", 1, 2), ("WR", 2, 2)], thin=(["RB", "IOL", "OT", "LB", "S", "DT"], 1, 2)),
    "ground":    dict(weight=3, pipes=("RB", "OL"), deep={"RB": (1.6, 5.0), "OT": (1.4, 4.0), "IOL": (1.5, 4.0)},
                      stars=[("RB", 1, 2), ("OT", 1, 1)], thin=(["QB", "WR", "CB", "S", "EDGE"], 1, 2)),
    "lines":     dict(weight=3, pipes=("OL", "DL"),
                      deep={"OT": (1.4, 4.0), "IOL": (1.4, 3.5), "DT": (1.4, 4.0), "EDGE": (1.4, 4.0)},
                      stars=[("OT", 1, 1), ("DT", 1, 1), ("EDGE", 1, 1)], thin=(["QB", "WR", "CB", "S", "TE", "RB"], 1, 2)),
    "skill":     dict(weight=3, pipes=("RB", "WR", "TE"), deep={"RB": (1.4, 4.0), "WR": (1.35, 4.0), "TE": (1.5, 4.5)},
                      stars=[("RB", 1, 1), ("WR", 1, 2), ("TE", 0, 1)], thin=(["OT", "IOL", "DT", "LB", "S", "QB"], 1, 2)),
    "shutdown":  dict(weight=2.5, pipes=("DL", "DB"), deep={"EDGE": (1.5, 5.5), "CB": (1.45, 5.0)},
                      stars=[("EDGE", 1, 2), ("CB", 1, 2)], thin=(["WR", "OT", "TE", "RB", "IOL", "LB"], 1, 2)),
    "all_offense": dict(weight=2.5, pipes=("QB", "RB", "WR", "OL"), deep={p: (1.3, 4.0) for p in OFFENSE},
                        stars=[("QB", 1, 1), ("WR", 1, 1), ("RB", 0, 1), ("OT", 0, 1)], thin=(DEFENSE, 1, 2)),
    "all_defense": dict(weight=2.5, pipes=("DL", "LB", "DB"), deep={p: (1.3, 4.0) for p in DEFENSE},
                        stars=[("EDGE", 1, 2), ("CB", 1, 1), ("S", 0, 1), ("LB", 0, 1)], thin=(OFFENSE, 1, 2)),
    # shapes
    "one":       dict(weight=6, pipes=(), deep={}, stars=[(None, 1, 1)], star_lift=(82.0, 94.0), thin=(POSITIONS, 0, 2),
                      strength=1.0, elite=0.1, spread=0.85),
    "rivals":    dict(weight=4, pipes=(), deep={}, stars=[(None, 2, 2)], star_lift=(80.0, 90.0),
                      thin=(POSITIONS, 0, 2), strength=1.0, elite=0.1, spread=0.85),
    "weak":      dict(weight=5, pipes=(), deep={}, stars=[(None, 2, 3)], star_lift=(65.0, 82.0),
                      thin=(POSITIONS, 1, 2), strength=-9.0, elite=0.4),
    "deep":      dict(weight=4, pipes=(), deep={}, stars=[], thin=(POSITIONS, 0, 0), strength=8.5, elite=0.35),
    "top_heavy": dict(weight=4, pipes=(), deep={}, stars=[(None, 5, 7)], star_lift=(64.0, 80.0),
                      thin=(POSITIONS, 1, 2), strength=-3.0),
    "no_stars":  dict(weight=4, pipes=(), deep={}, stars=[], thin=(POSITIONS, 0, 1), strength=10.0, elite=0.0, spread=0.75),
    "hidden":    dict(weight=4, pipes=(), deep={}, stars=[], thin=(POSITIONS, 1, 2), strength=-4.0, elite=0.7, sleepers=1.9),
}
#   sleepers   how many of the usual overlooked prospects (draft.sleepers) it has
#   spread     how widely its ceilings are spread, against usual (few stars, few hopeless cases)

# What kind of players a class has, on top of its theme. profile: chances of Raw, Normal, Polished; archetypes:
# the styles that come up FLAVOR_PULL times as often; ages: chances of 21, 22, 23, 24.
FLAVOR_CHANCE = 0.38
FLAVOR_PULL = 3.0
FLAVORS = {
    "raw":   dict(weight=10, profile=(0.50, 0.30, 0.20), ages=(45, 40, 12, 3)),
    "ready": dict(weight=10, profile=(0.05, 0.20, 0.75), ages=(12, 40, 36, 12)),
    "speed": dict(weight=10, archetypes={"QB": ("Scrambler", "Dual Threat"), "RB": ("Speed Back", "Elusive Back"),
                                         "WR": ("Deep Threat",), "TE": ("Vertical Threat",), "IOL": ("Zone Mover",),
                                         "DT": ("Penetrator",), "EDGE": ("Speed Rusher",),
                                         "LB": ("Sideline to Sideline", "Coverage LB"), "CB": ("Man Corner",),
                                         "S": ("Free Safety",)}),
    "power": dict(weight=10, archetypes={"QB": ("Gunslinger",), "RB": ("Power Back", "Workhorse"),
                                         "WR": ("Contested Catch",), "TE": ("Blocking TE",), "OT": ("Road Grader",),
                                         "IOL": ("Mauler",), "DT": ("Nose Tackle",),
                                         "EDGE": ("Power Rusher", "Edge Setter"), "LB": ("Thumper",),
                                         "CB": ("Press Corner",), "S": ("Strong Safety",)}),
}
USUAL_PROFILE = (0.14, 0.35, 0.51)       # the usual mix in a board's top 100: finished players rank higher
# Where a franchise talent of a weak or top-heavy class plays (the positions that make a class famous)
STAR_POS = {"QB": 20, "EDGE": 16, "WR": 13, "OT": 9, "CB": 9, "DT": 7, "RB": 7, "LB": 4, "S": 3, "TE": 2}
TEXTURE = (0.15, 2.0)        # every class, every position: spread of depth (log share) and of ceilings (CA points)
RECENT = 4                   # a theme seen in the last few classes is less likely (REPEAT), so classes rarely repeat
PIPE_PULL = 5.0              # pipeline points that make an identity e times likelier (capped below)
PIPE_RANGE = (0.4, 3.0)
TRIM = -0.6                  # ceiling points off every class: identities lift top-end counts a little (convexity)
REPEAT = 0.3


def variety():
    return max(0.0, float(settings.get("draft_class_variety", 1.0)))


def _pipe(lg, groups):
    if not groups:
        return 0.0
    pipe = getattr(lg, "pipeline", {}) or {}
    return sum(pipe.get(g, 0.0) for g in groups) / len(groups)


def roll(lg, rng=random):
    """Pick this class's personality and work out what it does to each position."""
    v = variety()
    if v <= 0:
        return build("ordinary", 0.0, rng)
    era = era_effect(lg)
    recs = getattr(lg, "draft_classes", None) or {}
    recent = [recs[y].get("kind") for y in sorted(recs) if lg.year + 1 - RECENT <= y <= lg.year]
    kinds, w = list(IDENTITIES), []
    for k in kinds:
        d = IDENTITIES[k]
        x = d["weight"] * max(PIPE_RANGE[0], min(PIPE_RANGE[1], math.exp(_pipe(lg, d["pipes"]) / PIPE_PULL)))
        if k in recent and k != "ordinary":
            x *= REPEAT
        for move, heat in era:
            if k in move["themes"]:
                x *= 1.0 + ERA_THEMES * heat
        w.append(x)
    kind = rng.choices(kinds, weights=w, k=1)[0]
    return build(kind, v, rng, pick_flavor(v, rng, era), era)


def pick_flavor(v=1.0, rng=random, era=()):
    for move, heat in era:
        if move.get("flavor") and rng.random() < ERA_FLAVOR * heat:
            return move["flavor"]
    if rng.random() >= FLAVOR_CHANCE * min(1.5, v):
        return None
    names = list(FLAVORS)
    return rng.choices(names, weights=[FLAVORS[f]["weight"] for f in names], k=1)[0]


def build(kind, v=1.0, rng=random, flavor=None, era=()):
    d = IDENTITIES[kind]
    e = _expectations(round(v, 3))
    depth, lift = {}, {}
    for pos in POSITIONS:
        m, l = d["deep"].get(pos, (1.0, 0.0))
        depth[pos] = m ** v * math.exp(rng.gauss(0, TEXTURE[0] * v))
        lift[pos] = l * v + rng.gauss(0, TEXTURE[1] * v)
    cands, lo, hi = d["thin"]
    cands = [p for p in cands if p not in d["deep"]]
    thin = rng.sample(cands, min(len(cands), rng.randint(lo, hi))) if v > 0 else []
    for pos in thin:
        depth[pos] *= THIN[0] ** v
        lift[pos] += THIN[1] * v
    stars = []
    s_lo, s_hi = d.get("star_lift", STAR_LIFT)
    for pos, a, b in d["stars"]:
        n = rng.randint(a, b) * v
        n = int(n) + (rng.random() < n - int(n))
        for _ in range(n):
            p = pos or rng.choices(list(STAR_POS), weights=list(STAR_POS.values()), k=1)[0]
            stars.append((p, rng.uniform(s_lo, s_hi)))
    # Divide the averages back out: over many classes each position gets what it always did
    for pos in POSITIONS:
        depth[pos] /= e["depth"][pos]
        lift[pos] -= e["lift"][pos]
    strength = d.get("strength", 0.0) * v - e["strength"] + TRIM * min(1.0, v)
    for move, heat in era:                # an era's positions gain what the others give up
        up = move["up"]
        share = {p: _share(p) for p in POSITIONS}
        rest = sum(share[p] for p in POSITIONS if p not in up)
        for pos in POSITIONS:
            if pos in up:
                depth[pos] *= ERA_DEPTH ** (heat * v)
                lift[pos] += ERA_LIFT * heat * v
            elif up:
                lift[pos] -= ERA_LIFT * heat * v * sum(share[p] for p in up) / rest
        strength += move.get("strength", 0.0) * heat * v
    elite = {pos: max(0.25, 1.0 - STAR_EQUIV * e["stars"][pos] / _usual_elites(pos)) * (d.get("elite", 1.0) ** v)
             / e["elite"] for pos in POSITIONS}
    f = FLAVORS.get(flavor, {})
    return {"kind": kind, "flavor": flavor, "depth": depth, "lift": lift, "stars": stars, "thin": thin,
            "noise": 4.5 - 1.2 * min(1.0, v), "strength": strength, "elite": elite,
            "spread": d.get("spread", 1.0) ** v, "sleepers": d.get("sleepers", 1.0) ** v / e["sleepers"],
            "profile": f.get("profile"), "ages": f.get("ages"), "archetypes": f.get("archetypes")}


def profile(ident, rng=random):
    """How finished a prospect is: the usual mix, or the class's own."""
    from player import random_profile
    return rng.choices(("Raw", "Normal", "Polished"), weights=ident["profile"], k=1)[0] \
        if ident.get("profile") else random_profile(rng)


def archetype_weights(lg, ident):
    """How often each style of player comes up in this class: the league's fashions, pulled by its flavor."""
    from player import ARCHETYPES
    base = getattr(lg, "archetype_weights", {}) or {}
    pull = ident.get("archetypes")
    if not pull:
        return base
    out = dict(base)
    for pos, names in pull.items():
        out[pos] = {n: (base.get(pos) or {}).get(n, t[0]) * (FLAVOR_PULL if n in names else 1.0)
                    for n, t in ARCHETYPES[pos].items()}
    return out


def _share(pos):
    import draft
    return draft.DRAFT_POS_DIST[pos] / sum(draft.DRAFT_POS_DIST.values())


def _usual_elites(pos):
    """Scattered elite ceilings a class has at a position without identities (draft.generate_class)."""
    import draft
    return max(0.05, draft.ELITE_CHANCE * draft.DRAFTABLE * _share(pos))


@lru_cache(maxsize=8)
def _expectations(v):
    """Averages over all themes (at a neutral pipeline, outside eras): depth share, ceiling change and headline
    prospects per position; class strength, and the shares of scattered elites and sleepers."""
    tot = sum(d["weight"] for d in IDENTITIES.values())
    mult = {p: 0.0 for p in POSITIONS}
    lift = {p: 0.0 for p in POSITIONS}
    stars = {p: 0.0 for p in POSITIONS}
    strength = elite = hidden = 0.0
    tex = math.exp(0.5 * (TEXTURE[0] * v) ** 2)
    star_tot = sum(STAR_POS.values())
    for d in IDENTITIES.values():
        P = d["weight"] / tot
        cands, lo, hi = d["thin"]
        cands = [p for p in cands if p not in d["deep"]]
        p_thin = ((lo + hi) / 2.0) / len(cands) if cands else 0.0
        for pos in POSITIONS:
            m, l = d["deep"].get(pos, (1.0, 0.0))
            t = p_thin if pos in cands else 0.0
            mult[pos] += P * tex * m ** v * (1 - t + t * THIN[0] ** v)
            lift[pos] += P * (l * v + t * THIN[1] * v)
        for pos, a, b in d["stars"]:
            n = (a + b) / 2.0 * v
            for q, wq in ([(pos, star_tot)] if pos else STAR_POS.items()):
                stars[q] += P * n * wq / star_tot
        strength += P * d.get("strength", 0.0) * v
        elite += P * d.get("elite", 1.0) ** v
        hidden += P * d.get("sleepers", 1.0) ** v
    return {"depth": mult, "lift": lift, "stars": stars, "strength": strength, "elite": elite, "sleepers": hidden}


def star_archetypes(all_weights, pos, n, rng=random):
    """Different kinds of headline prospect at one position: a receiver class has its deep threat, its slot
    man and its contested-catch receiver, not three of one kind."""
    from player import ARCHETYPES
    table = ARCHETYPES.get(pos, {})
    if not table:
        return [None] * n
    weights = (all_weights or {}).get(pos) or {}
    names = list(table)
    out = []
    for _ in range(n):
        pool = [x for x in names if x not in out] or names
        out.append(rng.choices(pool, weights=[max(0.5, weights.get(x, table[x][0])) for x in pool], k=1)[0])
    return out


# ── Eras of the draft ────────────────────────────────────────────────────────

# A movement among young players that shapes the classes of several years.
#   up         positions that get deeper and better (everyone else gives a little)
#   themes     class themes that come up more often; flavor: the kind of player it brings
#   strength   every class better or worse (golden and lean years cancel out over time)
#   why        what in the league makes it likelier: position groups whose fame and money are up, and
#              league averages {key: (typical, spread)}, spread < 0 when a low value brings it
#   reason     what the news says when no star player explains it
ERA_START = (0.45, 0.12)                # chance a year that a movement starts: with none running, with one running
ERA_HEAT = 0.55                         # heat of a new movement (1 = full strength); below ERA_COLD it is over
ERA_COLD, ERA_MAX = 0.30, 1.25
ERA_PULL, ERA_LUCK = 0.22, 0.15         # heat a year from what the league calls for, and by chance
ERA_BUILD, ERA_TIRE = 0.18, 0.070       # it builds at first and tires a little more every year
ERA_THEMES, ERA_FLAVOR = 4.0, 0.60      # how much likelier its themes are, chance of its flavor at full strength
ERA_DEPTH, ERA_LIFT = 1.22, 2.5         # what its positions gain in every class at full strength
MOVEMENTS = {
    "passing":  dict(name="The Passing Boom", up=("QB", "WR"), themes=("qb", "receiver", "passing", "all_offense"),
                     why=dict(groups=("QB", "WR"), avgs={"pass_rate": (58.5, 3.0), "ypa": (7.1, 0.4)}),
                     reason="high schools everywhere throw the ball now"),
    "dual":     dict(name="The Dual-Threat Years", up=("QB",), themes=("qb", "passing"), flavor="speed",
                     why=dict(groups=("QB",), avgs={}, archetypes=("Scrambler", "Dual Threat")),
                     reason="colleges want a quarterback who can run"),
    "receiver": dict(name="The Receiver Wave", up=("WR", "TE"), themes=("receiver", "skill", "passing"),
                     why=dict(groups=("WR",), avgs={"pass_yds": (225.0, 18.0)}),
                     reason="the best athletes line up out wide"),
    "ground":   dict(name="The Ground-Game Revival", up=("RB", "IOL", "OT"), themes=("backfield", "ground", "trenches"),
                     flavor="power", why=dict(groups=("RB", "OL"), avgs={"pass_rate": (58.5, -3.0), "ypc": (4.35, 0.2)}),
                     reason="running the ball is back in fashion"),
    "tight":    dict(name="The Tight End Boom", up=("TE",), themes=("tight_end", "skill"),
                     why=dict(groups=("TE",), avgs={}), reason="basketball players keep turning to football"),
    "line":     dict(name="The Big Men Up Front", up=("OT", "IOL"), themes=("tackle", "interior", "trenches", "lines"),
                     why=dict(groups=("OL",), avgs={"sack_rate": (6.6, 0.6)}),
                     reason="clubs are desperate to protect their quarterbacks"),
    "rush":     dict(name="The Pass Rush Wave", up=("EDGE", "DT"), themes=("edge", "d_tackle", "defense", "shutdown"),
                     why=dict(groups=("DL",), avgs={"pass_rate": (58.5, 3.0)}),
                     reason="everyone wants the man who gets to the quarterback"),
    "cover":    dict(name="The Coverage Wave", up=("CB", "S"), themes=("corner", "safety", "secondary", "shutdown"),
                     why=dict(groups=("DB",), avgs={"ypa": (7.1, 0.4), "pass_rate": (58.5, 3.0)}),
                     reason="defenses need answers to the passing game"),
    "lb":       dict(name="The Linebacker Years", up=("LB",), themes=("linebacker", "defense", "all_defense"),
                     why=dict(groups=("LB",), avgs={"pass_rate": (58.5, -3.0)}),
                     reason="the middle of the field belongs to linebackers again"),
    "defense":  dict(name="The Iron Curtain Years", up=("DT", "EDGE", "LB", "CB", "S"),
                     themes=("all_defense", "defense", "secondary", "edge"),
                     why=dict(groups=("DL", "LB", "DB"), avgs={"ppg": (22.5, -1.6)}),
                     reason="defense is where the headlines are"),
    "speed":    dict(name="The Speed Years", up=(), themes=("receiver", "corner", "skill"), flavor="speed",
                     why=dict(groups=(), avgs={"ypa": (7.1, 0.4)}), reason="colleges recruit speed first at every position"),
    "power":    dict(name="The Power Years", up=(), themes=("lines", "ground", "d_tackle", "interior"), flavor="power",
                     why=dict(groups=(), avgs={"ypc": (4.35, 0.2)}), reason="size and strength are in fashion"),
    "raw":      dict(name="The Untamed Years", up=(), themes=("one", "top_heavy", "hidden"), flavor="raw",
                     why=dict(groups=(), avgs={}), reason="more and more players leave college early"),
    "ready":    dict(name="The Finished Article Years", up=(), themes=("deep", "no_stars"), flavor="ready",
                     why=dict(groups=(), avgs={}), reason="players stay in college longer and arrive ready to play"),
    "golden":   dict(name="The Golden Years", up=(), themes=("deep", "top_heavy", "rivals"), strength=3.0,
                     why=dict(groups=(), avgs={}), reason="a special generation is coming through the colleges"),
    "lean":     dict(name="The Lean Years", up=(), themes=("weak", "hidden", "one"), strength=-3.0,
                     why=dict(groups=(), avgs={}), reason="the talent coming out of the colleges has dried up"),
}
CLASH = [{"speed", "power"}, {"raw", "ready"}, {"golden", "lean"}, {"passing", "ground"}, {"dual", "ground"}]
STAR_FAME = 80                          # a player this famous can inspire a generation at his position


def era_effect(lg):
    """[(movement, how strong it is in this class)] for every movement running."""
    return [(MOVEMENTS[e["key"]], min(1.0, e["heat"])) for e in getattr(lg, "draft_eras", None) or []
            if e["end"] is None]


def _era_star(lg, key):
    """The famous player who explains a movement: the biggest name at its positions (of its style)."""
    from eras import POS_GROUP
    why = MOVEMENTS[key]["why"]
    if not why["groups"]:
        return None
    best = None
    for t in lg.teams.values():
        for p in t.roster:
            if POS_GROUP.get(p.position) in why["groups"] and p.reputation >= STAR_FAME \
                    and ("archetypes" not in why or p.archetype in why["archetypes"]) \
                    and (best is None or p.reputation > best.reputation):
                best = p
    return best


def _era_pull(lg, key, prestige):
    """How strongly the league as it is now calls for a movement (1 = neither for nor against)."""
    why = MOVEMENTS[key]["why"]
    x = 0.0
    base = getattr(lg, "prestige_baseline", None)
    if why["groups"]:
        if base and prestige:
            x += 1.5 * sum(prestige[g] / max(0.005, base[g]) - 1.0 for g in why["groups"]) / len(why["groups"])
        x += _pipe(lg, why["groups"]) / 8.0
        x += 0.5 if _era_star(lg, key) is not None else -0.3
    avgs = (lg.history[-1].get("averages") if getattr(lg, "history", None) else None) or {}
    zs = [max(-2.0, min(2.0, (avgs[k] - m) / sd)) for k, (m, sd) in why["avgs"].items() if k in avgs]
    if zs:
        x += 0.5 * sum(zs) / len(zs)
    return math.exp(max(-1.5, min(1.5, x)))


def step_era(lg, rng=random):
    """Before each class: movements gather heat or fade with what the league rewards, and new ones start."""
    if getattr(lg, "draft_eras", None) is None:
        lg.draft_eras = []
    year = lg.year + 1
    if variety() <= 0 or any(e["seen"] == year for e in lg.draft_eras):
        return
    prestige = lg.prestige_history[-1] if getattr(lg, "prestige_history", None) else None
    running = [e for e in lg.draft_eras if e["end"] is None]
    for e in running:
        age = year - e["start"]
        e["heat"] = min(ERA_MAX, e["heat"] + ERA_BUILD - ERA_TIRE * age + rng.gauss(0, ERA_LUCK)
                        + ERA_PULL * math.log(_era_pull(lg, e["key"], prestige)))
        e["seen"] = year
        if e["heat"] < ERA_COLD:
            e["end"] = year - 1
            if e["known"]:
                name = MOVEMENTS[e["key"]]["name"]
                over = "are over" if name.endswith("Years") else "has run its course"
                span = f"{e['start']} to {e['end']}"
                lg.add_news("Draft", f"{name} {over}, scouts say: {span}.", None)
    running = [e for e in running if e["end"] is None]
    if len(running) >= 2 or rng.random() >= ERA_START[len(running)]:
        return
    recent = [e["key"] for e in lg.draft_eras[-3:]] + [e["key"] for e in running]
    keys = [k for k in MOVEMENTS if k not in recent and not any(set((k, e["key"])) in CLASH for e in running)]
    key = rng.choices(keys, weights=[_era_pull(lg, k, prestige) for k in keys], k=1)[0]
    star = _era_star(lg, key)
    lg.draft_eras.append({"key": key, "start": year, "heat": ERA_HEAT, "seen": year, "known": False, "end": None,
                          "star": (star.id, star.name, star.position) if star is not None else None})


def notice_eras(lg, rng=random):
    """The media see an era only once it has shown itself: in its second class, or its third."""
    for era in getattr(lg, "draft_eras", None) or []:
        n = lg.year + 1 - era["start"]
        if era["end"] is None and not era["known"] and (n >= 2 or (n == 1 and rng.random() < 0.5)):
            era["known"] = True
            m = MOVEMENTS[era["key"]]
            why = f"a generation grew up watching {era['star'][2]} {era['star'][1]}" if era["star"] else m["reason"]
            lg.add_news("Draft", f"Scouts see a pattern in the draft since {era['start']} and call it "
                                 f"{_mid(m['name'])}: {why}.", None)


def era_names(lg, year):
    """The eras a draft belonged to, once the media have noticed them."""
    return [MOVEMENTS[e["key"]]["name"] for e in getattr(lg, "draft_eras", None) or []
            if e["known"] and e["start"] <= year <= (e["end"] or year)]


# ── What the media call a class ──────────────────────────────────────────────

# A typical class on the consensus board, by position: prospects in the top 32, in the top 100 and
# with a Pro Bowl ceiling (mean, spread).
# Refit with: python tools/class_probe.py 100 1 --baseline
BOARD_NORM = {
    "QB": ((3.4, 1.4), (6.9, 1.5), (1.1, 1.4)), "RB": ((2.6, 1.5), (8.2, 3.3), (4.2, 3.1)),
    "WR": ((4.7, 2.0), (13.9, 4.7), (4.7, 3.4)), "TE": ((1.4, 1.1), (5.4, 2.2), (2.1, 1.9)),
    "OT": ((2.7, 1.7), (9.1, 3.0), (1.8, 1.9)), "IOL": ((1.8, 1.3), (7.0, 2.6), (2.6, 2.1)),
    "DT": ((2.8, 1.5), (8.8, 3.0), (3.0, 2.5)), "EDGE": ((4.1, 2.0), (11.8, 3.9), (2.6, 2.5)),
    "LB": ((2.6, 1.5), (8.5, 3.3), (3.9, 2.9)), "CB": ((4.0, 1.8), (11.9, 4.1), (4.9, 3.4)),
    "S": ((1.9, 1.3), (6.8, 2.6), (3.1, 2.4)),
}
STRENGTH_NORM = (133.6, 5.5)       # average consensus ceiling of prospects 11-100 (CA points): mean, spread
PRO_VIEW, ELITE_VIEW = 84, 97      # consensus ceilings (overall) the media call a Pro Bowl talent, a franchise talent
ELITE_NORM = (2.9, 2.0)           # such prospects in the top 64: mean, spread

# Position groups a class can be named after: (positions, name, plural used in the text)
LABEL_GROUPS = [
    (("QB",), "The Quarterback Class", "quarterbacks"),
    (("WR",), "The Receiver Class", "receivers"),
    (("RB",), "The Running Back Class", "running backs"),
    (("TE",), "The Tight End Class", "tight ends"),
    (("OT",), "The Offensive Tackle Class", "offensive tackles"),
    (("IOL",), "The Guard and Center Class", "interior linemen"),
    (("EDGE",), "The Pass Rush Class", "edge rushers"),
    (("DT",), "The Defensive Tackle Class", "defensive tackles"),
    (("LB",), "The Linebacker Class", "linebackers"),
    (("CB",), "The Cornerback Class", "cornerbacks"),
    (("S",), "The Safety Class", "safeties"),
    (("OT", "IOL"), "The Offensive Line Class", "offensive linemen"),
    (("CB", "S"), "The Secondary Class", "defensive backs"),
    (("EDGE", "DT", "LB"), "The Defensive Generation", "front-seven defenders"),
    (("QB", "WR"), "The Passing Class", "quarterbacks and receivers"),
    (("RB", "OT", "IOL"), "The Ground Game Class", "backs and blockers"),
    (("OT", "IOL", "DT", "EDGE"), "The Trenches Class", "linemen"),
    (("RB", "WR", "TE"), "The Skill Player Class", "backs and pass catchers"),
    (("EDGE", "CB"), "The Shutdown Class", "edge rushers and cornerbacks"),
    (tuple(OFFENSE), "The Offensive Class", "offensive players"),
    (tuple(DEFENSE), "The Defensive Class", "defenders"),
]
POS_WORDS = {"QB": ("quarterback", "quarterbacks"), "RB": ("running back", "running backs"),
             "WR": ("receiver", "receivers"), "TE": ("tight end", "tight ends"),
             "OT": ("offensive tackle", "offensive tackles"), "IOL": ("interior lineman", "interior linemen"),
             "DT": ("defensive tackle", "defensive tackles"), "EDGE": ("edge rusher", "edge rushers"),
             "LB": ("linebacker", "linebackers"), "CB": ("cornerback", "cornerbacks"), "S": ("safety", "safeties")}
AREA = {"IOL": "interior line", "EDGE": "edge rusher"}
NUMBER = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
WEAK_AT, STRONG_AT, STARS_AT = -1.25, 0.95, 1.1   # the whole class, or its franchise talents, far from typical
FLAVOR_AT = 2.4                    # how clear a kind of player must be on the board (spreads) to make the name
FLAVOR_WORDS = {"raw": "Raw", "ready": "Pro-Ready", "speed": "Fast", "power": "Power"}
FLAVOR_CLASS = {"raw": ("The Boom-or-Bust Class", "Raw talents with high ceilings and low floors"),
                "ready": ("The Pro-Ready Class", "Finished players who can help at once"),
                "speed": ("The Speed Class", "Fast men at almost every position"),
                "power": ("The Power Class", "Big, strong men at almost every position")}
# A flavor at one position often has a name of its own
FLAVOR_NAMES = {("speed", "QB"): "The Dual-Threat Class", ("power", "QB"): "The Big Arm Class",
                ("speed", "WR"): "The Deep-Threat Class", ("power", "WR"): "The Big Receiver Class",
                ("speed", "RB"): "The Home-Run Back Class", ("power", "RB"): "The Power Back Class",
                ("speed", "TE"): "The Vertical Tight End Class", ("power", "TE"): "The Blocking Tight End Class",
                ("power", "OT"): "The Road Grader Class", ("power", "IOL"): "The Mauler Class",
                ("speed", "EDGE"): "The Speed Rusher Class", ("power", "EDGE"): "The Power Rusher Class",
                ("power", "DT"): "The Nose Tackle Class", ("speed", "LB"): "The Sideline-to-Sideline Class",
                ("power", "LB"): "The Thumper Class", ("power", "CB"): "The Press Corner Class",
                ("power", "S"): "The Hard-Hitting Safety Class"}
LONE_AT, DUO_AT = (195, 15.0), (190, 11.0)   # a prospect (or two) with this ceiling, this far above the next man (CA)
NAMED_AT = 1.45                    # how far above a typical class (spreads) a group must stand to name the class
DEEP_AT, THIN_AT = 1.0, -1.0       # a position's outlook on the board: deep or thin (spreads from typical)


def _num(n):
    return NUMBER[n] if 0 <= n < len(NUMBER) else str(n)


def _expected_share(names, pos, styles):
    from player import ARCHETYPES
    t = {n: (styles.get(pos) or {}).get(n, v[0]) for n, v in ARCHETYPES[pos].items()}
    return sum(w for n, w in t.items() if n in names) / sum(t.values())


def flavor_seen(prospects, styles=None):
    """The kind of player the media see in these prospects, or None: far more raw, finished, fast or powerful
    men than the league's usual mix."""
    best = None
    for name, f in FLAVORS.items():
        got = exp = var = 0.0
        for p in prospects:
            if "profile" in f:
                share = USUAL_PROFILE[0 if name == "raw" else 2]
                hit = p.dev_profile() == ("Raw" if name == "raw" else "Polished")
            elif p.position in f["archetypes"]:
                share = _expected_share(f["archetypes"][p.position], p.position, styles or {})
                hit = p.archetype in f["archetypes"][p.position]
            else:
                continue
            got, exp, var = got + hit, exp + share, var + share * (1 - share)
        z = (got - exp) / math.sqrt(var) if var > 0.5 else 0.0
        if z >= FLAVOR_AT and (best is None or z > best[0]):
            best = (z, name)
    return best[1] if best else None


def board_stats(ranked):
    """What the consensus board shows: prospects by position in the top 32, in the top 100 and with a ceiling
    the media put at Pro Bowl level; how deep the class runs, and its franchise talents."""
    import staff
    from ratings import ovr_from_ca
    r1 = {p: 0 for p in POSITIONS}
    t100 = {p: 0 for p in POSITIONS}
    pro = {p: 0 for p in POSITIONS}
    views = []
    elite = []
    for p in ranked:
        rank = p.proj_rank or 999
        if p.position in r1:
            if rank <= 32:
                r1[p.position] += 1
            if rank <= 100:
                t100[p.position] += 1
        _, pa = staff.draft_view(p)
        if 11 <= rank <= 100:         # the headliners say little about how deep a class runs
            views.append(pa)
        ceiling = ovr_from_ca(pa, p.position)
        if p.position in pro and ceiling >= PRO_VIEW and rank <= 150:
            pro[p.position] += 1
        if ceiling >= ELITE_VIEW and rank <= 64 and p.position in pro:
            elite.append(p)
    strength = sum(views) / len(views) if views else STRENGTH_NORM[0]
    return {"r1": r1, "t100": t100, "pro": pro, "strength": strength, "elite": elite}


def _mid(label):
    """A class's name in the middle of a sentence: 'a balanced class', but 'the Quarterback Class'."""
    return label.lower() if label.startswith("A ") else label[0].lower() + label[1:]


def _z(x, norm):
    return (x - norm[0]) / max(0.5, norm[1])


def describe(ranked, year, styles=None):
    """The media's name and outlook for a class, from their consensus board."""
    s = board_stats(ranked)
    pos_z = {}
    for pos in POSITIONS:
        n1, n100, npro = BOARD_NORM[pos]
        pos_z[pos] = 0.3 * _z(s["r1"][pos], n1) + 0.3 * _z(s["t100"][pos], n100) + 0.4 * _z(s["pro"][pos], npro)
    outlook = {pos: ("Deep" if z >= DEEP_AT else "Thin" if z <= THIN_AT else "Normal") for pos, z in pos_z.items()}
    groups = []
    for ps, name, plural in LABEL_GROUPS:
        z = sum(pos_z[p] for p in ps) / math.sqrt(len(ps))
        if len(ps) > 1 and min(pos_z[p] for p in ps) < (0.35 if len(ps) < 5 else -0.4):
            continue                          # a combination needs every part
        groups.append((z, ps, name, plural))
    groups.sort(key=lambda g: -g[0])
    str_z = _z(s["strength"], STRENGTH_NORM)
    elite_z = _z(len(s["elite"]), ELITE_NORM)
    top = [p for p in ranked if p.proj_rank and p.proj_rank <= 3]
    lead = groups[0]
    import staff
    views = sorted(((staff.draft_view(p)[1], p) for p in ranked[:48]), key=lambda x: (-x[0], x[1].proj_rank))
    faces = []                                # one or two prospects in a world of their own
    if views[0][0] >= LONE_AT[0] and views[0][0] - views[1][0] >= LONE_AT[1]:
        faces = [views[0][1]]
    elif views[1][0] >= DUO_AT[0] and views[1][0] - views[2][0] >= DUO_AT[1]:
        faces = [views[0][1], views[1][1]]
    board = [p for p in ranked if p.position in POS_WORDS and p.proj_rank <= 100]
    seen = flavor_seen(board, styles)
    # In a rich class every position looks good, so one must stand out further to give the class its name
    if lead[0] - 0.5 * max(0.0, str_z) >= NAMED_AT:
        label, kind = lead[2], "group"
        seen = flavor_seen([p for p in board if p.position in lead[1]], styles)
        if seen:
            label = FLAVOR_NAMES.get((seen, lead[1][0])) if len(lead[1]) == 1 else None
            label = label or f"The {FLAVOR_WORDS[seen]} {lead[2][4:]}"
    elif faces:
        label, kind = "The " + " and ".join(p.name.split()[-1] if len(faces) > 1 else p.name
                                            for p in faces) + " Class", "faces"
    elif elite_z >= STARS_AT:
        label, kind = "The Star Class", "stars"
    elif str_z <= WEAK_AT:
        label, kind = "The Weak Class", "weak"
    elif str_z >= STRONG_AT:
        label, kind = "The Deep Class", "deep"
    elif len(s["elite"]) <= 1 and str_z >= 0.2:
        label, kind = "The Blue-Collar Class", "plain"
    elif seen:
        label, kind = FLAVOR_CLASS[seen][0], "flavor"
    else:
        label, kind = "A Balanced Class", "balanced"
    bits = []
    if kind == "group":
        ps = lead[1]
        n1 = sum(s["r1"][p] for p in ps)
        n100 = sum(s["t100"][p] for p in ps)
        bits.append(f"{_num(n1).capitalize()} {lead[3]} with first-round grades "
                    f"and {_num(n100)} in the top 100" if n1 != 1 else
                    f"{_num(n100).capitalize()} {lead[3]} in the top 100")
        top = [p for p in ranked if p.position in ps][:2]
    elif kind == "weak":
        stars = [p for p in s["elite"] if p.proj_rank <= 15]
        if stars:
            bits.append("A thin crop of talent, carried by " + _num(len(stars))
                        + (" franchise talent" if len(stars) == 1 else " franchise talents") + ": "
                        + ", ".join(f"{p.position} {p.name}" for p in stars[:3]))
        else:
            bits.append("A thin crop of talent with no clear franchise player")
    elif kind == "stars":
        bits.append(f"{_num(len(s['elite'])).capitalize()} prospects with franchise-talent grades at the top")
    elif kind == "faces":
        bits.append(f"{faces[0].position} {faces[0].name} ({faces[0].college}) stands alone at the top" if len(faces) == 1
                    else f"{faces[0].position} {faces[0].name} and {faces[1].position} {faces[1].name} stand far above "
                         f"everyone else")
    elif kind == "plain":
        bits.append("No stars, but plenty of solid players")
    elif kind == "flavor":
        bits.append(FLAVOR_CLASS[seen][1])
    elif kind == "deep":
        bits.append("Starters to be found well into the third round")
    else:
        bits.append("No single identity")
    named = lead[1] if kind == "group" else ()
    rich = [p for p in sorted(POSITIONS, key=lambda q: -pos_z[q]) if outlook[p] == "Deep" and p not in named][:2]
    if rich:
        bits.append("deep at " + " and ".join(AREA.get(p, POS_WORDS[p][0]) for p in rich))
    thin = [p for p in sorted(POSITIONS, key=lambda q: pos_z[q]) if outlook[p] == "Thin"][:2]
    if thin:
        bits.append("thin at " + " and ".join(AREA.get(p, POS_WORDS[p][0]) for p in thin))
    if seen and kind not in ("flavor", "group"):
        bits.append({"raw": "many of them raw", "ready": "many of them ready to play", "speed": "speed everywhere",
                     "power": "size and power everywhere"}[seen])
    if top and kind not in ("weak", "faces"):
        lead_men = top[:2] if kind in ("group", "stars") else top[:1]
        bits.append("headlined by " + " and ".join(f"{h.position} {h.name} ({h.college})" for h in lead_men))
    blurb = "; ".join(bits) + "."
    return {"year": year, "label": label, "group": lead[2] if kind == "group" else None,
            "rated": str_z >= 0.5 or kind in ("stars", "deep"), "blurb": blurb, "outlook": outlook,
            "r1": dict(s["r1"]), "t100": dict(s["t100"]), "strength_z": round(str_z, 2),
            "franchise": [p.id for p in s["elite"]], "headliners": [p.id for p in top]}


def strength_z(lg, year):
    """How strong the media think a coming class is (spreads from typical), or 0 if it isn't known yet."""
    rec = (getattr(lg, "draft_classes", None) or {}).get(year)
    return rec.get("strength_z", 0.0) if rec and rec.get("verdict") is None else 0.0


def record(lg, ranked, ident):
    """Name the coming class and keep it in the league's history."""
    year = lg.year + 1
    rec = describe(ranked, year, getattr(lg, "archetype_weights", None))
    rec["flavor"] = ident["flavor"] if ident else None
    rec["kind"] = ident["kind"] if ident else None        # what it really is (the probes read it, not the game)
    rec["verdict"] = None
    rec["verdict_text"] = ""
    rec["best"], rec["first"] = [], None
    if not hasattr(lg, "draft_classes") or lg.draft_classes is None:
        lg.draft_classes = {}
    lg.draft_classes[year] = rec
    lg.add_news("Draft", f"Scouts' first look at the {year} draft: {_mid(rec['label'])}. {rec['blurb']}", None)
    return rec


def note_pick(lg, player, pick):
    """The first pick of a draft goes into its class's history."""
    rec = (getattr(lg, "draft_classes", None) or {}).get(lg.year + 1)
    if rec is not None and pick == 1:
        rec["first"] = (player.id, player.name, player.position)


def ensure(lg):
    """Older saves: name the class already on the board."""
    if getattr(lg, "draft_classes", None) is None:
        lg.draft_classes = {}
    if lg.draft_class and (lg.year + 1) not in lg.draft_classes:
        rec = describe(lg.draft_class, lg.year + 1)
        rec.update(kind=None, verdict=None, verdict_text="", best=[], first=None)
        lg.draft_classes[lg.year + 1] = rec


def current(lg):
    ensure(lg)
    return lg.draft_classes.get(lg.year + 1)


# ── Remembering a class ──────────────────────────────────────────────────────

JUDGE_AFTER = 4          # seasons a class has played before it is judged (and again every season to 12)
JUDGE_UNTIL = 12
HIT, STAR = 84, 90       # peak overall: Pro Bowl level, elite
STRONG_GROUP_AT, LEGEND_AT, LEGEND_MIN = 2.4, 3.0, 3   # a group this far above a typical class (spreads), and at least this many of them
GEMS_AT, FOOLS_AT = 0.32, 0.8      # share of its best players drafted from round 5 on; a hyped class this far short
GOLDEN_AT, BUST_AT = 1.35, 0.65  # the whole class against a typical one
# A typical class at JUDGE_AFTER seasons and later: (players who reached Pro Bowl level, elite), all positions.
TYPICAL = {4: (20.4, 7.3), 5: (24.0, 8.7), 6: (27.0, 10.0), 8: (33.0, 12.5), 12: (35.0, 14.0)}
GROUP_SHARE = {"QB": 0.03, "RB": 0.115, "WR": 0.135, "TE": 0.04, "OT": 0.06, "IOL": 0.10,
               "DT": 0.105, "EDGE": 0.07, "LB": 0.10, "CB": 0.155, "S": 0.09}


def _typical(age):
    keys = sorted(TYPICAL)
    for a, b in zip(keys, keys[1:]):
        if a <= age <= b:
            t = (age - a) / (b - a)
            return tuple(TYPICAL[a][i] * (1 - t) + TYPICAL[b][i] * t for i in range(2))
    return TYPICAL[keys[0]] if age < keys[0] else TYPICAL[keys[-1]]


def class_players(lg, year):
    """Everyone drafted in that year's draft, active, unsigned or retired."""
    seen = {}
    pool = [p for t in lg.teams.values() for p in t.roster] + list(lg.free_agents) + list(lg.retired)
    for p in pool:
        if p.draft and p.draft.get("year") == year and p.id not in seen:
            seen[p.id] = p
    return list(seen.values())


def peak_ovr(p):
    from ratings import ovr_from_ca
    best = max([p.ca] + list((getattr(p, "ca_history", None) or {}).values()))
    return ovr_from_ca(best, p.position)


def judge(lg):
    """Each season: how the classes of the last years are turning out. A class gets its verdict after
    JUDGE_AFTER seasons, with news then and whenever its reputation changes."""
    ensure(lg)
    recs = {y: r for y, r in lg.draft_classes.items() if 1 <= lg.year - y + 1 <= JUDGE_UNTIL}
    for year, rec in sorted(recs.items()):
        age = lg.year - year + 1               # seasons the class has played
        v, text = verdict(lg, year, rec, age)
        old = rec.get("verdict")
        if age < JUDGE_AFTER:
            continue
        rec["verdict"], rec["verdict_text"] = v, text
        if old is None:
            lg.add_news("Draft", f"{_num(age).capitalize()} seasons on, the {year} draft, billed as "
                                 f"{_mid(rec['label'])}, looks like {_mid(v)}. {text}", None)
        elif v != old:
            lg.add_news("Draft", f"The {year} draft is now remembered as {_mid(v)}. {text}", None)


def standing(hits, stars, age):
    """(the whole class against a typical one of its age, the position group it is remembered for or None),
    from its players at Pro Bowl level and its elite ones by position."""
    n_hit, n_star = _typical(age)
    total, best = sum(hits.values()), None
    score = 0.6 * total / n_hit + 0.4 * sum(stars.values()) / n_star
    for ps, name, plural in LABEL_GROUPS:
        # In a rich class every group has its share; one must stand out from its classmates too
        exp = sum(GROUP_SHARE[p] for p in ps) * max(n_hit, total)
        mine, elite = sum(hits[p] for p in ps), sum(stars[p] for p in ps)
        margin = (mine - exp) / math.sqrt(max(0.8, exp)) + 0.25 * min(4, elite)
        if margin >= STRONG_GROUP_AT and mine >= LEGEND_MIN and elite >= 1 and (best is None or margin > best[0]):
            best = (margin, ps, name, plural)
    return score, best


def verdict(lg, year, rec, age):
    """(name, one sentence) for how a class has turned out against a typical class of its age; its best
    players and its Pro Bowl level and elite counts are kept in the record."""
    peaks = {p: peak_ovr(p) for p in class_players(lg, year) if p.position in GROUP_SHARE}
    ranked = sorted(peaks, key=lambda p: (-peaks[p], p.id))
    hits = [p for p in ranked if peaks[p] >= HIT]
    stars = [p for p in ranked if peaks[p] >= STAR]
    rec["hits"], rec["stars"] = len(hits), len(stars)
    rec["best"] = [(p.id, p.name, p.position, peaks[p]) for p in ranked[:4]]
    score, best = standing(collections.Counter(p.position for p in hits),
                           collections.Counter(p.position for p in stars), age)

    def names(ps, n=3):
        ps = [p.name for p in ps[:n]]
        return ps[0] if len(ps) == 1 else ", ".join(ps[:-1]) + " and " + ps[-1]
    if best is not None and (best[0] >= LEGEND_AT or score < GOLDEN_AT):
        margin, ps, name, plural = best
        mine = [p for p in hits if p.position in ps]
        lived = "It lived up to its name: " if name == rec.get("group", rec.get("label")) else ""
        count = _num(len(mine))
        return (("The Legendary " if margin >= LEGEND_AT else "A Strong ") + name[4:],
                f"{lived}{count if lived else count.capitalize()} {plural} reached Pro Bowl level, "
                f"led by {names(mine)}.")
    top = [peaks[p] for p in ranked[:2]] + [0, 0]
    if top[0] >= 98 and top[0] - top[1] >= 4:
        return (f"The {ranked[0].name} Class", f"{ranked[0].position} {ranked[0].name} peaked at {top[0]} overall, "
                                               f"far above everyone else in it.")
    late = [p for p in hits if (p.draft or {}).get("round", 1) >= 5]
    if len(late) >= max(5, GEMS_AT * len(hits)):
        return ("The Hidden Gem Class", f"{_num(len(late)).capitalize()} players drafted in round 5 or later reached "
                                        f"Pro Bowl level, led by {names(late)}.")
    if score <= FOOLS_AT and rec.get("rated"):
        return ("The Fool's Gold Class", f"Rated highly before the draft, but only {_num(len(hits))} "
                                         f"{'player' if len(hits) == 1 else 'players'} reached Pro Bowl level.")
    if not hits:
        return "A Bust Class", "Nobody from it has reached Pro Bowl level."
    v = "A Golden Class" if score >= GOLDEN_AT else "A Bust Class" if score <= BUST_AT else "A Solid Class"
    only = "Only " if v == "A Bust Class" else ""
    count = _num(len(hits))
    return v, (f"{only}{count if only else count.capitalize()} {'player' if len(hits) == 1 else 'players'} "
               f"reached Pro Bowl level, led by {names(hits)}.")


def named_after(lg, year):
    """What a player's draft class is known as, or "" for one nobody talks about."""
    rec = (getattr(lg, "draft_classes", None) or {}).get(year)
    if not rec:
        return ""
    name = rec["verdict"] or rec["label"]
    return "" if name in ("A Balanced Class", "A Solid Class") else name


def pick_value_factor(lg, year, rnd):
    """A strong coming class makes its early picks worth a little more in trades, a weak one a little less."""
    if rnd > 3:
        return 1.0
    z = strength_z(lg, year)
    return 1.0 + max(-0.12, min(0.12, 0.06 * z))


# ── Draft day: a position running dry ────────────────────────────────────────

RUN_WINDOW = 40          # prospects at a position projected within this many picks count as alternatives
RUN_VALUE = 3.0          # board points for a needed position with no alternative left (minus, with plenty)
CLUB_CROWD = 2.0         # how much harder clubs take a crowded position than the media do (draft.CROWD)
_ALT = {}                # the count for the pick being made (not saved)


def alternatives(lg, pos):
    """How many prospects at a position the board still projects to go soon (by consensus rank)."""
    key = (id(lg), id(lg.draft_class), lg.draft_index, len(lg.draft_class))
    if _ALT.get("key") != key:
        cut = lg.draft_index + RUN_WINDOW
        counts = {}
        for p in lg.draft_class:
            if (p.proj_rank or 999) <= cut:
                counts[p.position] = counts.get(p.position, 0) + 1
        _ALT["key"], _ALT["counts"] = key, counts
    return _ALT["counts"].get(pos, 0)


def run_value(lg, p, need):
    """Board points for how the position is going on draft day. A club that needs it takes its man before the
    position runs dry and waits while there are plenty. In the first round, once more of them have gone than
    usually do, the clubs that wanted one have theirs, and the rest slide."""
    if getattr(lg, "phase", "") != "draft":
        return 0.0
    import draft
    v = 0.0
    if need > 0.3:
        alt = max(0, alternatives(lg, p.position) - 1)
        v = RUN_VALUE * min(1.0, need) * max(-1.0, min(1.0, (2.0 - alt) / 2.0))
    if lg.draft_index < 32 and p.position in draft.FIRST_ROUND_JOBS:
        gone = sum(x[5] == p.position for x in lg.draft_log)
        each, most = draft.CROWD.get(p.position, draft.CROWD_ANY)
        v -= CLUB_CROWD * min(most, each * max(0, gone - draft.FIRST_ROUND_JOBS[p.position]))
    return v
