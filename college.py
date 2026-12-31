"""
college.py — fictional college careers for draft prospects, and how clubs read them.

Every prospect played somewhere: a program in a conference, on teams that won or lost, behind
or in front of other players, with good or poor help around him, in an offense that threw a lot
or a little. His college numbers come from his ability at the time *and* all of that context,
plus luck, so production is evidence, never a rating:

    edge  = (his level that season - the level of the players he faced) / EDGE_SCALE
    eff   = EFF_TOP * tanh(EFF_BEND * (edge - 1)) + help around him + luck
    stats = role (starter, rotation, backup) x games x his team's volume x eff

A 1,500-yard receiver against weak competition can be a lesser pro than a 1,000-yard one in the
SEC; a quarterback's numbers can be his offensive line's and receivers'. Clubs read production two
ways: as box-score numbers (`raw`), and put back in context (`adjusted`: competition, help, role,
system taken out). Analytics-minded GMs lean on the adjusted read, old-school ones on the raw one,
and production only nudges what the scouts already believe from film (`board_shift`). Nothing here
changes a rating: careers are written from the player, never the other way round, and draw their
own random numbers (seeded by league, year and player), so the rest of the sim is untouched.

Programs rise and fall on their own (a slow random walk around a base level, coaching eras that
change their offense every few years), so the same school is a power in one decade and ordinary in
the next. Seasons of every program are worked out from the league and year alone (no saved state).
"""
import math
import random
import zlib

from ratings import OVR_ANCHORS

# ── Programs and conferences ───────────────────────────────────────────────
# (conference, level of the conference's average team, FBS?) Team level: 30 = weak FCS, 90 = a juggernaut.
CONFERENCES = {
    "SEC": (70, True), "Big Ten": (69, True), "Big 12": (61, True), "ACC": (60, True),
    "Independent": (64, True), "Pac-12": (49, True), "American": (49, True), "Mountain West": (46, True),
    "Sun Belt": (46, True), "Conference USA": (42, True), "MAC": (41, True),
    "Missouri Valley": (38, False), "Big Sky": (35, False), "CAA": (34, False), "Southern": (32, False),
    "SWAC": (27, False), "MEAC": (27, False),
}
PROGRAMS = {
    # school: (conference, base level against the conference average)
    "Alabama": ("SEC", 17), "Georgia": ("SEC", 18), "LSU": ("SEC", 11), "Texas": ("SEC", 14),
    "Oklahoma": ("SEC", 6), "Florida": ("SEC", 3), "Auburn": ("SEC", 2), "Tennessee": ("SEC", 6),
    "Texas A&M": ("SEC", 5), "Ole Miss": ("SEC", 5), "Mississippi St.": ("SEC", -8), "Arkansas": ("SEC", -7),
    "Kentucky": ("SEC", -8), "South Carolina": ("SEC", -2), "Missouri": ("SEC", -1),
    "Ohio State": ("Big Ten", 19), "Michigan": ("Big Ten", 13), "USC": ("Big Ten", 6),
    "Penn State": ("Big Ten", 11), "Oregon": ("Big Ten", 14), "Washington": ("Big Ten", 3),
    "Wisconsin": ("Big Ten", -2), "Iowa": ("Big Ten", 0), "Nebraska": ("Big Ten", -5),
    "Minnesota": ("Big Ten", -6), "Michigan State": ("Big Ten", -6), "Purdue": ("Big Ten", -11),
    "Illinois": ("Big Ten", -4), "Northwestern": ("Big Ten", -10), "Maryland": ("Big Ten", -7),
    "Rutgers": ("Big Ten", -9), "UCLA": ("Big Ten", -5),
    "Clemson": ("ACC", 14), "Florida State": ("ACC", 8), "Miami": ("ACC", 10), "Pittsburgh": ("ACC", 0),
    "Virginia Tech": ("ACC", -1), "Louisville": ("ACC", 3), "North Carolina": ("ACC", 0), "NC State": ("ACC", -1),
    "Duke": ("ACC", -2), "Wake Forest": ("ACC", -6), "Boston College": ("ACC", -5), "Syracuse": ("ACC", -3),
    "Stanford": ("ACC", -7), "California": ("ACC", -6), "SMU": ("ACC", 4),
    "Utah": ("Big 12", 5), "TCU": ("Big 12", 3), "Baylor": ("Big 12", 0), "Arizona": ("Big 12", -3),
    "Arizona State": ("Big 12", 4), "Colorado": ("Big 12", 0), "Kansas State": ("Big 12", 3),
    "Oklahoma State": ("Big 12", 0), "Iowa State": ("Big 12", 1), "West Virginia": ("Big 12", -2),
    "Texas Tech": ("Big 12", 3), "Houston": ("Big 12", -4), "Cincinnati": ("Big 12", -4), "UCF": ("Big 12", -3),
    "BYU": ("Big 12", 4),
    "Notre Dame": ("Independent", 18),
    "Oregon State": ("Pac-12", 0), "Washington State": ("Pac-12", 1), "Boise State": ("Pac-12", 10),
    "San Diego State": ("Pac-12", -1), "Fresno State": ("Pac-12", 2),
    "Memphis": ("American", 4), "Tulane": ("American", 6), "Navy": ("American", 0), "Army": ("American", 3),
    "Air Force": ("Mountain West", 2),
    "Toledo": ("MAC", 5), "Western Michigan": ("MAC", 1), "Central Michigan": ("MAC", -1),
    "Northern Illinois": ("MAC", 2),
    "Appalachian St.": ("Sun Belt", 3), "Coastal Carolina": ("Sun Belt", 0), "Marshall": ("Sun Belt", 0),
    "James Madison": ("Sun Belt", 6),
    "Liberty": ("Conference USA", 6), "Sam Houston": ("Conference USA", -1), "Delaware": ("Conference USA", -3),
    "North Dakota State": ("Missouri Valley", 12), "South Dakota State": ("Missouri Valley", 10),
    "Montana": ("Big Sky", 6), "Villanova": ("CAA", 3), "Furman": ("Southern", 2),
    "Jackson State": ("SWAC", 6), "Grambling": ("SWAC", 0), "Howard": ("MEAC", 1),
}
WALK = 0.8            # how much of last year's rise or fall a program keeps
WALK_SD = 4.0         # yearly change in level (about 6.7 points either way over the long run)
STYLES = {            # offense a program runs in a coaching era: pass share of plays, weight
    "Air raid": (0.62, 2), "Spread": (0.52, 5), "Pro style": (0.47, 4), "Run first": (0.40, 3),
    "Option": (0.24, 0.6),
}
ERA_YEARS = 5         # a program's offense changes about this often (coaching turnover)

