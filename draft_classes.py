"""
draft_classes.py — every draft class is its own generation.

A class is rolled with a personality before its prospects are made: the quarterback class, the defensive
generation, the receiver class, a weak class carried by two or three franchise talents, and so on, or (most
often) no strong identity at all. The personality makes some positions deeper and better than usual, gives the
class its headline prospects, and leaves a position or two thin. Every class also gets a little random texture
at every position, so no two balanced classes look alike either. The league's talent pipelines (eras.py) make
an identity likelier: a position group whose pipeline is running hot produces its generational classes more often.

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
    "ordinary":  dict(weight=34, pipes=(), deep={}, stars=[], thin=(POSITIONS, 0, 1)),
    "qb":        dict(weight=8, pipes=("QB",), deep={"QB": (1.7, 9.0)}, stars=[("QB", 2, 3)],
                      thin=(["OT", "CB", "IOL", "S", "LB", "TE"], 1, 2)),
    "defense":   dict(weight=8, pipes=("DL", "LB"),
                      deep={"EDGE": (1.6, 5.0), "DT": (1.4, 4.0), "LB": (1.6, 4.0)},
                      stars=[("EDGE", 2, 3), ("DT", 0, 1)], thin=(["OT", "WR", "TE", "IOL", "RB"], 1, 2)),
    "receiver":  dict(weight=8, pipes=("WR",), deep={"WR": (1.7, 5.0)}, stars=[("WR", 3, 4)],
                      thin=(["CB", "OT", "S", "LB", "IOL", "DT"], 1, 2)),
    "weak":      dict(weight=7, pipes=(), deep={}, stars=[(None, 2, 3)], star_lift=(65.0, 82.0),
                      thin=(POSITIONS, 1, 2), strength=-9.0, elite=0.4),
    "trenches":  dict(weight=6, pipes=("OL",), deep={"OT": (1.7, 5.0), "IOL": (1.5, 4.0)},
                      stars=[("OT", 2, 2), ("IOL", 0, 1)], thin=(["WR", "CB", "S", "RB", "TE"], 1, 2)),
    "secondary": dict(weight=6, pipes=("DB",), deep={"CB": (1.5, 5.0), "S": (1.5, 4.0)},
                      stars=[("CB", 2, 2), ("S", 0, 1)], thin=(["EDGE", "DT", "WR", "OT", "TE"], 1, 2)),
    "backfield": dict(weight=5, pipes=("RB",), deep={"RB": (1.8, 6.0)}, stars=[("RB", 2, 2)],
                      thin=(["QB", "WR", "OT", "CB", "LB"], 1, 2)),
    "tight_end": dict(weight=3, pipes=("TE",), deep={"TE": (2.0, 6.0)}, stars=[("TE", 1, 2)],
                      thin=(["WR", "RB", "S", "IOL"], 1, 1)),
    "deep":      dict(weight=5, pipes=(), deep={}, stars=[], thin=(POSITIONS, 0, 0), strength=8.5, elite=0.35),
    "top_heavy": dict(weight=5, pipes=(), deep={}, stars=[(None, 5, 7)], star_lift=(64.0, 80.0),
                      thin=(POSITIONS, 1, 2), strength=-3.0),
}
# Where a franchise talent of a weak or top-heavy class plays (the positions that make a class famous)
STAR_POS = {"QB": 20, "EDGE": 16, "WR": 13, "OT": 9, "CB": 9, "DT": 7, "RB": 7, "LB": 4, "S": 3, "TE": 2}
TEXTURE = (0.15, 2.0)        # every class, every position: spread of depth (log share) and of ceilings (CA points)
PIPE_PULL = 5.0              # pipeline points that make an identity e times likelier (capped below)
PIPE_RANGE = (0.4, 3.0)
TRIM = -0.6                  # ceiling points off every class: identities lift top-end counts a little (convexity)
REPEAT = 0.5                 # the same identity two classes running: this much likelier than usual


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
    last = (getattr(lg, "class_identity", None) or {}).get("kind")
    kinds = list(IDENTITIES)
    w = []
    for k in kinds:
        d = IDENTITIES[k]
        x = d["weight"] * max(PIPE_RANGE[0], min(PIPE_RANGE[1], math.exp(_pipe(lg, d["pipes"]) / PIPE_PULL)))
        w.append(x * (REPEAT if k == last and k != "ordinary" else 1.0))
    kind = rng.choices(kinds, weights=w, k=1)[0] if v > 0 else "ordinary"
    return build(kind, v, rng)


def build(kind, v=1.0, rng=random):
    d = IDENTITIES[kind]
    exp_mult, exp_lift, exp_stars, exp_strength = _expectations(round(v, 3))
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
        depth[pos] /= exp_mult[pos]
        lift[pos] -= exp_lift[pos]
    elite = {pos: max(0.25, 1.0 - STAR_EQUIV * exp_stars[pos] / _usual_elites(pos)) * (d.get("elite", 1.0) ** v)
             / _elite_norm(round(v, 3)) for pos in POSITIONS}
    return {"kind": kind, "depth": depth, "lift": lift, "stars": stars, "thin": thin,
            "noise": 4.5 - 1.2 * min(1.0, v), "strength": d.get("strength", 0.0) * v - exp_strength + TRIM * min(1.0, v), "elite": elite}


def _usual_elites(pos):
    """Scattered elite ceilings a class has at a position without identities (draft.generate_class)."""
    import draft
    tot = sum(draft.DRAFT_POS_DIST.values())
    return max(0.05, draft.ELITE_CHANCE * draft.DRAFTABLE * draft.DRAFT_POS_DIST[pos] / tot)


@lru_cache(maxsize=8)
def _elite_norm(v):
    """The 'elite' shares of some identities, averaged back to 1 over all classes."""
    tot = sum(d["weight"] for d in IDENTITIES.values())
    return sum(d["weight"] / tot * d.get("elite", 1.0) ** v for d in IDENTITIES.values())


@lru_cache(maxsize=8)
def _expectations(v):
    """Average depth share, ceiling change, headline prospects and class strength per position over all
    classes (at a neutral pipeline)."""
    tot = sum(d["weight"] for d in IDENTITIES.values())
    mult = {p: 0.0 for p in POSITIONS}
    lift = {p: 0.0 for p in POSITIONS}
    stars = {p: 0.0 for p in POSITIONS}
    strength = 0.0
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
            if pos is None:
                for q, wq in STAR_POS.items():
                    if q in stars:
                        stars[q] += P * n * wq / star_tot
            else:
                stars[pos] += P * n
        strength += P * d.get("strength", 0.0) * v
    return mult, lift, stars, strength


def star_archetypes(lg, pos, n, rng=random):
    """Different kinds of headline prospect at one position: a receiver class has its deep threat, its slot
    man and its contested-catch receiver, not three of one kind."""
    from player import ARCHETYPES
    table = ARCHETYPES.get(pos, {})
    if not table:
        return [None] * n
    weights = (getattr(lg, "archetype_weights", {}) or {}).get(pos) or {}
    names = list(table)
    out = []
    for _ in range(n):
        pool = [x for x in names if x not in out] or names
        out.append(rng.choices(pool, weights=[max(0.5, weights.get(x, table[x][0])) for x in pool], k=1)[0])
    return out


# ── What the media call a class ──────────────────────────────────────────────

# A typical class on the consensus board, by position: prospects in the top 32, in the top 100 and
# with a Pro Bowl ceiling (mean, spread).
# Refit with: python tools/class_probe.py 100 1 --baseline
BOARD_NORM = {
    "QB": ((3.5, 1.4), (6.9, 1.5), (1.1, 1.6)), "RB": ((2.6, 1.5), (8.3, 3.3), (4.2, 3.0)),
    "WR": ((4.5, 2.1), (13.7, 5.0), (4.6, 3.7)), "TE": ((1.3, 1.1), (5.3, 2.2), (2.1, 1.8)),
    "OT": ((2.7, 1.6), (8.9, 3.0), (1.8, 1.8)), "IOL": ((1.9, 1.3), (7.0, 2.5), (2.6, 2.1)),
    "DT": ((2.8, 1.5), (8.8, 2.6), (3.0, 2.1)), "EDGE": ((4.1, 1.9), (11.6, 3.4), (2.7, 2.3)),
    "LB": ((2.7, 1.4), (8.8, 3.0), (4.0, 2.6)), "CB": ((3.9, 1.7), (12.0, 3.8), (4.9, 3.3)),
    "S": ((1.9, 1.3), (6.9, 2.2), (3.3, 2.2)),
}
STRENGTH_NORM = (133.9, 5.4)       # average consensus ceiling of prospects 11-100 (CA points): mean, spread
PRO_VIEW, ELITE_VIEW = 84, 97      # consensus ceilings (overall) the media call a Pro Bowl talent, a franchise talent
ELITE_NORM = (3.0, 2.1)           # such prospects in the top 64: mean, spread

# Position groups a class can be named after: (positions, name, plural used in the text)
LABEL_GROUPS = [
    (("QB",), "The Quarterback Class", "quarterbacks"),
    (("EDGE", "DT", "LB"), "The Defensive Generation", "front-seven defenders"),
    (("WR",), "The Receiver Class", "receivers"),
    (("OT", "IOL"), "The Offensive Line Class", "offensive linemen"),
    (("CB", "S"), "The Secondary Class", "defensive backs"),
    (("RB",), "The Running Back Class", "running backs"),
    (("TE",), "The Tight End Class", "tight ends"),
]
POS_WORDS = {"QB": ("quarterback", "quarterbacks"), "RB": ("running back", "running backs"),
             "WR": ("receiver", "receivers"), "TE": ("tight end", "tight ends"),
             "OT": ("offensive tackle", "offensive tackles"), "IOL": ("interior lineman", "interior linemen"),
             "DT": ("defensive tackle", "defensive tackles"), "EDGE": ("edge rusher", "edge rushers"),
             "LB": ("linebacker", "linebackers"), "CB": ("cornerback", "cornerbacks"), "S": ("safety", "safeties")}
AREA = {"IOL": "guard and center", "EDGE": "edge rusher"}
NUMBER = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
WEAK_AT, STRONG_AT, STARS_AT = -1.25, 0.95, 1.1   # the whole class, or its franchise talents, far from typical
NAMED_AT = 1.45                    # how far above a typical class (spreads) a group must stand to name the class
DEEP_AT, THIN_AT = 1.0, -1.0       # a position's outlook on the board: deep or thin (spreads from typical)


def _num(n):
    return NUMBER[n] if 0 <= n < len(NUMBER) else str(n)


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


def describe(ranked, year):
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
        groups.append((z, ps, name, plural))
    groups.sort(key=lambda g: -g[0])
    str_z = _z(s["strength"], STRENGTH_NORM)
    elite_z = _z(len(s["elite"]), ELITE_NORM)
    top = [p for p in ranked if p.proj_rank and p.proj_rank <= 3]
    lead = groups[0]
    # In a rich class every position looks good, so one must stand out further to give the class its name
    if lead[0] - 0.5 * max(0.0, str_z) >= NAMED_AT:
        label, kind = lead[2], "group"
    elif elite_z >= STARS_AT:
        label, kind = "The Star Class", "stars"
    elif str_z <= WEAK_AT:
        label, kind = "The Weak Class", "weak"
    elif str_z >= STRONG_AT:
        label, kind = "The Deep Class", "deep"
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
    if top and kind != "weak":
        lead_men = top[:2] if kind in ("group", "stars") else top[:1]
        bits.append("headlined by " + " and ".join(f"{h.position} {h.name} ({h.college})" for h in lead_men))
    blurb = "; ".join(bits) + "."
    return {"year": year, "label": label, "blurb": blurb, "outlook": outlook,
            "r1": dict(s["r1"]), "t100": dict(s["t100"]), "strength_z": round(str_z, 2),
            "franchise": [p.id for p in s["elite"]], "headliners": [p.id for p in top]}


def strength_z(lg, year):
    """How strong the media think a coming class is (spreads from typical), or 0 if it isn't known yet."""
    rec = (getattr(lg, "draft_classes", None) or {}).get(year)
    return rec.get("strength_z", 0.0) if rec and rec.get("verdict") is None else 0.0


def record(lg, ranked, ident):
    """Name the coming class and keep it in the league's history."""
    year = lg.year + 1
    rec = describe(ranked, year)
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
        lived = "It lived up to its name: " if name == rec.get("label") else ""
        count = _num(len(mine))
        return (("The Legendary " if margin >= LEGEND_AT else "A Strong ") + name[4:],
                f"{lived}{count if lived else count.capitalize()} {plural} reached Pro Bowl level, "
                f"led by {names(mine)}.")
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
