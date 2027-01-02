"""
officials.py - seventeen officiating crews, each with its own habits.

Every crew is led by a referee and keeps four habits, multipliers around 1.0 on how often it throws a kind of flag:
  presnap    false starts, offside, delays, illegal motion: nearly the same for everyone
  holding    offensive holding
  coverage   pass interference (both sides), defensive holding, illegal contact
  rough      roughing the passer, unnecessary roughness, face masks
A habit is the referee's own and lasts; holding and, a little, coverage also move from season to season. Each season
the seventeen are evened out (`level`), so the league throws as many flags as before: a crew moves them between games.

Measured on every NFL regular-season game 2015-2025 (nflverse, 2,895 games, 17 crews a season). True spread between
referees' careers once luck is taken out: holding 10%, coverage fouls 9%, roughness 15%, pre-snap 3.5%, all flags 4.7%
(6.3% within one season); the lightest and heaviest crews of a season end up nearly five flags a game apart, most of it
luck. No crew favoured home teams, and none moved scores or totals: both spreads were no wider than chance. So crews here
know nothing about who is playing, and a strict one only costs more to a side that gives it more to call.

The league works on the record, not the habits: what a crew is known for (`read`) comes from its counted flags of the
last seasons, pulled toward average the fewer games there are, so it can be wrong about a new referee.
"""
import math
import random
import zlib

import names

CREWS = 17
KINDS = ("presnap", "holding", "coverage", "rough")
SHARED = 0.03                                          # a referee's general strictness, in every habit
CAREER = {"presnap": 0.02, "holding": 0.095, "coverage": 0.085, "rough": 0.137}       # ...and each habit's own spread
SEASON = {"presnap": 0.0, "holding": 0.09, "coverage": 0.04, "rough": 0.03}           # how far it moves for a season
RANGE = (0.6, 1.5)
# Flags in the playoffs against what the same clubs drew in the season (133 games, standard errors about 5%)
PLAYOFF = {"presnap": 0.91, "holding": 0.62, "coverage": 0.77, "rough": 0.90}

KIND = {"False start": "presnap", "Delay of game": "presnap", "Illegal formation": "presnap",
        "Illegal motion": "presnap", "Illegal shift": "presnap", "Offside": "presnap",
        "Neutral zone infraction": "presnap", "Encroachment": "presnap",
        "Offensive holding": "holding",
        "Offensive pass interference": "coverage", "Defensive pass interference": "coverage",
        "Defensive holding": "coverage", "Illegal contact": "coverage",
        "Unnecessary roughness": "rough", "Roughing the passer": "rough", "Face mask": "rough"}

# A usual game's flags, for the seasons before a league's records begin
USUAL = {"presnap": 4.5, "holding": 3.1, "coverage": 1.3, "rough": 2.1, "other": 0.1}
# Games at which the record counts as much as the average: one game's luck against the true spread (NFL, above)
TRUST = {"presnap": 150, "holding": 36, "coverage": 54, "rough": 32, "all": 40}
MEMORY = 3                                              # seasons of record people go by
NOTICE = 0.06                                           # a lean worth a word

LEAN = {"holding": ("calls a lot of holding", "lets linemen hold"),
        "coverage": ("is tight on pass coverage", "lets defensive backs play"),
        "rough": ("is quick to flag roughness", "lets them hit"),
        "presnap": ("is strict before the snap", "is loose before the snap")}

# Careers: 33 referees in the 11 seasons, one or two new a year
START_AGE = (39, 52)
RETIRE = ((68, 0.40), (62, 0.15), (56, 0.07), (0, 0.02))

AGAIN = 2                                               # a crew sees the same club at most this often in a season, if it can be helped
PLAYOFF_SEASONS, FINAL_SEASONS = 2, 5                   # seasons as a referee before working the playoffs, and the final


def _rng(lg, *what):
    return random.Random(zlib.crc32(":".join(str(x) for x in ("crews", lg.name, *what)).encode()))   # never the sim's own


def _referee(rng, cid, year, veteran):
    shared = rng.gauss(0, SHARED)
    done = 1 + min(20, int(rng.expovariate(1 / 7.0))) if veteran else 0
    return {"id": cid, "name": f"{rng.choice(names.FIRST_NAMES)} {rng.choice(names.LAST_NAMES)}",
            "age": rng.randint(*START_AGE) + done, "since": year - done,
            "habits": {k: shared + rng.gauss(0, CAREER[k]) for k in KINDS}, "now": {}, "log": {}}