# ── Players ──────────────────────────────────────────────────────────────────
# His level on the same scale as the players he faces: LEVEL_AT + LEVEL_PER x (z + 3), with z his
# ability against an average NFL starter at the position (an average first-rounder is about 75)
LEVEL_AT, LEVEL_PER = 60.0, 7.0
EDGE_SCALE = 15.0
EFF_TOP, EFF_BEND = 1.3, 0.4
LUCK = 0.22           # one season's luck (starters; backups' numbers are noisier)
GROWTH = (2.0, 4.0)   # level gained per college season (raw players more, polished less)
INJURY_SEASON = 0.20  # chance of an injury that costs games, per season, for a normal body

INJURIES = {   # tier: (share, games missed, names)
    "minor": (0.55, (1, 2), ["Ankle sprain", "Hamstring strain", "Concussion", "Shoulder sprain",
                             "Broken hand", "Turf toe"]),
    "moderate": (0.32, (3, 6), ["High ankle sprain", "MCL sprain", "Broken foot", "Broken collarbone",
                                "Torn meniscus", "Broken wrist"]),
    "season": (0.13, (99, 99), ["Torn ACL", "Torn labrum", "Achilles tear", "Broken leg",
                                "Lisfranc injury"]),
}

GROUP = {"QB": "pass", "RB": "rush", "FB": "rush", "WR": "rec", "TE": "rec", "OT": "line", "IOL": "line",
         "DT": "front", "EDGE": "front", "LB": "front", "CB": "back", "S": "back", "K": "kick", "P": "punt"}
# How much a club's read of production can move its view of a prospect, by position (linemen and
# specialists leave little in a box score)
INFORMATIVE = {"QB": 1.0, "RB": 0.9, "WR": 1.0, "TE": 0.8, "FB": 0.4, "OT": 0.3, "IOL": 0.3, "DT": 0.7,
               "EDGE": 0.9, "LB": 0.8, "CB": 0.7, "S": 0.7, "K": 0.5, "P": 0.4}
BOARD_WEIGHT = (0.12, 0.18)  # share of (production read - film read) a club takes: base + x analytics
BOARD_MAX = 9.0              # most CA points production moves a club's view of a prospect
MEDIA_WEIGHT = 2.5           # points a box-score standout gains on the media board (per SD, at most 2 SD)
INJURY_DOCK = 0.12           # board points a club takes off per game he missed with injuries (most 4)


def league_seed(lg):
    return zlib.crc32(f"{getattr(lg, 'name', '')}:{getattr(lg, 'era_start', '')}".encode())


def _rng(*parts):
    return random.Random(zlib.crc32(":".join(str(x) for x in parts).encode()))


def conference(college):
    return PROGRAMS.get(college, ("Independent", 0))[0]


def fbs(college):
    return CONFERENCES[conference(college)][1]


def level(seed, college, year):
    """A program's level in a season: its base plus a slow random walk of its own."""
    conf, base = PROGRAMS.get(college, ("Independent", -15))
    drift = sum(WALK ** k * _rng(seed, college, year - k, "walk").gauss(0, WALK_SD) for k in range(12))
    return CONFERENCES[conf][0] + base + drift


