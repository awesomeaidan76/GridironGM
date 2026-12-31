"""
player_usage.py — the usage explorer: how a player is used, play by play, and whether it suits him.

No UI code. The match engine writes one line per scrimmage play into GameResult.usage (the tuple
laid out in FIELDS) and counts, per game, where each receiver, tight end and back lined up and
whether he ran a route (GameResult.usage_snaps). Everything here reads those lines back:

  plays_for(lg, p)            his plays this season, by role (passing, rushing, receiving, coverage, pass rush)
  totals(role, lines)         counts for a group of plays (attempts, yards, success, EPA...)
  splits(role, lines, dim)    the same counts split one way (down and distance, alignment, coverage...)
  baseline(lg, pos, role)     the same for every player at his position, as the yardstick
  by_game(...)                one row per game, and consistency() over them
  staff_read(...)             the staff's plain-words read: underused, misused or underperforming

The lines take no random numbers and nothing in the simulation reads them, so they never change a result.
"""
import statistics
from collections import Counter

import playbook as pb

# ── The play line the engine writes (GameResult.usage) ─────────────────────────
FIELDS = ("pbp",      # index of the play's text in GameResult.plays (-1 if none)
          "code",     # P pass thrown to a target, A pass with no target (throwaway), S sack, X scramble, R run
          "down", "togo", "yl",       # before the snap; yl = yards from the offense's own goal line
          "q", "diff",                # quarter, offense score minus defense score
          "pers", "form", "call",     # personnel ("11"), formation name, pass concept or run concept
          "pa", "cov", "blitz",       # play action, coverage called, five or more rushers
          "qb", "press",              # passer id, whether he was pressured
          "tgt", "slot", "route",     # target id, the target's (or ball carrier's) formation slot, his route
          "air", "comp", "yds", "td", "to", "first", "epa",
          "carrier",                  # ball carrier id on runs and scrambles
          "dfnd",                     # the defender in coverage on the target
          "rusher",                   # the pass rusher who got home (pressure or sack)
          "helper",                   # who shared the sack with him
          "off")                      # the offense's abbreviation
(PBP, CODE, DOWN, TOGO, YL, Q, DIFF, PERS, FORM, CALL, PA, COV, BLITZ, QB, PRESS, TGT, SLOT, ROUTE, AIR, COMP,
 YDS, TD, TO, FIRST, EPA, CARRIER, DFND, RUSHER, HELPER, OFF) = range(len(FIELDS))

# ── Where a player lines up ────────────────────────────────────────────────────
ALIGNMENTS = ("Wide", "Slot", "Inline", "Backfield")
ROUTE_KEYS = {a: "r|" + a for a in ALIGNMENTS}       # usage_snaps key: routes run from there
_SLOT_DEFAULT = {"X": "Wide", "Z": "Wide", "SL": "Slot", "SL2": "Slot", "TE": "Inline", "TE2": "Inline",
                 "TE3": "Inline", "RB": "Backfield", "FB": "Backfield"}


def alignment(form, slot):
    """Wide, Slot, Inline (next to the line, tight or on a wing) or Backfield, from where the formation puts him."""
    spot = pb.FORMATIONS.get(form, {}).get("slots", {}).get(slot)
    if spot is None:
        return _SLOT_DEFAULT.get(slot, "Wide")
    x, y = spot
    if y <= -3:
        return "Backfield"
    if abs(x) >= 17:
        return "Wide"
    if abs(x) > 8:
        return "Slot"
    return "Inline"


def qb_spot(form):
    depth = pb.FORMATIONS.get(form, {}).get("qb", -1)
    return "Shotgun" if depth <= -5 else "Pistol" if depth <= -4 else "Under center"


# ── Roles ──────────────────────────────────────────────────────────────────────
ROLE_NAMES = {"pass": "Passing", "rush": "Rushing", "recv": "Receiving", "cover": "Coverage", "prush": "Pass rush"}
ROLE_UNIT = {"pass": "dropbacks", "rush": "carries", "recv": "targets", "cover": "targets", "prush": "wins"}
POSITION_ROLES = {"QB": ("pass", "rush"), "RB": ("rush", "recv"), "FB": ("rush", "recv"), "WR": ("recv", "rush"),
                  "TE": ("recv", "rush"), "CB": ("cover",), "S": ("cover", "prush"), "LB": ("cover", "prush"),
                  "EDGE": ("prush", "cover"), "DT": ("prush",)}


_ROLE_FIELDS = {"pass": (QB,), "rush": (CARRIER,), "recv": (TGT,), "cover": (DFND,), "prush": (RUSHER, HELPER)}


def players_in(role, line):
    """The ids of the players who filled a role on a play (two only when a sack was shared)."""
    return [line[f] for f in _ROLE_FIELDS[role] if line[f] is not None]


# ── Splits ─────────────────────────────────────────────────────────────────────

def _down_dist(line):
    d, t = line[DOWN], line[TOGO]
    if d == 1:
        return "1st down"
    if d == 4:
        return "4th down"
    n = "2nd" if d == 2 else "3rd"
    return f"{n} & short (1-3)" if t <= 3 else f"{n} & medium (4-6)" if t <= 6 else f"{n} & long (7+)"