def _shift(rng, crew):
    """This season's habits: the referee's own, moved a little."""
    crew["now"] = {k: 1.0 + crew["habits"][k] + rng.gauss(0, SEASON[k]) for k in KINDS}


def level(crews):
    """Seventeen crews together throw the usual number of flags of every kind."""
    for k in KINDS:
        for _ in range(3):
            mean = sum(c["now"][k] for c in crews) / len(crews)
            for c in crews:
                c["now"][k] = max(RANGE[0], min(RANGE[1], c["now"][k] / mean))


def ensure(lg):
    """New leagues and old saves: seventeen crews with a record behind them, and this season's assignments."""
    if not lg.crews:
        rng = _rng(lg, lg.year, sorted(lg.teams)[0], lg.teams[sorted(lg.teams)[0]].fan_support)
        crews = [_referee(rng, i + 1, lg.year, True) for i in range(CREWS)]
        for back in range(MEMORY, 0, -1):               # seasons nobody saw, so the league knows its referees
            year = lg.year - back
            for c in crews:
                _shift(rng, c)
            level(crews)
            for c in crews:
                if c["since"] <= year:
                    g = 16
                    c["log"][year] = dict({k: _poisson(rng, g * USUAL[k] * c["now"][k]) for k in KINDS},
                                          games=g, all=0)
                    c["log"][year]["all"] = sum(c["log"][year][k] for k in KINDS) + _poisson(rng, g * USUAL["other"])
        for c in crews:
            _shift(rng, c)
        level(crews)
        lg.crews = crews
    if lg.crew_plan is None or lg.crew_plan["year"] != lg.year or len(lg.crew_plan["weeks"]) != len(lg.schedule):
        lg.crew_plan = {"year": lg.year, "weeks": _assign(lg), "playoffs": []}


def _poisson(rng, lam):
    return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))


# ── Who works which game ─────────────────────────────────────────────────────

def _assign(lg):
    """[{home club: crew id}] for the season: games shared out evenly, no club seeing the same crew too often."""
    rng = _rng(lg, lg.year, "season")
    ids = [c["id"] for c in lg.crews]
    worked, seen, weeks = dict.fromkeys(ids, 0), {}, []
    for games in lg.schedule:
        out, free = {}, set(ids)
        for h, a in rng.sample(list(games), len(games)):
            def cost(i):
                met = max(seen.get((i, h), 0), seen.get((i, a), 0))
                return (10 if met >= AGAIN else 0) + 2 * met + worked[i] + rng.random()
            i = min(sorted(free) or ids, key=cost)
            free.discard(i)
            out[h] = i
            worked[i] += 1
            for t in (h, a):
                seen[(i, t)] = seen.get((i, t), 0) + 1
        weeks.append(out)
    return weeks


def _crew(lg, cid):
    return next((c for c in lg.crews if c["id"] == cid), None)


def crew_for(lg, home):
    """The crew working this club's home game this week (None when it has none, and in the playoffs)."""
    ensure(lg)
    if lg.phase != "regular" or lg.week >= len(lg.crew_plan["weeks"]):
        return None
    return _crew(lg, lg.crew_plan["weeks"][lg.week].get(home))


def playoff_crew(lg, final=False):
    """The next crew for a playoff game: experienced referees, as few games each as possible."""
    ensure(lg)
    done = lg.crew_plan["playoffs"]
    rng = _rng(lg, lg.year, "playoffs", len(done))
    need = FINAL_SEASONS if final else PLAYOFF_SEASONS
    able = [c for c in lg.crews if lg.year - c["since"] >= need] or lg.crews
    pick = min(able, key=lambda c: (done.count(c["id"]), rng.random()))
    done.append(pick["id"])
    return pick


def game(crew, playoff=False):
    """What the engine reads: who it is and this season's habits. Every crew lets more go in the playoffs."""
    if not crew:
        return None
    return {"ref": crew["name"], "crew": crew["id"], **{k: crew["now"][k] * (PLAYOFF[k] if playoff else 1.0) for k in KINDS}}