def style(seed, college, year):
    off = _rng(seed, college, "era").randrange(ERA_YEARS)
    r = _rng(seed, college, (year + off) // ERA_YEARS, "style")
    names = list(STYLES)
    return r.choices(names, weights=[STYLES[n][1] for n in names], k=1)[0]


_SEASONS = {}


def season(lg_or_seed, year):
    """Every program's season: {college: {"lvl", "w", "l", "post", "rank", "sos", "sos_rank", "off", "def",
    "style"}}. Worked out from the league and year alone, so it is the same every time it is asked for."""
    seed = lg_or_seed if isinstance(lg_or_seed, int) else league_seed(lg_or_seed)
    key = (seed, year)
    if key in _SEASONS:
        return _SEASONS[key]
    r = _rng(seed, year, "season")
    out = {}
    for c in PROGRAMS:
        lvl = level(seed, c, year)
        s = lvl + r.gauss(0, 5)                       # how good this team really was this year
        conf = conference(c)
        cmean = CONFERENCES[conf][0]
        opps = [r.gauss(cmean, 8) for _ in range(9 if conf != "Independent" else 12)]
        if fbs(c):
            opps += [r.gauss(62, 10), r.gauss(45, 8), r.gauss(33, 6)][:12 - len(opps)]
            while len(opps) < 12:
                opps.append(r.gauss(58, 12))
        else:
            opps += [r.gauss(60, 10), r.gauss(cmean, 6), r.gauss(cmean - 3, 6)]
        w = sum(1 for o in opps if r.random() < 1 / (1 + math.exp(-(s - o) / 7.0)))
        out[c] = {"lvl": lvl, "s": s, "w": w, "l": len(opps) - w, "post": "", "rank": 0,
                  "sos": sum(opps) / len(opps), "opps": len(opps),
                  "off": r.gauss((lvl - 58) / 18.0, 0.8), "def": r.gauss((lvl - 58) / 18.0, 0.8),
                  "style": style(seed, c, year)}

    def play(a, b):
        sa, sb = out[a]["s"], out[b]["s"]
        win = a if r.random() < 1 / (1 + math.exp(-(sa - sb) / 7.0)) else b
        for t, o in ((a, b), (b, a)):
            x = out[t]
            x["w" if t == win else "l"] += 1
            x["sos"] = (x["sos"] * x["opps"] + out[o]["s"]) / (x["opps"] + 1)
            x["opps"] += 1
        return win, (b if win == a else a)

    def score(c):
        x = out[c]
        return x["w"] * 6 + x["sos"] * 0.6 + x["s"] * 0.3
    notes = {c: [] for c in PROGRAMS}
    # Conference title games, then a 12-team playoff; the rest of the winning teams go to bowl games
    for conf, (_m, is_fbs) in CONFERENCES.items():
        mem = sorted((c for c in PROGRAMS if conference(c) == conf), key=score, reverse=True)
        if not is_fbs or conf == "Independent" or not mem:
            continue
        if len(mem) >= 2:
            win, _lose = play(mem[0], mem[1])
            notes[win].append(f"won the {conf}")
        elif out[mem[0]]["w"] >= 8:
            notes[mem[0]].append(f"won the {conf}")
    top = sorted((c for c in PROGRAMS if fbs(c)), key=score, reverse=True)
    f = top[:12]
    first = [play(f[4 + i], f[11 - i]) for i in range(4)]          # 5 v 12, 6 v 11, 7 v 10, 8 v 9
    for _w, lose in first:
        notes[lose].append("lost in the playoff's first round")
    quarter = [play(f[i], first[3 - i][0]) for i in range(4)]       # the top four seeds wait
    for _w, lose in quarter:
        notes[lose].append("lost in the playoff quarterfinals")
    semi = [play(quarter[0][0], quarter[3][0]), play(quarter[1][0], quarter[2][0])]
    for _w, lose in semi:
        notes[lose].append("lost in the playoff semifinals")
    champ, second = play(semi[0][0], semi[1][0])
    notes[second].append("lost the national championship game")
    notes[champ].append("national champions")
    for c in top[12:]:
        if out[c]["w"] >= 6:
            i = top.index(c)
            o = top[max(12, min(len(top) - 1, i + r.choice((-3, -2, -1, 1, 2, 3))))]
            if o == c:
                continue
            sa, so = out[c]["s"], out[o]["s"]
            won = r.random() < 1 / (1 + math.exp(-(sa - so) / 7.0))
            out[c]["w" if won else "l"] += 1
            notes[c].append("won a bowl game" if won else "lost a bowl game")
    fcs = sorted((c for c in PROGRAMS if not fbs(c)), key=score, reverse=True)[:4]
    if len(fcs) == 4:
        (a, la), (b, lb) = play(fcs[0], fcs[3]), play(fcs[1], fcs[2])
        ch, lc = play(a, b)
        for c in (la, lb, lc):
            notes[c].append("lost in the FCS playoffs")
        notes[ch].append("FCS national champions")
    for c, n in notes.items():
        txt = ", ".join(n)
        out[c]["post"] = txt[:1].upper() + txt[1:]
        out[c]["champ"] = "national champions" in n
    ranked = sorted((c for c in PROGRAMS if fbs(c)), key=lambda c: (out[c]["champ"], score(c)), reverse=True)
    for i, c in enumerate(ranked[:25]):
        out[c]["rank"] = i + 1
    by_sos = sorted(PROGRAMS, key=lambda c: -out[c]["sos"])
    for i, c in enumerate(by_sos):
        out[c]["sos_rank"] = i + 1
    _SEASONS[key] = out
    if len(_SEASONS) > 64:
        _SEASONS.pop(next(iter(_SEASONS)))
    return out


def champion(lg, year):
    return next((c for c, x in season(lg, year).items() if x["champ"]), None)


# ── A player's career ────────────────────────────────────────────────────────

def _z(p, ca):
    mu, sd = OVR_ANCHORS[p.position]
    return (ca - mu) / sd


def to_level(p, ca):
    return LEVEL_AT + LEVEL_PER * (_z(p, ca) + 3.0)


def from_level(p, lvl):
    mu, sd = OVR_ANCHORS[p.position]
    return mu + sd * ((lvl - LEVEL_AT) / LEVEL_PER - 3.0)


def opp_level(sos):
    """The level of the players a team's schedule put in front of him (team level -> player level)."""
    return 10.0 + 0.55 * sos


def depth_bar(prog_level):
    """The level it takes to start at a program."""
    return 30.0 + 0.45 * prog_level


def _a(p, key):
    return (p.attrs.get(key, 70) - 70) / 10.0


def _pick_school(r, seed, year, recruit, exclude=None):
    """Recruiting: programs whose starters are about his level want him most; stars go to the giants."""
    names = [c for c in PROGRAMS if c != exclude]
    s = season(seed, year)
    w = [math.exp(-((depth_bar(s[c]["lvl"]) + 4 - recruit) ** 2) / 180.0) + 0.002 for c in names]
    return r.choices(names, weights=w, k=1)[0]


def _seasons(age):
    return {21: 3, 22: 4}.get(age, 5 if age >= 23 else 3)


def _injury(r, games, dur):
    """(name, games missed) of an injury this season, or None."""
    if r.random() >= INJURY_SEASON * dur:
        return None
    tiers = list(INJURIES)
    tier = r.choices(tiers, weights=[INJURIES[t][0] for t in tiers], k=1)[0]
    lo, hi = INJURIES[tier][1]
    missed = r.randint(lo, hi) if tier != "season" else r.randint(max(1, games - 10), games)
    return r.choice(INJURIES[tier][2]), min(games, missed)


def _season_row(r, p, seed, school, y, lv, bar_extra, redshirt_ok, dur, injuries):
    ss = season(seed, y)[school]
    bar = depth_bar(ss["lvl"]) + bar_extra
    look = lv + r.gauss(0, 4)
    if redshirt_ok and look < bar + 4:
        role, share = "Redshirt", 0.0
    elif look >= bar:
        role, share = "Starter", 1.0
    elif look >= bar - 9:
        role, share = "Rotation", 0.35
    else:
        role, share = "Backup", 0.08
    games = ss["w"] + ss["l"]
    if role == "Redshirt":
        gp = r.randint(0, 4)
    else:
        hurt = _injury(r, games, dur)
        if hurt:
            injuries.append((y, hurt[0], hurt[1]))
        gp = games - (hurt[1] if hurt else 0)
    group = GROUP[p.position]
    cast = ss["def"] if group in ("front", "back") else ss["off"]
    opp = opp_level(ss["sos"])
    edge = (lv - opp) / EDGE_SCALE
    help_ = HELP.get(group, 0.1) * cast
    luck = r.gauss(0, LUCK / math.sqrt(max(0.15, share or 0.15)))
    eff = EFF_TOP * math.tanh(EFF_BEND * (edge - 1.0)) + help_ + luck
    return {"y": y, "c": school, "conf": conference(school), "w": ss["w"], "l": ss["l"], "post": ss["post"],
            "rank": ss["rank"], "sos": ss["sos_rank"], "style": ss["style"], "role": role, "gp": gp,
            "gs": gp if role == "Starter" else 0, "st": _stats(r, p, eff, cast, share, gp, ss, lv - opp),
            "_e": round(eff, 3), "_o": round(opp, 2), "_h": round(help_, 3), "_s": share}


HELP = {"pass": 0.22, "rush": 0.2, "rec": 0.16, "front": 0.08, "back": 0.06}   # eff per SD of help around him


def build(lg, p, final_year=None, age=None, ca=None, keep_school=False):
    """Write his college career (Player.college_career). `final_year` is his last college season (the current
    season for a draft prospect), `age` his age as a prospect and `ca` his ability then. A prospect's school is
    chosen by recruiting and he may transfer; a veteran keeps the school he is known by."""
    seed = league_seed(lg)
    final_year = lg.year if final_year is None else final_year
    age = p.age if age is None else age
    if ca is None:
        ca = p.ca - (getattr(p, "overlooked", 0) or 0) * 0.2    # a sleeper's college tape only half shows it
    r = _rng("career", seed, p.id)
    n = _seasons(age)
    prof = p.dev_profile()
    grow = r.uniform(*GROWTH) * {"Raw": 1.35, "Polished": 0.75}.get(prof, 1.0)
    final = to_level(p, ca)
    years = [final_year - n + 1 + i for i in range(n)]
    lvls = [final - grow * (n - 1 - i) for i in range(n)]
    dur = (1.55 - p.attrs.get("injury_resistance", 70) / 100.0) / 0.85
    if keep_school:
        last = p.college if p.college in PROGRAMS else _pick_school(r, seed, years[-1], lvls[-1])
        school = last
        if n >= 3 and r.random() < 0.15:
            school = _pick_school(r, seed, years[0], lvls[0] + r.gauss(-6, 6), exclude=last)
    else:
        school = _pick_school(r, seed, years[0], lvls[0] + r.gauss(0, 6))
    move_at = r.randint(1, n - 1) if n >= 2 else None
    seasons, injuries = [], []
    i = 0
    while i < n:
        moved = bool(seasons) and seasons[-1]["c"] != school
        extra = 5 if i == 0 else 3 if moved else 2 if i == 1 else 0
        row = _season_row(r, p, seed, school, years[i], lvls[i], extra, n >= 5 and i == 0, dur, injuries)
        if moved:
            row["from"] = seasons[-1]["c"]
        seasons.append(row)
        i += 1
        if i == move_at and i < n:
            if keep_school:
                if school != last:
                    school = last
                continue
            # The transfer portal: a starter who outgrows a small school moves up, a backup stuck at a big one moves on
            bar = depth_bar(season(seed, years[i])[school]["lvl"])
            up = row["role"] == "Starter" and lvls[i] > bar + 10
            down = row["role"] in ("Backup", "Rotation", "Redshirt") and i >= 2
            if (up and r.random() < 0.45) or (down and r.random() < 0.3):
                school = _pick_school(r, seed, years[i], lvls[i] + r.gauss(0, 4), exclude=school)
    if keep_school and seasons[-1]["c"] != last:
        seasons[-1]["c"] = last
    if not keep_school:
        p.college = school
    p.college_career = {"seasons": seasons, "injuries": injuries, "final": final_year}
    return p.college_career


def _count(r, lam):
    """A Poisson count (touchdowns, interceptions, forced fumbles): small numbers vary a lot."""
    if lam <= 0:
        return 0
    if lam > 30:
        return max(0, round(r.gauss(lam, math.sqrt(lam))))
    k, t, lim = 0, r.random(), math.exp(-lam)
    while t > lim:
        k += 1
        t *= r.random()
    return k


def _stats(r, p, eff, cast, share, gp, ss, gap):
    """One season's box score from his effectiveness, his share of the work and his team."""
    if gp <= 0 or share <= 0:
        return {}
    g = gp * share
    pos = p.position
    pass_rate = STYLES[ss["style"]][0]
    plays = 72.0
    a = lambda k: _a(p, k)                                     # noqa: E731
    noise = lambda: r.gauss(1.0, 0.06)                         # noqa: E731
    n = lambda lam: _count(r, lam)                             # noqa: E731
    st = {}
    if pos == "QB":
        att = g * plays * pass_rate * 0.92 * noise()
        pct = min(0.78, max(0.45, 0.615 + 0.04 * eff + 0.01 * a("short_accuracy") + 0.008 * a("medium_accuracy")))
        ypa = max(4.5, 7.7 + 1.0 * eff + 0.25 * a("deep_accuracy") + 0.15 * a("throw_power"))
        tdr = max(0.01, 0.052 + 0.014 * eff)
        intr = max(0.005, 0.026 - 0.006 * eff - 0.002 * a("decision_making"))
        st["pass_cmp"] = round(att * pct)
        st["pass_att"] = round(att)
        st["pass_yds"] = round(att * ypa)
        st["pass_td"] = n(att * tdr)
        st["pass_int"] = n(att * intr)
        runs = g * max(1.5, 5.0 + 2.5 * a("speed") + (6 if ss["style"] == "Option" else 0))
        st["rush_att"] = round(runs)
        st["rush_yds"] = round(runs * (2.8 + 1.4 * a("speed") + 0.6 * eff))
        st["rush_td"] = n(runs * 0.05)
    elif pos in ("RB", "FB"):
        lead = 0.52 if pos == "RB" else 0.06
        car = g * plays * (1 - pass_rate) * lead * (1.0 + 0.08 * eff) * noise()
        ypc = max(2.5, 5.2 + 0.8 * eff + 0.25 * a("vision") + 0.2 * a("speed"))
        st["rush_att"] = round(car)
        st["rush_yds"] = round(car * ypc)
        st["rush_td"] = n(car * max(0.01, 0.05 + 0.014 * eff))
        rec = g * max(0.3, 1.6 + 0.6 * a("catching") + 0.3 * eff) * (0.5 if pos == "FB" else 1.0)
        st["rec"] = round(rec)
        st["rec_yds"] = round(rec * max(4, 8.5 + 1.2 * eff))
        st["rec_td"] = n(rec * 0.05)
    elif pos in ("WR", "TE"):
        base = 0.24 if pos == "WR" else 0.17
        share_t = max(0.04, base + 0.035 * eff - 0.02 * cast)      # a loaded receiver room spreads the ball
        tgt = g * plays * pass_rate * 0.93 * share_t * noise()
        catch = min(0.82, max(0.45, 0.62 + 0.035 * eff + 0.012 * a("catching")))
        ypr = max(6.0, (13.8 if pos == "WR" else 11.6) + 1.3 * eff + 0.9 * a("speed") + 0.4 * a("deep_route_running"))
        st["tgt"] = round(tgt)
        st["rec"] = round(tgt * catch)
        st["rec_yds"] = round(tgt * catch * ypr)
        st["rec_td"] = n(tgt * catch * max(0.03, 0.095 + 0.02 * eff))
    elif pos in ("OT", "IOL"):
        dropbacks = g * plays * pass_rate
        st["sacks_allowed"] = n(dropbacks * max(0.0005, 0.006 - 0.0035 * eff))
    elif pos in ("DT", "EDGE", "LB"):
        tk, tfl, sk = {"DT": (2.6, 0.55, 0.25), "EDGE": (3.2, 0.95, 0.55), "LB": (6.4, 0.7, 0.2)}[pos]
        rush = a("power_move") * 0.5 + a("finesse_move") * 0.5 if pos != "LB" else a("pursuit")
        st["tkl"] = round(g * max(0.8, tk + 0.6 * eff - (0.6 * cast if pos == "LB" else 0)) * noise())
        st["tfl"] = round(g * max(0.05, tfl + 0.3 * eff + 0.1 * rush) * noise() * 2) / 2
        st["sacks"] = round(g * max(0.0, sk + 0.3 * eff + 0.08 * rush + 0.04 * cast) * noise() * 2) / 2
        st["ff"] = n(g * max(0.0, 0.06 + 0.03 * eff))
        if pos == "LB":
            st["ints"] = n(g * max(0.0, 0.05 + 0.03 * eff + 0.02 * a("zone_coverage")))
            st["pd"] = round(g * max(0.0, 0.25 + 0.12 * eff))
    elif pos in ("CB", "S"):
        # The best cover men are thrown at less: their chances drop as they get better
        seen = max(0.45, 1.0 - 0.12 * max(0.0, gap / EDGE_SCALE - 1.0))
        tk = 3.8 if pos == "CB" else 5.6
        st["tkl"] = round(g * max(1.0, tk + 0.4 * eff) * noise())
        st["ints"] = n(g * seen * max(0.0, 0.17 + 0.08 * eff + 0.03 * a("interception")))
        st["pd"] = round(g * seen * max(0.1, (0.75 if pos == "CB" else 0.45) + 0.3 * eff) * noise())
        st["ff"] = n(g * max(0.0, 0.04 + 0.02 * eff))
    elif pos == "K":
        fga = g * max(0.8, 1.9 + 0.3 * cast) * noise()
        pct = min(0.97, max(0.55, 0.76 + 0.05 * eff + 0.03 * a("kick_accuracy")))
        st["fga"] = round(fga)
        st["fgm"] = round(fga * pct)
        st["fg_long"] = int(min(62, max(30, 47 + 3 * a("kick_power") + 3 * eff + r.gauss(0, 3))))
    elif pos == "P":
        punts = g * max(2.0, 4.2 - 0.5 * cast) * noise()
        st["punts"] = round(punts)
        st["punt_yds"] = round(punts * max(36.0, 42.5 + 1.2 * eff + 1.2 * a("punt_power")))
    return {k: v for k, v in st.items() if v}


# ── Reading production ───────────────────────────────────────────────────────

def per_game(pos, row):
    """What a box score says about one season: a single production number per game (0 if he barely played)."""
    st, gp = row["st"], row["gp"]
    if gp <= 0 or row["role"] == "Redshirt":
        return 0.0
    g = GROUP[pos]
    if g == "pass":
        v = st.get("pass_yds", 0) + 20 * st.get("pass_td", 0) - 45 * st.get("pass_int", 0) \
            + st.get("rush_yds", 0) + 20 * st.get("rush_td", 0)
    elif g == "rush":
        v = st.get("rush_yds", 0) + st.get("rec_yds", 0) + 20 * (st.get("rush_td", 0) + st.get("rec_td", 0))
    elif g == "rec":
        v = st.get("rec_yds", 0) + 20 * st.get("rec_td", 0)
    elif g == "line":
        v = 40 * row["gs"] - 25 * st.get("sacks_allowed", 0)
    elif g == "front":
        v = 0.5 * st.get("tkl", 0) + 2 * st.get("tfl", 0) + 4 * st.get("sacks", 0) + 3 * st.get("ff", 0) \
            + 5 * st.get("ints", 0) + st.get("pd", 0)
    elif g == "back":
        v = 0.4 * st.get("tkl", 0) + 6 * st.get("ints", 0) + 1.5 * st.get("pd", 0) + 3 * st.get("ff", 0)
    elif g == "kick":
        v = 3 * st.get("fgm", 0) - 2 * (st.get("fga", 0) - st.get("fgm", 0))
    else:
        v = st.get("punt_yds", 0) / max(1, st.get("punts", 1)) * gp / 3.0
    return v / gp


def _weights(seasons):
    """Recent seasons count most: the last one half, the one before 30%, the rest share 20%."""
    n = len(seasons)
    if n == 1:
        return [1.0]
    if n == 2:
        return [0.35, 0.65]
    early = 0.2 / (n - 2)
    return [early] * (n - 2) + [0.3, 0.5]


def box_score(p, last_only=False):
    """His production as the box score tells it (per game, recent seasons first)."""
    cc = p.college_career
    if not cc or not cc["seasons"]:
        return 0.0
    rows = cc["seasons"][-1:] if last_only else cc["seasons"]
    w = _weights(rows)
    games = sum(r["gp"] for r in rows if r["role"] != "Redshirt")
    v = sum(wi * per_game(p.position, r) * min(1.0, r["gp"] / 8.0) for wi, r in zip(w, rows))
    return v * min(1.0, games / 20.0) ** 0.3 if not last_only else v


def _level_from(eff, opp, help_):
    x = max(-0.95, min(0.95, (eff - help_) / EFF_TOP))
    return opp + EDGE_SCALE * (1.0 + math.atanh(x) / EFF_BEND)


def reads(p):
    """(level his production says once competition, help and role are taken into account,
        level the box score says read at face value): both on the level scale, None if he barely played."""
    cc = p.college_career
    if not cc:
        return None, None
    rows = cc["seasons"]
    n = len(rows)
    grow = sum(GROWTH) / 2.0
    adj = raw = wt = 0.0
    face_opp = opp_level(58.0)            # a box score read as if every schedule were an average one
    for i, (wi, r) in enumerate(zip(_weights(rows), rows)):
        k = wi * r["_s"] * min(1.0, r["gp"] / 8.0)
        if k <= 0:
            continue
        ahead = grow * (n - 1 - i)
        adj += k * (_level_from(r["_e"], r["_o"], r["_h"]) + ahead)
        raw += k * (_level_from(r["_e"], face_opp, 0.0) + ahead)
        wt += k
    if wt < 0.12:
        return None, None
    return adj / wt, raw / wt


def rank_class(lg, cls):
    """Box-score standing of every prospect against the others at his position (z, last season and career)."""
    by = {}
    for p in cls:
        if p.college_career:
            by.setdefault(p.position, []).append(p)
    for pos, ps in by.items():
        for key, last in (("raw", False), ("raw_last", True)):
            vals = [box_score(p, last) for p in ps]
            m = sum(vals) / len(vals)
            sd = math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals)) or 1.0
            for p, v in zip(ps, vals):
                p.college_career[key] = round(max(-3.0, min(3.0, (v - m) / sd)), 3)
        order = sorted(ps, key=lambda p: -p.college_career["raw"])
        for i, p in enumerate(order):
            p.college_career["pct"] = round(1.0 - i / max(1, len(order) - 1), 3)


