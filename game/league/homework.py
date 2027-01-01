"""
homework.py — what clubs find out about draft prospects away from the game film, and who they believe.

Three things a rating cannot say, each true underneath and seen by every club through its own, sometimes wrong, eyes:

  character   work rate and temperament (Player.hidden). Word from his school is all a club has at first (`read`),
              so its view leans toward ordinary; a visit brings it close to the man. A few prospects were suspended
              in college (likelier for poor workers and short fuses) or arrested without a charge (which says
              nothing about them). Both are public, and both cost them on draft day.
  medical     an old college injury may not have healed well (Player.old_injury): that body part stays likelier to
              go again for good (injuries._recur). Doctors grade everybody at the combine, and again on a visit.
  scouts      every scout has an opinion of his own on how good a prospect can be (`opinions`). The club's estimate
              is unchanged by it; the split shows how sure to be. Three years on, the players settle who was right
              (Scout.right, Scout.wrong).

Each club brings in VISITS prospects between the season and the draft. CPU clubs choose theirs after the combine, and
the user's scouts use any he leaves when the draft begins. A club's board moves by `board_points`: gamblers care less.

NFL: 30 visits a club, with interviews and physicals but no workouts. Prospects suspended in college went about 25
picks later and started fewer games; those charged about 15 later with no difference on the field, and those arrested
but never charged did at least as well (Weir and Wu, 2014). Up to 6% fail a combine physical; failed players had about
half the career games of the best grades, though 36% of them still played (orthopaedic grades, 1987-2000).

Everything here draws its own random numbers (seeded by league, club and player), so nothing else in the sim moves.
"""
import math

import college
import staff as staff_mod

VISITS = 30
VISIT_FILM = 10.0            # scouting knowledge a visit adds
CLOSED = ("regular", "playoffs")

# ── Character ──
MEAN, SPREAD = 53.0, 15.5    # work rate and temperament of a draft class
HEARSAY = 23.0               # error of what a school says about its player...
OWN_SCOUT = 0.35             # ...less this much per point of the scout covering his region
KNOWN = 0.35                 # share of that error a full scouting file takes away
VISIT_ERROR = 0.40           # what is left of it after a visit
WORK, TEMPER = 0.6, 0.4      # how a club weighs the two
GRADES = ((18, "Model pro"), (9, "High character"), (-9, "No concerns"), (-17, "Questions"), (-999, "Red flag"))
CHAR_CA = 0.17               # board points per point of character
CHAR_MIN, CHAR_MAX = -7.0, 3.0

SUSPENDED = 0.03            # chance for an ordinary character
ARRESTED = 0.02
INCIDENT_COST = {"suspended": 5.0, "arrested": 3.0}
SUSPENSIONS = ("Suspended {n} games for breaking team rules", "Suspended {n} games after missing team meetings",
               "Suspended {n} games over a failed drug test", "Suspended {n} games after a fight at practice")
ARREST = "Arrested in {y}, never charged"

# ── Medical ──
REGIONS = {"Ankle sprain": "ankle", "Hamstring strain": "hamstring", "Concussion": "head", "Shoulder sprain": "shoulder",
           "Broken hand": "hand", "Turf toe": "foot", "High ankle sprain": "ankle", "MCL sprain": "knee",
           "Broken foot": "foot", "Broken collarbone": "shoulder", "Torn meniscus": "knee", "Broken wrist": "hand",
           "Torn ACL": "knee", "Torn labrum": "shoulder", "Achilles tear": "lower leg", "Broken leg": "lower leg",
           "Lisfranc injury": "foot"}
SERIOUS = 5                  # games missed that make a doctor look twice
HEALED = (0.55, 1.0)         # what a serious injury leaves behind: median extra risk to that body part, spread (log)
OLD_MAX = 4.0
EXAM_ERROR = 0.60            # a combine exam's error
MEDICAL = ((0.9, "Cleared", 0.0), (1.8, "Minor concern", 1.5), (2.8, "Major concern", 5.0), (99, "Failed", 11.0))