def _zone(line):
    yl = line[YL]
    return ("Backed up (own 1-19)" if yl < 20 else "Own 20-49" if yl < 50 else "Their 49-21" if yl < 80
            else "Red zone (20-11)" if yl < 90 else "Inside the 10")


def _depth(line):
    a = line[AIR]
    if a is None:
        return None
    return "Behind the line" if a <= 0 else "Short (1-9)" if a < 10 else "Intermediate (10-19)" if a < 20 \
        else "Deep (20+)"


def _score(line):
    d = line[DIFF]
    return "Ahead by 9+" if d >= 9 else "Behind by 9+" if d <= -9 else "Within 8"


def _personnel(line):
    p = line[PERS]
    if not p:
        return None
    rb, te = int(p[0]), int(p[1])
    return f"{p} ({rb} RB, {te} TE, {max(0, 5 - rb - te)} WR)"


def _align(line):
    return alignment(line[FORM], line[SLOT]) if line[SLOT] else None


# key, name, how a line is labelled, roles it applies to, label order (others by volume)
DIMENSIONS = [
    ("dd", "Down and distance", _down_dist, ("pass", "rush", "recv", "cover", "prush"),
     ["1st down", "2nd & short (1-3)", "2nd & medium (4-6)", "2nd & long (7+)", "3rd & short (1-3)",
      "3rd & medium (4-6)", "3rd & long (7+)", "4th down"]),
    ("zone", "Field zone", _zone, ("pass", "rush", "recv", "cover", "prush"),
     ["Backed up (own 1-19)", "Own 20-49", "Their 49-21", "Red zone (20-11)", "Inside the 10"]),
    ("align", "Alignment", _align, ("recv",), list(ALIGNMENTS)),
    ("depth", "Target depth", _depth, ("pass", "recv", "cover"),
     ["Behind the line", "Short (1-9)", "Intermediate (10-19)", "Deep (20+)"]),
    ("route", "Route", lambda ln: ln[ROUTE], ("recv", "cover"), None),
    ("pers", "Personnel", _personnel, ("pass", "rush", "recv", "cover", "prush"), None),
    ("spot", "Formation", lambda ln: qb_spot(ln[FORM]) if ln[FORM] else None, ("pass", "rush", "recv"),
     ["Shotgun", "Pistol", "Under center"]),
    ("form", "Exact look", lambda ln: ln[FORM], ("pass", "rush", "recv"), None),
    ("call", "Play call", lambda ln: ln[CALL], ("pass", "rush", "recv"), None),
    ("cov", "Coverage", lambda ln: ln[COV], ("pass", "rush", "recv", "cover"), None),
    ("blitz", "Blitz", lambda ln: "Blitz (5+ rushers)" if ln[BLITZ] else "Standard rush",
     ("pass", "recv", "cover", "prush"), ["Standard rush", "Blitz (5+ rushers)"]),
    ("pocket", "Pocket", lambda ln: "Pressured" if ln[PRESS] else "Clean", ("pass",), ["Clean", "Pressured"]),
    ("pa", "Play action", lambda ln: "Play action" if ln[PA] else "No play action", ("pass", "recv"),
     ["No play action", "Play action"]),
    ("score", "Score", _score, ("pass", "rush", "recv", "cover", "prush"),
     ["Ahead by 9+", "Within 8", "Behind by 9+"]),
    ("q", "Quarter", lambda ln: f"Q{ln[Q]}" if ln[Q] <= 4 else "OT", ("pass", "rush", "recv", "cover", "prush"),
     ["Q1", "Q2", "Q3", "Q4", "OT"]),
]
DIM_BY_KEY = {d[0]: d for d in DIMENSIONS}


def dimensions_for(role):
    return [(k, name) for k, name, _fn, roles, _o in DIMENSIONS if role in roles]


def label_of(dim, line):
    return DIM_BY_KEY[dim][2](line)


# ── Collecting the season's lines ──────────────────────────────────────────────

def season_games(lg):
    """[(week label, GameResult)] for this season's games so far, regular season then playoffs."""
    out = []
    for w in sorted(getattr(lg, "results", {}) or {}):
        for res in lg.results[w]:
            out.append((f"Wk {res.week}", res))
    for name, games in (getattr(lg, "playoff_results", {}) or {}).items():
        for res in games:
            out.append((res.playoff or name, res))
    return out