def build_class(lg, cls):
    for p in cls:
        build(lg, p)
    rank_class(lg, cls)


def ensure_class(lg):
    """Old saves: a class made before college careers existed gets them now (same as a new one would)."""
    cls = getattr(lg, "draft_class", None) or []
    if cls and any(getattr(p, "college_career", None) is None for p in cls):
        for p in cls:
            if p.college_career is None:
                build(lg, p, keep_school=True)
        rank_class(lg, cls)


def ensure(lg, p):
    """A player from before college careers existed (a new league's veterans, old saves): write one, keeping his
    school, from his earliest recorded ability."""
    if getattr(p, "college_career", None) is not None:
        return p.college_career
    if any(p is x for x in getattr(lg, "draft_class", []) or []):
        ensure_class(lg)
        return p.college_career
    if p.draft and p.draft.get("year"):
        final = p.draft["year"] - 1
    else:
        final = lg.year - max(0, p.years_pro) - (1 if lg.phase in ("regular", "playoffs") else 0)
    age = max(21, min(24, p.age - (lg.year - final) - 1))
    hist = getattr(p, "ca_history", None) or {}
    if hist:                               # his first recorded season, less the growth since he left college
        ca = hist[min(hist)] - min(25, 4 * max(0, min(hist) - final - 1))
    else:
        ca = p.ca - 6 * max(0, min(4, p.years_pro))
    return build(lg, p, final_year=final, age=age, ca=ca, keep_school=True)