# ── Scouts ──
OPINION = 0.65               # an opinion is this much his own eyes, the rest the club's shared film
SPLIT, MIXED = 10, 5         # rating points between the highest and the lowest opinion
TRACKED = 150                # prospects whose arguments are remembered
JUDGED_AFTER = 3             # seasons


def _rng(*parts):
    return college._rng("homework", *parts)


# ── The truth, written when the class is made ────────────────────────────────

def character(work, temper):
    return WORK * (work - MEAN) + TEMPER * (temper - MEAN)


def build_class(lg, cls):
    seed = college.league_seed(lg)
    for p in cls:
        r = _rng(seed, p.id)
        c = character(p.hidden.get("work_rate", MEAN), p.hidden.get("temperament", MEAN))
        rows = [s for s in (p.college_career or {}).get("seasons", []) if s["role"] != "Redshirt"]
        p.college_trouble = None
        if rows and r.random() < min(0.4, SUSPENDED * math.exp(-c / 11.0)):
            p.college_trouble = ("suspended", r.choice(rows)["y"], r.choice(SUSPENSIONS).format(n=r.randint(2, 4)))
        elif rows and r.random() < ARRESTED:
            y = r.choice(rows)["y"]
            p.college_trouble = ("arrested", y, ARREST.format(y=y))
        p.old_injury = _old_injury(p, r)


def _old_injury(p, r):
    """What is left of his college injuries: the worst of them that did not heal well, or None."""
    worst = None
    for year, name, games in (p.college_career or {}).get("injuries", []):
        if games < SERIOUS:
            continue
        risk = min(OLD_MAX, HEALED[0] * math.exp(r.gauss(0, HEALED[1])) * min(1.4, 0.6 + games / 12.0))
        if worst is None or risk > worst["risk"]:
            worst = {"region": REGIONS.get(name, "body"), "name": name, "year": year, "risk": round(risk, 2)}
    return worst if worst and worst["risk"] >= 0.15 else None


# ── Visits ───────────────────────────────────────────────────────────────────

def visits(lg, abbr):
    return lg.visits.get(abbr, [])


def visited(lg, team, p):
    return team is not None and p.id in lg.visits.get(team.abbr, ())


def is_open(lg):
    """Between the season and the first pick."""
    return bool(lg.draft_class) and lg.phase not in CLOSED and lg.phase != "preseason" and not lg.draft_log


def visits_left(lg, team):
    return VISITS - len(visits(lg, team.abbr))


def invite(lg, team, p):
    """Bring a prospect in. Returns (ok, message)."""
    if not is_open(lg):
        return False, "Visits take place between the end of the season and the draft."
    if visited(lg, team, p):
        return False, f"{p.name} has already been in."
    if visits_left(lg, team) <= 0:
        return False, f"All {VISITS} visits are used."
    lg.visits.setdefault(team.abbr, []).append(p.id)
    know = lg.scout_knowledge.setdefault(team.abbr, {})
    know[p.id] = min(100.0, know.get(p.id, 0.0) + VISIT_FILM)
    return True, f"{p.name} came in to see you."


def staff_visits(lg, team):
    """A club's scouts fill the visits left: men who could be there for its picks, above all those with a question."""
    left = visits_left(lg, team)
    if left <= 0 or not is_open(lg):
        return []
    r = _rng("visits", team.abbr, lg.year, left)
    needs = team.needs()

    def want(p):
        v = r.gauss(0, 1.0) - (p.proj_rank or 400) / 110.0 + 0.8 * needs.get(p.position, 0)
        return v + (0.8 if p.college_trouble or old_scare(p) else 0.0) + (0.7 if split(lg, team, p)[0] == "Split" else 0.0)
    pool = [p for p in lg.draft_class[:260] if not visited(lg, team, p)]
    got = sorted(pool, key=want, reverse=True)[:left]
    for p in got:
        invite(lg, team, p)
    return got


def combine_week(lg):
    """After the combine every CPU club draws up its list of visits."""
    for team in lg.teams.values():
        if team.abbr != lg.user_abbr:
            staff_visits(lg, team)