# ── What the engine reads (plain functions for the port) ────────────────────

def defense_flags(o, is_pass, deep_miss, dpi_share, rtp_weight):
    """(how much likelier this crew is to flag the defense on this play, its share of pass interference on a long miss)."""
    cov, rough = o["coverage"], o["rough"]
    if not is_pass:
        return (2 * rough + cov) / 3.0, 0.0
    other = (2 * cov + (2 + rtp_weight) * rough) / (4 + rtp_weight)
    if not deep_miss:
        return other, 0.0
    m = dpi_share * cov + (1 - dpi_share) * other
    return m, dpi_share * cov / m


# ── The record ───────────────────────────────────────────────────────────────

def count(lg, res):
    """Add a game to its crew's record."""
    o = getattr(res, "officials", None)
    c = _crew(lg, o["crew"]) if o else None
    if c is None or res.playoff:
        return
    row = c["log"].setdefault(lg.year, dict.fromkeys(KINDS + ("games", "all"), 0))
    row["games"] += 1
    row["all"] += sum(int(t["penalties"]) for t in res.team_stats.values())
    for k, n in (res.flags or {}).items():
        row[k] += n


def _sum(c, years):
    rows = [c["log"][y] for y in years if y in c["log"]]
    return {k: sum(r[k] for r in rows) for k in KINDS + ("games", "all")}


def record(lg, crew, seasons=MEMORY):
    """{"games", and per game: "all" and each kind} over the last seasons, this one included."""
    s = _sum(crew, range(lg.year - seasons + 1, lg.year + 1))
    return dict({k: s[k] / s["games"] if s["games"] else 0.0 for k in KINDS + ("all",)}, games=s["games"])


def read(lg, crew):
    """{kind: lean} from the record against the league's in the same seasons: +0.10 is a tenth more flags than usual."""
    years = [y for y in range(lg.year - MEMORY, lg.year + 1) if y in crew["log"]]
    mine = _sum(crew, years)
    usual = dict.fromkeys(KINDS + ("all",), 0.0)
    for y in years:
        rows = [c["log"][y] for c in lg.crews if y in c["log"]]
        games = sum(r["games"] for r in rows) or 1
        for k in usual:
            usual[k] += crew["log"][y]["games"] * sum(r[k] for r in rows) / games
    n = mine["games"]
    return {k: (mine[k] / usual[k] - 1.0) * n / (n + TRUST[k]) if usual[k] else 0.0 for k in usual}


def known_for(lg, crew):
    """'calls a lot of holding and lets them hit', or '' for a crew with nothing to say about it."""
    lean = read(lg, crew)
    told = sorted((k for k in KINDS if abs(lean[k]) >= NOTICE), key=lambda k: -abs(lean[k]))[:2]
    return " and ".join(LEAN[k][lean[k] < 0] for k in told)


def preview(lg, home):
    """One line on the crew before a game: '' when none is assigned yet."""
    c = crew_for(lg, home)
    if c is None:
        return ""
    r = record(lg, c)
    text = f"Referee {c['name']}"
    if r["games"] >= 8:
        text += f": his crew averages {r['all']:.1f} flags a game"
        known = known_for(lg, c)
        text += f" and {known}" if known and " and " not in known else f", {known}" if known else ""
    elif c["since"] == lg.year:
        text += " is in his first season as a referee"
    return text + "."


# ── The offseason ────────────────────────────────────────────────────────────

def season_end(lg):
    """Some referees retire and new ones take over. Returns news lines."""
    ensure(lg)
    rng = _rng(lg, lg.year, "offseason")
    news = []
    for i, c in enumerate(lg.crews):
        c["age"] += 1
        for y in [y for y in c["log"] if y < lg.year - MEMORY]:
            del c["log"][y]
        if rng.random() < next(p for age, p in RETIRE if c["age"] >= age):
            new = _referee(rng, max(x["id"] for x in lg.crews) + 1, lg.year + 1, False)
            lg.crews[i] = new
            n = lg.year - c["since"] + 1
            news.append(f"Referee {c['name']} retires after {n} season{'s' if n != 1 else ''}. {new['name']} takes over a crew.")
    for c in lg.crews:
        _shift(rng, c)
    level(lg.crews)
    return news