# ── What clubs make of it ────────────────────────────────────────────────────

def mix_of(team):
    """How far a club puts production back in context (1) or takes the box score at face value (0)."""
    g = getattr(team, "gm", None)
    if g is not None:
        return 0.25 + 0.65 * g.t("analytics")
    return 0.4 + 0.5 * min(20, getattr(team, "scouting", 10)) / 20.0


def club_read(lg, team, p):
    """The level this club reads from his production (None if there is too little to go on)."""
    adj, raw = reads(p)
    if adj is None:
        return None
    import staff
    k = staff.knowledge(lg, team.abbr, p.id) / 100.0
    r = _rng("read", team.abbr, p.id)
    m = mix_of(team)
    return m * adj + (1 - m) * raw + r.gauss(0, 2.0 + 5.0 * (1.0 - k))


def games_missed(p):
    cc = p.college_career
    return sum(g for _y, _n, g in cc["injuries"]) if cc else 0


def board_shift(lg, team, p, est_ca):
    """CA points a club moves its film estimate by after reading his college career (and his injuries)."""
    cc = getattr(p, "college_career", None)
    if not cc:
        return 0.0
    lvl = club_read(lg, team, p)
    d = 0.0
    if lvl is not None:
        g = getattr(team, "gm", None)
        a = g.t("analytics") if g is not None else 0.5
        w = (BOARD_WEIGHT[0] + BOARD_WEIGHT[1] * a) * INFORMATIVE.get(p.position, 0.5)
        d = max(-BOARD_MAX, min(BOARD_MAX, w * (from_level(p, lvl) - est_ca)))
    return d - min(4.0, INJURY_DOCK * games_missed(p))