def plays_for(lg, p):
    """
    His season: {"games": [game dict], "roles": {role: [(game index, line)]}}. A game dict has the week,
    the opponent, home, result, his team, his alignment/route counts and his team's targets and runs with their EPA.
    """
    games, roles = [], {r: [] for r in ROLE_NAMES}
    for wk, res in season_games(lg):
        meta = res.player_meta.get(p.id)
        if meta is None:
            continue
        team = meta[2]
        if team not in (res.home, res.away):
            continue
        lines = getattr(res, "usage", ()) or ()
        if not lines and not res.player_stats.get(p.id):
            continue
        opp = res.away if team == res.home else res.home
        mine, theirs = res.score_of(team), res.score_of(opp)
        outcome = "W" if mine > theirs else "L" if mine < theirs else "T"
        g = {"wk": wk, "opp": opp, "home": team == res.home, "result": f"{outcome} {mine}-{theirs}",
             "team": team, "res": res, "snaps": (getattr(res, "usage_snaps", {}) or {}).get(p.id, Counter()),
             "line": res.player_stats.get(p.id, Counter()), "team_tgt": 0, "team_runs": 0, "tgt_epa": 0.0, "run_epa": 0.0}
        gi = len(games)
        games.append(g)
        for ln in lines:
            if ln[OFF] == team:
                if ln[CODE] == "P":
                    g["team_tgt"] += 1
                    g["tgt_epa"] += ln[EPA]
                elif ln[CODE] == "R":
                    g["team_runs"] += 1
                    g["run_epa"] += ln[EPA]
            for role in roles:
                if p.id in players_in(role, ln):
                    roles[role].append((gi, ln))
    return {"games": games, "roles": roles}


def roles_for(p, season):
    """The roles worth showing for him: his position's, then any other he has plays in."""
    base = list(POSITION_ROLES.get(p.position, ()))
    have = [r for r in base if season["roles"][r]]
    extra = [r for r in ROLE_NAMES if r not in base and len(season["roles"][r]) >= 5]
    return (have or base[:1]) + extra


# ── Counting ───────────────────────────────────────────────────────────────────

def add(c, role, ln):
    """Add one play to a Counter of totals for a role."""
    c["n"] += 1
    epa = ln[EPA]
    c["epa"] += epa
    c["epa2"] += epa * epa
    if epa > 0:
        c["succ"] += 1
    if ln[FIRST]:
        c["first"] += 1
    code = ln[CODE]
    if ln[TD] and not (role == "pass" and code == "X"):       # a scramble's touchdown is a rushing one
        c["td"] += 1
    if role in ("pass", "recv", "cover"):
        if code == "P":
            c["att"] += 1
            c["thrown"] += 1
            c["air"] += ln[AIR] or 0
            if ln[COMP]:
                c["cmp"] += 1
                c["yds"] += ln[YDS]
                c["yac"] += ln[YDS] - (ln[AIR] or 0)
            if ln[TO] == "I":
                c["int"] += 1
        elif code == "A":
            c["att"] += 1
        elif code == "S":
            c["sk"] += 1
        elif code == "X":
            c["scr"] += 1
        if ln[PRESS]:
            c["press"] += 1
    elif role == "rush":
        c["yds"] += ln[YDS]
        if ln[YDS] <= 0:
            c["stuff"] += 1
        if ln[YDS] >= 10:
            c["expl"] += 1
        if ln[TO]:
            c["fum"] += 1
    else:                                   # pass rush: a pressure or a sack
        if code == "S":
            c["sk"] += 0.5 if ln[HELPER] is not None else 1


def totals(role, lines):
    c = Counter()
    for item in lines:
        add(c, role, item[1] if isinstance(item, tuple) and len(item) == 2 else item)
    return c


def _div(a, b):
    return a / b if b else 0.0


def efficiency(c):
    """EPA a play: the one yardstick every role shares (for coverage it is what he allowed)."""
    return _div(c["epa"], c["n"])


def success(c):
    return _div(c["succ"], c["n"]) * 100.0


# What each role shows for a group of plays: (column, value, sort key)
def stat_columns(role):
    if role == "pass":
        return ["DB", "Cmp%", "Yds", "Y/A", "TD", "Int", "Sk", "aDOT", "1st"]
    if role == "recv":
        return ["Tgt", "Rec", "Catch%", "Yds", "Y/Tgt", "YAC/Rec", "TD", "aDOT", "1st"]
    if role == "rush":
        return ["Att", "Yds", "YPC", "TD", "1st", "Stuff%", "10+"]
    if role == "cover":
        return ["Tgt", "Cmp", "Yds", "Y/Tgt", "TD", "Int"]
    return ["Wins", "Sacks"]


def stat_values(role, c):
    att = c["att"]
    if role == "pass":
        return [c["n"], f"{_div(c['cmp'], att) * 100:.1f}", c["yds"], f"{_div(c['yds'], att):.1f}", c["td"], c["int"],
                c["sk"], f"{_div(c['air'], c['thrown']):.1f}", c["first"]]
    if role == "recv":
        return [c["n"], c["cmp"], f"{_div(c['cmp'], att) * 100:.0f}", c["yds"], f"{_div(c['yds'], att):.1f}",
                f"{_div(c['yac'], c['cmp']):.1f}", c["td"], f"{_div(c['air'], att):.1f}", c["first"]]
    if role == "rush":
        return [c["n"], c["yds"], f"{_div(c['yds'], c['n']):.1f}", c["td"], c["first"],
                f"{_div(c['stuff'], c['n']) * 100:.0f}", c["expl"]]
    if role == "cover":
        return [c["n"], c["cmp"], c["yds"], f"{_div(c['yds'], att):.1f}", c["td"], c["int"]]
    return [c["n"], f"{c['sk']:g}"]