def draft_day(lg):
    """The user's scouts use the visits he left, and every scouting department's arguments go on record."""
    team = lg.user_team
    if team is not None:
        got = staff_visits(lg, team)
        if got:
            lg.add_news("Draft", f"Your scouts used the {len(got)} pre-draft visits you had left, among them "
                                 + ", ".join(f"{p.position} {p.name}" for p in got[:3]) + ".", team.abbr)
    record_arguments(lg)


# ── What a club believes ─────────────────────────────────────────────────────

def _covering(team, p):
    region = staff_mod.college_region(p.college)
    return max((s.overall for s in getattr(team, "scouts", None) or [] if s.region == region), default=0.0)


def _error(lg, team, p):
    e = (HEARSAY - OWN_SCOUT * _covering(team, p)) * (1.0 - KNOWN * staff_mod.knowledge(lg, team.abbr, p.id) / 100.0)
    return e * (VISIT_ERROR if visited(lg, team, p) else 1.0)


def traits(lg, team, p):
    """His hidden traits as this club sees them: what it heard, pulled toward ordinary by how little it knows."""
    e = _error(lg, team, p)
    trust = SPREAD ** 2 / (SPREAD ** 2 + e ** 2)
    r = _rng("traits", team.abbr, p.id)
    return {k: MEAN + trust * (p.hidden[k] + r.gauss(0, 1) * e - MEAN) for k in sorted(p.hidden)}


def seen_traits(lg, team, p):
    """His traits as the user may see them: a rookie no club has signed only shows what was heard of him."""
    return p.hidden if team is None or p.years_pro > 0 or p.team is not None else traits(lg, team, p)


def grade(score):
    return next(word for floor, word in GRADES if score >= floor)


def read(lg, team, p):
    """(character score, its word) as this club sees him."""
    t = traits(lg, team, p)
    c = character(t.get("work_rate", MEAN), t.get("temperament", MEAN))
    return c, grade(c)


def read_text(lg, team, p):
    """The staff's sentence on his character."""
    t = traits(lg, team, p)
    w, m = t.get("work_rate", MEAN), t.get("temperament", MEAN)
    said = []
    if w >= 63 or w <= 43:
        said.append("a hard worker" if w >= 63 else "his effort comes and goes")
    if m >= 63 or m <= 43:
        said.append("even-tempered" if m >= 63 else "a short fuse")
    text = (" and ".join(said) if said else "nothing stands out")
    text = text[0].upper() + text[1:]
    if visited(lg, team, p):
        return f"{text}, from his visit."
    return f"{text}, from what his school says. A visit would tell you more."


def exam_done(lg):
    return lg.phase not in CLOSED


def old_scare(p):
    """He missed a long stretch in college: everybody knows it."""
    return any(g >= SERIOUS for _y, _n, g in (p.college_career or {}).get("injuries", []))


def medical(lg, team, p):
    """(extra risk this club's doctors see, their grade, what it costs on a board). Only an old injury raises a doubt,
    and the doctors can be too worried about one that healed, or miss one that didn't."""
    if not old_scare(p):
        return 0.0, MEDICAL[0][1], 0.0
    true = p.old_injury["risk"] if p.old_injury else 0.0
    e = EXAM_ERROR * (VISIT_ERROR if visited(lg, team, p) else 1.0)
    seen = max(0.0, true + _rng("exam", team.abbr, p.id).gauss(0, 1) * e)
    word, cost = next((w, c) for top, w, c in MEDICAL if seen < top)
    return seen, word, cost


def medical_text(lg, team, p):
    hurt = "; ".join(f"{n} in {y}" for y, n, g in (p.college_career or {}).get("injuries", []) if g >= SERIOUS)
    if not hurt:
        return "No long injury in college."
    word = medical(lg, team, p)[1]
    return hurt + {"Cleared": ": healed, say your doctors.", "Minor concern": ": your doctors would keep an eye on it.",
                   "Major concern": ": your doctors expect more trouble with it.",
                   "Failed": ": your doctors would not pass him."}[word]


def board_points(lg, team, p):
    """What his character and his body move him on this club's board."""
    g = getattr(team, "gm", None)
    care = 1.35 - 0.7 * (g.t("risk") if g is not None else 0.5)
    v = max(CHAR_MIN, min(CHAR_MAX, CHAR_CA * read(lg, team, p)[0]))
    if p.college_trouble:
        v -= INCIDENT_COST[p.college_trouble[0]]
    if exam_done(lg):
        v -= medical(lg, team, p)[2]
    return v * care