def media_points(p):
    """What a standout box score is worth on the media's big board."""
    cc = getattr(p, "college_career", None)
    if not cc or "raw" not in cc:
        return 0.0
    return MEDIA_WEIGHT * INFORMATIVE.get(p.position, 0.5) * max(-2.0, min(2.0, cc["raw"]))


def honour_score(p, r):
    """Who wins college awards: the best final seasons on paper (quarterbacks and runners most)."""
    cc = getattr(p, "college_career", None)
    z = cc.get("raw_last", 0.0) if cc else 0.0
    return math.exp(1.2 * z + r.gauss(0, 0.35))


# ── What the user is shown ───────────────────────────────────────────────────

def shown_seasons(lg, p):
    """His college seasons as far as they have been played: a prospect's last season fills in week by week."""
    cc = ensure(lg, p)
    rows = cc["seasons"]
    if not rows or rows[-1]["y"] != lg.year or lg.phase != "regular" or p.team:
        return rows
    frac = min(1.0, max(0.0, lg.week / 14.0))
    last = dict(rows[-1])
    last["gp"] = int(round(last["gp"] * frac))
    last["gs"] = int(round(last["gs"] * frac))
    last["st"] = {k: (v if k == "fg_long" else round(v * frac * 2) / 2 if isinstance(v, float) else round(v * frac))
                  for k, v in last["st"].items()}
    wl = last["w"] + last["l"]
    played = int(round(wl * frac))
    last["w"] = int(round(last["w"] * frac))
    last["l"] = played - last["w"]
    last["post"] = ""
    last["rank"] = 0
    last["live"] = True
    return rows[:-1] + ([last] if frac > 0 else [])