def splits(role, lines, dim, base=None):
    """[(label, his totals, league totals for the label or None)] in the dimension's order."""
    fn, order = DIM_BY_KEY[dim][2], DIM_BY_KEY[dim][4]
    groups = {}
    for item in lines:
        ln = item[1]
        lab = fn(ln)
        if lab is None:
            continue
        add(groups.setdefault(lab, Counter()), role, ln)
    labels = list(groups)
    if order:
        labels.sort(key=lambda x: order.index(x) if x in order else len(order))
    else:
        labels.sort(key=lambda x: -groups[x]["n"])
    bdim = (base or {}).get("dims", {}).get(dim, {})
    return [(lab, groups[lab], bdim.get(lab)) for lab in labels]


def matching(lines, dim, label):
    """The plays of a group that carry one label (the film room's filter)."""
    if dim is None or label is None:
        return list(lines)
    fn = DIM_BY_KEY[dim][2]
    return [item for item in lines if fn(item[1]) == label]


# ── The league yardstick ───────────────────────────────────────────────────────
_CACHE = {}


def baseline(lg, pos, role):
    """
    Every player at this position this season, pooled: overall totals, totals by split, and for
    receivers routes and snaps by alignment. Cached until another game is played.
    """
    games = season_games(lg)
    key = (id(lg), lg.year, len(games), pos, role)
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    dims = [d for d in DIMENSIONS if role in d[3]]
    out = {"all": Counter(), "dims": {d[0]: {} for d in dims}, "snaps": Counter(), "games": 0,
           "league": Counter()}                    # league: the role's plays by players at any position
    gp = Counter()
    for _wk, res in games:
        meta = res.player_meta
        for ln in getattr(res, "usage", ()) or ():
            for pid in players_in(role, ln):
                out["league"]["n"] += 1
                out["league"]["epa"] += ln[EPA]
                m = meta.get(pid)
                if m is None or m[1] != pos:
                    continue
                add(out["all"], role, ln)
                for k, _n, fn, _r, _o in dims:
                    lab = fn(ln)
                    if lab is not None:
                        add(out["dims"][k].setdefault(lab, Counter()), role, ln)
        for pid, c in (getattr(res, "usage_snaps", {}) or {}).items():
            m = meta.get(pid)
            if m is not None and m[1] == pos:
                out["snaps"].update(c)
        for pid, line in res.player_stats.items():
            m = meta.get(pid)
            if m is not None and m[1] == pos and line["gp"]:
                gp[pid] += 1
    out["games"] = sum(gp.values()) or 1           # games played by players at the position
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[key] = out
    return out


def share(c, total):
    return _div(c["n"], total["n"]) * 100.0


# ── Game by game ───────────────────────────────────────────────────────────────

def by_game(season, role):
    """One row per game he dressed for: (game dict, his totals in this role, his alignment/route counts)."""
    per = {}
    for gi, ln in season["roles"][role]:
        add(per.setdefault(gi, Counter()), role, ln)
    return [(g, per.get(gi, Counter()), g["snaps"]) for gi, g in enumerate(season["games"])]


def production(role, c, line=None):
    """The one number a game is judged by: yards for runners and receivers (scrimmage yards when there
    is a stat line), EPA a dropback for passers, yards allowed for cover men, wins for rushers."""
    if role == "pass":
        return round(efficiency(c), 2)
    if role in ("rush", "recv") and line is not None:
        return line["rush_yds"] + line["rec_yds"]
    if role == "prush":
        return c["n"]
    return c["yds"]