def media_points(p):
    """The media board only knows what was in the papers."""
    return -INCIDENT_COST[p.college_trouble[0]] if p.college_trouble else 0.0


# ── The scouts' own opinions ─────────────────────────────────────────────────

def opinions(lg, team, p):
    """[(scout, the CA he thinks this prospect can reach)], highest first. Good judges of potential, and the one who
    covers his region, are nearer the truth; now and then one sees what the whole league is missing in a sleeper."""
    est_ca, est_pa, _e, _w = staff_mod.estimate(lg, team, p)
    region = staff_mod.college_region(p.college)
    k = staff_mod.knowledge(lg, team.abbr, p.id) / 100.0
    out = []
    for s in getattr(team, "scouts", None) or []:
        r = _rng("opinion", s.name, p.id)
        z, believer = r.gauss(0, 1), r.random() < 0.04 + 0.01 * s.potential
        err = (6.0 + (20 - s.potential) * 1.1) * (1.0 if s.region == region else 1.3) * (1.2 - 0.4 * k)
        seen = staff_mod.draft_view(p, 0.3 if believer else 1.0)[1]
        out.append((s, max(est_ca, est_pa * (1 - OPINION) + (seen + z * err) * OPINION)))
    return sorted(out, key=lambda x: -x[1])


def split(lg, team, p):
    """(Agree / Mixed / Split, [(scout, the rating he thinks this prospect can reach)])"""
    from ratings import ovr_from_ca
    room = staff_mod.estimate(lg, team, p)[3] / 2         # the best he could be, as the POT est on the same screen
    got = [(s, ovr_from_ca(ca + room, p.position)) for s, ca in opinions(lg, team, p)]
    d = got[0][1] - got[-1][1] if len(got) > 1 else 0
    return ("Split" if d >= SPLIT else "Mixed" if d >= MIXED else "Agree"), got


def record_arguments(lg):
    """Every club's split opinions on this class: who was high on whom, and the line between them."""
    if any(c["year"] == lg.year for c in lg.scout_calls):
        return
    rows = []
    for team in lg.teams.values():
        for p in lg.draft_class[:TRACKED]:
            if split(lg, team, p)[0] != "Split":
                continue
            got = opinions(lg, team, p)
            rows.append((p, got[0][0], got[-1][0], (got[0][1] + got[-1][1]) / 2.0))
    lg.scout_calls.append({"year": lg.year, "rows": rows})


def judge_arguments(lg):
    """Three seasons on everybody can see what they became."""
    keep = []
    for c in lg.scout_calls:
        if lg.year - c["year"] < JUDGED_AFTER:
            keep.append(c)
            continue
        for p, high, low, line in c["rows"]:
            up = p.pa >= line
            for s, ok in ((high, up), (low, not up)):
                s.right += ok
                s.wrong += not ok
    lg.scout_calls = keep


def record_text(s):
    n = s.right + s.wrong
    return f"{s.right}-{s.wrong}" if n else "—"


def report(lg, team, p):
    """What the club believed on the day it drafted him (Player.draft_report)."""
    word, got = split(lg, team, p)
    return {"year": lg.year + 1, "character": read(lg, team, p)[1], "medical": medical(lg, team, p)[1],
            "visit": visited(lg, team, p), "scouts": word,
            "high": (got[0][0].name, got[0][1]) if got else None,
            "low": (got[-1][0].name, got[-1][1]) if len(got) > 1 else None}


def report_text(rep):
    text = f"Character: {rep['character'].lower()}. Medical: {rep['medical'].lower()}."
    if rep["high"] and rep["low"] and rep["scouts"] != "Agree":
        text += f" {rep['high'][0]} saw a {rep['high'][1]}, {rep['low'][0]} a {rep['low'][1]}."
    elif rep["high"]:
        text += f" Your scouts agreed on about {rep['high'][1]}."
    return text + (" He came in for a visit." if rep["visit"] else " He never came in for a visit.")