def season_done(lg, p):
    """Has his last college season ended (awards are out)?"""
    return not (lg.phase == "regular" and not p.team and p.college_career
                and p.college_career["seasons"][-1]["y"] == lg.year and lg.week < 14)


GRADE_WORDS = [(0.95, "Dominant"), (0.8, "Big"), (0.5, "Solid"), (0.2, "Modest"), (0.0, "Little")]


def production_word(p):
    """Box-score standing in his class at his position."""
    cc = getattr(p, "college_career", None)
    if not cc or "pct" not in cc:
        return None
    return next(w for cut, w in GRADE_WORDS if cc["pct"] >= cut)


def context_read(lg, team, p, est_ca):
    """(word, difference in CA) of what this club's read of his production in context says against its film
    estimate: 'Better than film', 'Matches film', 'Worse than film', or None."""
    lvl = club_read(lg, team, p)
    if lvl is None:
        return None, 0.0
    d = from_level(p, lvl) - est_ca
    sd = OVR_ANCHORS[p.position][1]
    if d > 0.8 * sd:
        return "Better than film", d
    if d < -0.8 * sd:
        return "Worse than film", d
    return "Matches film", d


def totals(rows):
    out = {"gp": 0, "gs": 0}
    for r in rows:
        out["gp"] += r["gp"]
        out["gs"] += r["gs"]
        for k, v in r["st"].items():
            out[k] = max(out.get(k, 0), v) if k == "fg_long" else out.get(k, 0) + v
    return out


def line(pos, st, short=False):
    """A season's box score in a few words (short: for a table cell)."""
    g = GROUP[pos]
    if short:
        return _short(g, st)
    f = lambda v: f"{v:,.0f}"                                      # noqa: E731
    h = lambda v: f"{v:g}"                                         # noqa: E731
    if g == "pass":
        att = st.get("pass_att", 0)
        pct = f"{100 * st.get('pass_cmp', 0) / att:.0f}%, " if att and not short else ""
        out = f"{pct}{f(st.get('pass_yds', 0))} yds, {st.get('pass_td', 0)} TD, {st.get('pass_int', 0)} INT"
        if st.get("rush_yds", 0) >= 300 and not short:
            out += f"; {f(st['rush_yds'])} rush yds"
        return out
    if g == "rush":
        out = f"{f(st.get('rush_yds', 0))} rush yds, {st.get('rush_td', 0) + st.get('rec_td', 0)} TD"
        return out + ("" if short else f"; {st.get('rec', 0)} catches")
    if g == "rec":
        return f"{st.get('rec', 0)} catches, {f(st.get('rec_yds', 0))} yds, {st.get('rec_td', 0)} TD"
    if g == "line":
        return _n(st.get("sacks_allowed", 0), "sack") + " allowed"
    if g == "front":
        out = f"{st.get('tkl', 0)} tackles, {h(st.get('tfl', 0))} TFL, {_n(st.get('sacks', 0), 'sack')}"
        return out if short or not st.get("ints") else out + f", {st['ints']} INT"
    if g == "back":
        return f"{st.get('ints', 0)} INT, {st.get('pd', 0)} passes defended, {st.get('tkl', 0)} tackles"
    if g == "kick":
        return f"{st.get('fgm', 0)} of {st.get('fga', 0)} field goals, long {st.get('fg_long', 0)}"
    punts = st.get("punts", 0)
    return f"{punts} punts, {st.get('punt_yds', 0) / punts:.1f} avg" if punts else "no punts"