def consistency(values):
    """(word, mean, spread, floor, ceiling) of a list of game numbers, or None with fewer than three."""
    if len(values) < 3:
        return None
    mean = statistics.fmean(values)
    sd = statistics.pstdev(values)
    vs = sorted(values)
    q = statistics.quantiles(vs, n=4) if len(vs) >= 4 else [vs[0], vs[len(vs) // 2], vs[-1]]
    floor_, ceil_ = q[0], q[-1]
    cv = sd / abs(mean) if abs(mean) > 1e-9 else 9.0
    word = "Very steady" if cv < 0.35 else "Steady" if cv < 0.55 else "Streaky" if cv < 0.85 else "Boom or bust"
    return word, mean, sd, floor_, ceil_


# ── The staff's read ───────────────────────────────────────────────────────────
LEAD_BACK_SHARE = 0.5   # a lead back's usual share of his team's runs
SHRINK = 20          # plays of league average mixed into a split before it is believed
MIN_READ = {"pass": 60, "recv": 30, "rush": 30, "cover": 15, "prush": 8}
# The splits a staff can change (where he lines up, how deep, which personnel, which downs): coverage,
# score and quarter are left out because the opponent and the game decide them, not his coaches.
READ_DIMS = {"recv": ("align", "depth", "pa", "spot", "pers", "dd", "zone"),
             "rush": ("spot", "pers", "dd", "zone"),
             "pass": ("depth", "pa", "spot", "pers"),
             "cover": ("depth", "route", "dd", "zone"),
             "prush": ()}
_ZONE_WORDS = {"Backed up (own 1-19)": "backed up inside his own 20", "Own 20-49": "in his own half",
               "Their 49-21": "between their 49 and 21", "Red zone (20-11)": "in the red zone (20 to 11)",
               "Inside the 10": "inside the 10"}


def where(dim, label):
    """A split in words: 'in the slot', 'on deep throws (20+)', 'on 3rd & long (7+)'."""
    if dim == "align":
        return {"Wide": "lined up wide", "Slot": "in the slot", "Inline": "lined up inline",
                "Backfield": "out of the backfield"}.get(label, label)
    if dim == "depth":
        return {"Behind the line": "on throws behind the line", "Short (1-9)": "on short throws (1-9 yards)",
                "Intermediate (10-19)": "on intermediate throws (10-19)", "Deep (20+)": "on deep throws (20+)"}[label]
    if dim == "pa":
        return "on play action" if label == "Play action" else "without play action"
    if dim == "spot":
        return {"Shotgun": "from the shotgun", "Pistol": "from the pistol"}.get(label, "with the QB under center")
    if dim == "pers":
        return f"in {label[:2]} personnel"
    if dim == "zone":
        return _ZONE_WORDS.get(label, label)
    if dim == "route":
        return f"on {label} routes"
    if dim == "cov":
        return f"against {label}"
    if dim == "blitz":
        return "against the blitz" if label.startswith("Blitz") else "against a standard rush"
    if dim == "pocket":
        return "under pressure" if label == "Pressured" else "from a clean pocket"
    if dim == "call":
        return f"on {label} calls"
    return f"on {label}"


# The skills behind each target depth, for checking his ratings against where the ball goes
DEPTH_SKILLS = {"recv": {"Short (1-9)": ("short_route_running", "catch_in_traffic"),
                         "Intermediate (10-19)": ("medium_route_running", "separation"),
                         "Deep (20+)": ("deep_route_running", "speed")},
                "pass": {"Short (1-9)": ("short_accuracy",), "Intermediate (10-19)": ("medium_accuracy",),
                         "Deep (20+)": ("deep_accuracy", "throw_power")}}
SKILL_EDGE = 5        # points better at one depth than at his others (against his position) to call it a strength
SURE = 1.6            # standard errors a split must be from the position's average before the staff mention it


def _z(c, b):
    """How many standard errors his EPA a play in a split is from the position's."""
    sd = max(0.3, (_div(b["epa2"], b["n"]) - efficiency(b) ** 2)) ** 0.5
    return (efficiency(c) - efficiency(b)) / (sd / c["n"] ** 0.5) if c["n"] else 0.0


def skill_strength(p, peers, role):
    """(depth, points) where his ratings stand out most against his position and his other depths, or None."""
    table = DEPTH_SKILLS.get(role)
    if not table or len(peers) < 10:
        return None
    rel = {}
    for depth, keys in table.items():
        def level(q):
            return sum(q.attrs[k] for k in keys) / len(keys)
        rel[depth] = level(p) - statistics.fmean(level(q) for q in peers)
    best = max(rel, key=rel.get)
    others = [v for k, v in rel.items() if k != best]
    lead = rel[best] - sum(others) / len(others)
    return (best, lead) if lead >= SKILL_EDGE and rel[best] > 0 else None


def _shrunk(c, base_eff):
    return (c["epa"] + SHRINK * base_eff) / (c["n"] + SHRINK)


def staff_read(season, role, base, p, ovr, peers=()):
    """
    (verdict, [sentences]) in plain words. It weighs how productive he is a play against his position, how
    much the offense goes to him, where his plays come from against where he does well (by results, and by his
    ratings at each depth), whether the players around him struggle too, and what his overall says to expect.
    `ovr` is the overall the user sees; `peers` are the league's players at his position. A staff opinion from
    this season's tape, not a fact.
    """
    pos = p.position
    lines = season["roles"][role]
    me = totals(role, lines)
    unit = ROLE_UNIT[role]
    if me["n"] < MIN_READ[role]:
        return "Not enough tape", [f"{me['n']} {unit} so far: the staff want at least {MIN_READ[role]} before "
                                   f"they judge how he is being used."]
    cover = role == "cover"
    sign = -1.0 if cover else 1.0                 # a cover man is better when he allows less
    b_all = base["all"]
    b_eff = efficiency(b_all)
    eff = _shrunk(me, b_eff)
    edge = sign * (eff - b_eff)
    out = []
    word = {"pass": "a dropback", "recv": "a target", "rush": "a carry", "cover": "a target", "prush": "a win"}[role]
    if role == "prush":
        games = max(1, sum(1 for g in season["games"] if g["line"]["gp"]))
        b_rate = _div(b_all["n"], base["games"])
        out.append(f"{me['n']} pressures ({me['sk']:g} of them sacks), {me['n'] / games:.1f} a game; "
                   f"a typical {pos} gets {b_rate:.1f}.")
        ratio = _div(me["n"] / games, b_rate)
        verdict = "Disruptive" if ratio >= 1.6 else "Quiet" if ratio <= 0.6 else "About average"
        return verdict, out
    if cover:
        out.append(f"Allows {efficiency(me):+.2f} EPA a target on {me['n']} targets; a typical {pos} allows "
                   f"{b_eff:+.2f} (lower is better).")
    else:
        out.append(f"{efficiency(me):+.2f} EPA {word} on {me['n']} {unit}; a typical {pos} gets {b_eff:+.2f}.")
    # Volume: how much the offense leans on him
    vol = None
    games = [g for g in season["games"] if g["line"]["gp"] or g["snaps"]]
    ng = max(1, len(games))
    if role == "recv":
        routes = sum(g["snaps"]["r"] for g in games)
        b_routes = base["snaps"]["r"]
        if routes >= 40 and b_routes:
            tprr, b_tprr = _div(me["n"], routes), _div(b_all["n"], b_routes)
            vol = _div(tprr, b_tprr)
            team = sum(g["team_tgt"] for g in games)
            out.append(f"Targeted on {tprr * 100:.0f}% of his {routes} routes ({b_tprr * 100:.0f}% for a typical "
                       f"{pos}), {_div(me['n'], team) * 100:.0f}% of his team's targets when he plays.")
    elif role == "rush":
        team = sum(g["team_runs"] for g in games)
        if team:
            out.append(f"{me['n'] / ng:.1f} carries a game, {_div(me['n'], team) * 100:.0f}% of his team's runs "
                       f"when he plays.")
            if pos == "RB":
                vol = _div(me["n"], team) / LEAD_BACK_SHARE
    # Where he is at his best, and where he gets the ball most but struggles
    good, bad = [], []
    for dim in READ_DIMS[role]:
        for lab, c, b in splits(role, lines, dim, base):
            if b is None or c["n"] < 12 or not b["n"]:
                continue
            lab_eff = _shrunk(c, efficiency(b))
            mine, theirs = share(c, me), share(b, b_all)
            gap = sign * (lab_eff - efficiency(b))
            if sign * _z(c, b) * (1 if gap > 0 else -1) < SURE:
                continue
            if not cover and gap >= 0.12 and sign * (lab_eff - eff) >= 0.08 and mine < theirs * 0.8:
                good.append((gap * (theirs - mine), dim, lab, c, mine, theirs, lab_eff))
            elif gap <= -0.12 and sign * (lab_eff - eff) <= -0.08 and mine > theirs * 1.2 and mine >= 15:
                bad.append((-gap * (mine - theirs), dim, lab, c, mine, theirs, lab_eff))
    good.sort(key=lambda x: x[0], reverse=True)
    bad.sort(key=lambda x: x[0], reverse=True)
    for _s, dim, lab, c, mine, theirs, lab_eff in good[:2]:
        out.append(f"At his best {where(dim, lab)}: {lab_eff:+.2f} EPA {word} over {c['n']}, yet only "
                   f"{mine:.0f}% of his {unit} come there ({theirs:.0f}% for a typical {pos}).")
    for _s, dim, lab, c, mine, theirs, lab_eff in bad[:2]:
        if cover:
            out.append(f"Offenses go at him {where(dim, lab)}: {mine:.0f}% of his targets against {theirs:.0f}% for "
                       f"a typical {pos}, and he allows {lab_eff:+.2f} EPA a target there.")
        else:
            out.append(f"{mine:.0f}% of his {unit} come {where(dim, lab)} ({theirs:.0f}% for a typical {pos}), "
                       f"where he manages {lab_eff:+.2f} EPA {word}.")
    # His ratings: a clear strength at one depth that the ball rarely goes to
    mismatch = False
    strength = skill_strength(p, peers, role)
    if strength:
        depth, _lead = strength
        b = base["dims"]["depth"].get(depth)
        mine = share(next((c for lab, c, _b in splits(role, lines, "depth") if lab == depth), Counter()), me)
        if b and share(b, b_all) >= 8 and mine < share(b, b_all) * 0.8:
            mismatch = True
            out.append(f"His ratings say he should be best {where('depth', depth)}, but only {mine:.0f}% of his "
                       f"{unit} go there ({share(b, b_all):.0f}% for a typical {pos}).")
    # The verdict
    if cover:
        verdict = "Holding up" if edge >= 0.08 else "Being picked on" if edge <= -0.08 else "About average"
        if bad and edge > -0.08:
            verdict = "Has a weak spot"
        return verdict, out
    # The offense around him: how the same kind of play goes for everybody else on his team
    dragged = False
    if role in ("recv", "rush"):
        kn, ke = ("team_tgt", "tgt_epa") if role == "recv" else ("team_runs", "run_epa")
        n = sum(g[kn] for g in games) - me["n"]
        if n >= 60:
            mates = _div(sum(g[ke] for g in games) - me["epa"], n)
            dragged = mates <= efficiency(base["league"]) - 0.08
    misplaced = bool(good or bad or mismatch)
    if edge <= -0.08:
        if misplaced:
            verdict = "Used in the wrong places"
            out.append("He is producing below his position, and where his plays come from is part of it.")
        elif dragged:
            verdict = "Held back by the offense"
            out.append(f"The same plays go badly for his team-mates too ({mates:+.2f} EPA {word}), so it isn't "
                       "only him.")
        elif ovr is not None and ovr < 75:
            verdict = "Overmatched"
            out.append(f"At {ovr} overall this is about what to expect: the job is bigger than his ability.")
        else:
            verdict = "Underperforming"
            out.append((f"A player rated {ovr} should do better. " if ovr is not None else "")
                       + "His usage looks normal, so moving him around is unlikely to fix it.")
    elif edge >= 0.08 and vol is not None and vol < 0.85:
        verdict = "Underused"
        out.append("He makes the most of his chances; the staff would get him the ball more.")
    elif edge >= 0.08:
        verdict = "Featured and producing" if vol is not None and vol > 1.25 else "Productive in his role"
    elif misplaced:
        verdict = "Used in the wrong places"
        out.append("He would do more with the same number of plays if more of them suited him.")
    elif vol is not None and vol > 1.25 and edge < -0.03:
        verdict = "Overloaded"
        out.append("The offense runs a lot through him and the plays aren't paying off.")
    else:
        verdict = "Used about right"
    return verdict, out


# ── The film room ──────────────────────────────────────────────────────────────
CODE_WORDS = {"P": "Pass", "A": "No target", "S": "Sack", "X": "Scramble", "R": "Run"}


def film_row(game, ln):
    """(week, opponent, quarter and clock, situation, how it was set up, what happened, EPA) for one play."""
    res = game["res"]
    text, clock, sit, q = "", "", "", f"Q{ln[Q]}" if ln[Q] <= 4 else "OT"
    if 0 <= ln[PBP] < len(res.plays):
        q, clock, _abbr, sit, text, _kind = res.plays[ln[PBP]]
    setup = " · ".join(x for x in (ln[PERS] and f"{ln[PERS]} pers.", ln[FORM], ln[SLOT] and _align(ln),
                                   ln[ROUTE] or ln[CALL],
                                   "PA" if ln[PA] else None, ln[COV]) if x)
    return (game["wk"], ("vs " if game["home"] else "@ ") + game["opp"], f"{q} {clock}".strip(), sit, setup,
            text or CODE_WORDS.get(ln[CODE], ""), ln[EPA])


# ── Key numbers (the tiles across the top) ─────────────────────────────────────

def _pool(base, dim, test):
    c = Counter()
    for lab, t in base["dims"].get(dim, {}).items():
        if test(lab):
            c.update(t)
    return c


def _vs(mine, lg, fmt, better="high", pct=False, gap=None):
    """(sub text, tone) comparing his number with the position's: 12% better or worse, or `gap` apart."""
    unit = "%" if pct else ""
    sub = f"Lg {lg:{fmt}}{unit}"
    if gap is not None:
        d = (mine - lg) * (-1 if better == "low" else 1)
        return sub, "good" if d >= gap else "bad" if d <= -gap else None
    if better is None or not lg:
        return sub, None
    rel = (mine - lg) / abs(lg)
    if better == "low":
        rel = -rel
    return sub, "good" if rel >= 0.12 else "bad" if rel <= -0.12 else None


def key_numbers(season, role, base):
    """[(name, value, sub, tone)] for the tiles: his volume and efficiency against his position."""
    lines = season["roles"][role]
    me, b = totals(role, lines), base["all"]
    games = [g for g in season["games"] if g["line"]["gp"] or g["snaps"]]
    ng = max(1, len(games))
    late = totals(role, [it for it in lines if it[1][DOWN] >= 3])
    b_late = _pool(base, "dd", lambda lab: lab[:3] in ("3rd", "4th"))
    rz = totals(role, [it for it in lines if it[1][YL] >= 80])
    out = []
    n = me["n"]

    def tile(name, value, sub="", tone=None):
        out.append((name, value, sub, tone))

    if role == "recv":
        routes = sum(g["snaps"]["r"] for g in games)
        team = sum(g["team_tgt"] for g in games)
        al = Counter()
        for g in games:
            al.update({a: g["snaps"][a] for a in ALIGNMENTS})
        b_al = sum(base["snaps"][a] for a in ALIGNMENTS)
        tile("Targets", n, f"{n / ng:.1f} a game")
        tile("Target share", f"{_div(n, team) * 100:.0f}%", "of his team's targets")
        tile("Tgt / route", f"{_div(n, routes) * 100:.0f}%",
             *_vs(_div(n, routes) * 100, _div(b["n"], base["snaps"]["r"]) * 100, ".0f", pct=True))
        tile("Yds / route", f"{_div(me['yds'], routes):.2f}",
             *_vs(_div(me["yds"], routes), _div(b["yds"], base["snaps"]["r"]), ".2f"))
        tile("aDOT", f"{_div(me['air'], me['thrown']):.1f}", *_vs(0, _div(b["air"], b["thrown"]), ".1f", None))
        tile("Slot rate", f"{_div(al['Slot'], sum(al.values())) * 100:.0f}%",
             *_vs(0, _div(base["snaps"]["Slot"], b_al) * 100, ".0f", None, pct=True))
        tile("Red zone", f"{rz['n']} tgt", f"{rz['td']} TD")
        tile("3rd/4th conv", f"{_div(late['first'], late['n']) * 100:.0f}%",
             *_vs(_div(late["first"], late["n"]) * 100, _div(b_late["first"], b_late["n"]) * 100, ".0f", pct=True))
    elif role == "rush":
        team = sum(g["team_runs"] for g in games)
        short = totals(role, [it for it in lines if it[1][DOWN] >= 3 and it[1][TOGO] <= 2])
        tile("Carries", n, f"{n / ng:.1f} a game")
        tile("Run share", f"{_div(n, team) * 100:.0f}%", "of his team's runs")
        tile("YPC", f"{_div(me['yds'], n):.1f}", *_vs(_div(me["yds"], n), _div(b["yds"], b["n"]), ".1f"))
        tile("Success", f"{success(me):.0f}%", *_vs(success(me), success(b), ".0f", pct=True))
        tile("Stuffed", f"{_div(me['stuff'], n) * 100:.0f}%",
             *_vs(_div(me["stuff"], n) * 100, _div(b["stuff"], b["n"]) * 100, ".0f", "low", pct=True))
        tile("10+ yard runs", f"{_div(me['expl'], n) * 100:.0f}%",
             *_vs(_div(me["expl"], n) * 100, _div(b["expl"], b["n"]) * 100, ".0f", pct=True))
        tile("Red zone", f"{rz['n']} car", f"{rz['td']} TD")
        tile("Short yardage", f"{short['first']}/{short['n']}", "3rd/4th & 1-2 converted")
    elif role == "pass":
        tile("Dropbacks", n, f"{n / ng:.1f} a game")
        tile("Cmp%", f"{_div(me['cmp'], me['att']) * 100:.1f}",
             *_vs(_div(me["cmp"], me["att"]) * 100, _div(b["cmp"], b["att"]) * 100, ".1f"))
        tile("Y/A", f"{_div(me['yds'], me['att']):.1f}", *_vs(_div(me["yds"], me["att"]), _div(b["yds"], b["att"]), ".1f"))
        tile("aDOT", f"{_div(me['air'], me['thrown']):.1f}", *_vs(0, _div(b["air"], b["thrown"]), ".1f", None))
        tile("Pressured", f"{_div(me['press'], n) * 100:.0f}%",
             *_vs(_div(me["press"], n) * 100, _div(b["press"], b["n"]) * 100, ".0f", "low", pct=True))
        tile("Sack rate", f"{_div(me['sk'], n) * 100:.1f}%",
             *_vs(_div(me["sk"], n) * 100, _div(b["sk"], b["n"]) * 100, ".1f", "low", pct=True))
        tile("3rd/4th conv", f"{_div(late['first'], late['n']) * 100:.0f}%",
             *_vs(_div(late["first"], late["n"]) * 100, _div(b_late["first"], b_late["n"]) * 100, ".0f", pct=True))
        tile("Red zone", f"{rz['td']} TD", f"{rz['n']} dropbacks")
    elif role == "cover":
        deep = totals(role, [it for it in lines if (it[1][AIR] or 0) >= 20])
        tile("Targets", n, f"{n / ng:.1f} a game")
        tile("Cmp% allowed", f"{_div(me['cmp'], me['att']) * 100:.0f}%",
             *_vs(_div(me["cmp"], me["att"]) * 100, _div(b["cmp"], b["att"]) * 100, ".0f", "low", pct=True))
        tile("Yds / target", f"{_div(me['yds'], n):.1f}", *_vs(_div(me["yds"], n), _div(b["yds"], b["n"]), ".1f", "low"))
        tile("TD allowed", me["td"], f"{me['int']} Int")
        tile("Deep targets", deep["n"], f"{deep['cmp']} caught")
        tile("3rd/4th conv", f"{_div(late['first'], late['n']) * 100:.0f}%",
             *_vs(_div(late["first"], late["n"]) * 100, _div(b_late["first"], b_late["n"]) * 100, ".0f", "low", pct=True))
    else:
        tile("Pressures + sacks", n, f"{n / ng:.1f} a game")
        tile("Sacks", f"{me['sk']:g}")
        tile("On 3rd/4th down", late["n"])
    if role != "prush":
        sign = "low" if role == "cover" else "high"
        word = {"pass": "dropback", "recv": "target", "rush": "carry", "cover": "target"}[role]
        tile(f"EPA / {word}", f"{efficiency(me):+.2f}", *_vs(efficiency(me), efficiency(b), "+.2f", sign, gap=0.05))
    return out