def _short(g, st):
    f = lambda v: f"{v:,.0f}"                                      # noqa: E731
    get = st.get
    if g == "pass":
        return f"{f(get('pass_yds', 0))} yds  {get('pass_td', 0)} TD  {get('pass_int', 0)} INT"
    if g == "rush":
        return f"{f(get('rush_yds', 0))} yds  {get('rush_td', 0) + get('rec_td', 0)} TD"
    if g == "rec":
        return f"{get('rec', 0)} rec  {f(get('rec_yds', 0))} yds  {get('rec_td', 0)} TD"
    if g == "line":
        return _n(get("sacks_allowed", 0), "sack") + " allowed"
    if g == "front":
        out = f"{get('tkl', 0)} tkl  {get('tfl', 0):g} TFL  {get('sacks', 0):g} sk"
        return out + (f"  {get('ints')} INT" if get("ints") else "")
    if g == "back":
        return f"{get('ints', 0)} INT  {get('pd', 0)} PD  {get('tkl', 0)} tkl"
    if g == "kick":
        return f"{get('fgm', 0)}/{get('fga', 0)} FG"
    punts = get("punts", 0)
    return f"{punts} punts  {get('punt_yds', 0) / punts:.1f}" if punts else "no punts"


def _n(v, word):
    return f"{v:g} {word}" + ("" if v == 1 else "s")


def record(row):
    return f"{row['w']}-{row['l']}"


def notes(lg, p):
    """What anyone can see around his numbers: competition, help, role, system, injuries, moves."""
    cc = ensure(lg, p)
    rows = [r for r in cc["seasons"] if r["role"] != "Redshirt"]
    if not rows:
        return []
    out = []
    g = GROUP[p.position]
    played = [r for r in rows if r["_s"] >= 0.35] or rows
    last = cc["seasons"][-1]
    conf = last["conf"]
    level = CONFERENCES[conf]
    raw = cc.get("pct", 0.5)
    sos = sum(r["sos"] for r in played) / len(played)
    if not level[1]:
        out.append(f"Played at the FCS level ({conf})" + (": big numbers against weak competition" if raw >= 0.6 else ""))
    elif level[0] < 55 and raw >= 0.6:
        out.append(f"Big numbers in the {conf}, against a weaker schedule than the big conferences")
    elif sos <= 15:
        out.append(f"Did it against some of the toughest schedules in the country ({conf})")
    help_ = sum(r["_h"] for r in played) / len(played)
    unit = {"pass": "his line and receivers", "rush": "his offensive line", "rec": "his quarterback",
            "front": "the defense around him", "back": "the defense around him"}.get(g)
    if unit and help_ / HELP.get(g, 0.1) >= 1.1:
        out.append(f"Had a lot of help: one of the best supporting casts in the country ({unit})")
    elif unit and help_ / HELP.get(g, 0.1) <= -0.8:
        out.append(f"Did it with little help from {unit}")
    styles = [r["style"] for r in played[-2:]]
    if g in ("pass", "rec") and styles.count("Air raid") == len(styles):
        out.append("Air raid offense: plenty of throws padded the passing numbers")
    elif g in ("pass", "rec") and styles.count("Option") == len(styles):
        out.append("Option offense: few throws, so the passing numbers undersell him")
    elif g == "rush" and styles.count("Air raid") == len(styles):
        out.append("Pass-first offense: fewer carries than he could have had")
    starts = [r for r in rows if r["role"] == "Starter"]
    if len(starts) == len(cc["seasons"]) and len(starts) >= 3:
        out.append(f"Started all {len(starts)} seasons")
    elif rows[0]["role"] == "Starter" and rows[0]["y"] == cc["seasons"][0]["y"] and len(rows) >= 3:
        out.append("Started as a freshman")
    elif len(starts) == 1 and starts[0] is rows[-1]:
        out.append("Started only his final season (one year of production)")
    elif not starts:
        out.append("Never a regular starter in college")
    if g == "back" and cc.get("pct", 1) < 0.5:
        adj, _raw = reads(p)
        if adj is not None and adj >= to_level(p, OVR_ANCHORS[p.position][0]) - 14:
            out.append("Quarterbacks threw away from him, so few chances at the ball")
    for r in cc["seasons"]:
        if r.get("from"):
            out.append(f"Transferred from {r['from']} before {r['y']}")
    missed = games_missed(p)
    big = [f"{n.lower()} ({y})" for y, n, gm in cc["injuries"] if gm >= 5]
    if missed >= 8 or big:
        out.append(f"Missed {missed} games with injuries" + (f", including a {big[0]}" if big else ""))
    elif not cc["injuries"] and len(rows) >= 3:
        out.append("Never missed a game")
    champs = [r for r in cc["seasons"] if "national champions" in r["post"].lower()]
    if champs:
        fcs_ = "FCS national champions" in champs[0]["post"]
        out.append(f"{'FCS national' if fcs_ else 'National'} champion ({', '.join(str(r['y']) for r in champs)})")
    return out
