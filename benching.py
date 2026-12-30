"""
benching.py — how a CPU staff judges what it sees on tape, and what it does about it.

No UI code. Three pieces, all plain tables and small functions for the port:

1. The tape. After every game the staff compares each player's game grade (grades.py) with
   what a player of his rating usually grades at his position (EXPECT, fitted with
   research/benching/fit_expect.py). The gaps are kept as a running, snap-weighted average that
   forgets older games (TAPE_DECAY a game) and is pulled toward zero until there are a few full
   games of evidence (TAPE_PRIOR), so a backup's ten good snaps do not win him a job. Most of the
   gap is noise, some is real (form runs in streaks, engine._build_form), and staffs react to both,
   like real ones.

2. Depth chart credit (Team.depth_score, CPU clubs only). The tape moves a player up or down by
   up to TAPE_MAX CA points, more at a head coach who "goes by the tape" (coach_tape_trust) and
   less at one who is patient with his starters. On top of it:
     - the last snapshot's starters keep a small edge (INCUMBENT), so two close players do not
       swap the job every week;
     - high draft picks on their first deals get playing time for the investment (Keefer 2017,
       J. Sports Econ.: cap value buys starts beyond what performance explains; Staw and Hoang
       1995 found the same for NBA draft order), fading over four seasons;
     - a name player's edge (substitutions.REP_DEPTH) depends on the coach (coach_star_lean)
       and the owner: a Showman or Meddler pushes for the stars, some coaches always play the
       better man.

3. In-game benching. A CPU staff can pull a quarterback who is having a bad day when the man
   behind him is not much worse (pull_chance): at the end of a drive, from the second quarter,
   more often when the game is slipping away, rarely for a big name, never in a blowout (the
   mop-up rule handles those).
"""
import math
import random
import zlib

import grades

# Per position: (average Player.grade, average game grade, grade points per rating point).
# A player of rating g is expected to grade mid + slope * (g - mean). Fitted on 2 seeds x 2 seasons
# of game lines with 15+ graded snaps (research/benching/fit_expect.py).
EXPECT = {
    "CB": (73.9, 65.3, 0.64), "DT": (72.6, 67.2, 0.76), "EDGE": (72.0, 68.5, 0.72),
    "FB": (77.5, 61.9, 0.82), "IOL": (73.7, 61.9, 0.80), "K": (76.3, 71.7, 0.39),
    "LB": (69.2, 61.5, 0.39), "OT": (73.1, 64.0, 0.92), "P": (73.7, 66.1, 0.27),
    "QB": (73.2, 62.8, 0.44), "RB": (69.8, 64.8, 0.55), "S": (70.8, 64.1, 0.85),
    "TE": (68.5, 65.6, 0.57), "WR": (73.9, 62.9, 0.33),
}

TAPE_DECAY = 0.80         # weight a game keeps per later game
TAPE_PRIOR = 2.5          # full games of "he is what his rating says" the tape starts from
FULL_GAME = 45            # graded snaps that count as a full game's evidence
FULL_GAME_KICK = 12       # kickers and punters (grades.volume)
TAPE_CAMP = 0.30          # share of last season's tape a staff still holds in camp
TAPE_CA = 1.00            # CA points of depth credit per grade point (average coach)
TAPE_MAX = 12.0           # at most this many CA points (about 6 OVR) either way
TAPE_POS = {"QB": 1.5}     # a quarterback's tape is the most watched (and most second-guessed)
INCUMBENT = 2.0           # CA points last week's starters keep
INVEST = 10.0            # CA points for the first overall pick in his rookie season (about 5 OVR)
INVEST_PICKS = 60.0       # picks over which the investment falls by e
INVEST_YEARS = (1.0, 0.75, 0.45, 0.2)   # share by years in the league
STAR_OWNERS = {"Showman": 0.25, "Meddler": 0.20, "Win-at-All-Costs": -0.10}


def expected(p):
    mean, mid, slope = EXPECT.get(p.position, (72.0, 64.0, 0.6))
    return mid + slope * (p.grade - mean)


def record(p, line):
    """Add one game's grade to the staff's running read on him."""
    n = line.get("grade_n", 0)
    if not n:
        return
    full = FULL_GAME_KICK if p.position in ("K", "P") else FULL_GAME
    w = min(1.0, n / full)
    gap = grades.grade_of(line) - expected(p)
    p.tape_s = p.tape_s * TAPE_DECAY + w * gap
    p.tape_w = p.tape_w * TAPE_DECAY + w


def tape(p):
    """Grade points above (+) or below (-) what his rating promises, on recent tape."""
    return p.tape_s / (p.tape_w + TAPE_PRIOR) if p.tape_w else 0.0


def new_season(p):
    p.tape_s *= TAPE_CAMP
    p.tape_w *= TAPE_CAMP


def _coach_rng(c, what):
    return random.Random(zlib.crc32(f"coach:{what}:{c.name}:{c.age}".encode()))


def coach_tape_trust(c):
    """0-1: how much this head coach goes by recent tape rather than reputation and rating."""
    v = getattr(c, "tape_trust", None)
    if v is None:
        r = _coach_rng(c, "tape")
        v = round(min(1.0, max(0.0, r.gauss(0.5, 0.2) + (c.r("adaptability") - 10) * 0.015)), 3)
        c.tape_trust = v
    return v


def coach_star_lean(c):
    """0-1: how much this head coach leans toward the big name in a close call (0.5 = the usual)."""
    v = getattr(c, "star_lean", None)
    if v is None:
        r = _coach_rng(c, "star")
        v = round(min(1.0, max(0.0, r.gauss(0.5, 0.22) - (c.r("discipline") - 10) * 0.01)), 3)
        c.star_lean = v
    return v


def star_mult(team):
    """Multiplier on the reputation edge at this club (1.0 = the usual): coach plus owner."""
    lean = coach_star_lean(team.coach)
    owner = getattr(team, "owner", None)
    if owner is not None:
        import front_office as fo
        lean += STAR_OWNERS.get(fo.owner_type(owner), 0.0)
    return max(0.0, 2.0 * lean)


def tape_mult(c):
    return 0.3 + 1.4 * coach_tape_trust(c)


def tape_credit(team, p):
    t = tape(p) * TAPE_CA * tape_mult(team.coach) * TAPE_POS.get(p.position, 1.0)
    return TAPE_MAX * math.tanh(t / TAPE_MAX)


def invest_credit(team, p):
    """Playing time a club gives a high pick it has paid for (first contract only)."""
    d = p.draft
    if not d or not getattr(p, "on_rookie_deal", False):
        return 0.0
    yrs = p.years_pro
    if yrs >= len(INVEST_YEARS):
        return 0.0
    v = INVEST * math.exp(-(d.get("pick", 999) - 1) / INVEST_PICKS) * INVEST_YEARS[yrs]
    if d.get("team") != team.abbr:
        v *= 0.6                         # traded for: paid in picks, not the original choice
    return v * (1.2 - 0.4 * coach_tape_trust(team.coach))


def depth_credit(team, p, slot):
    """CA points a CPU staff adds to a player's rating at a slot for what it has seen and paid."""
    v = tape_credit(team, p) + invest_credit(team, p)
    snap = getattr(team, "cpu_starters", None)
    if snap and p.id in snap.get(slot, ()):
        v += INCUMBENT
    return v


def label(c):
    """How the coach handles struggling starters, for the coach's style line."""
    t = coach_tape_trust(c)
    if t >= 0.72:
        return "goes by the tape"
    if t <= 0.28:
        return "patient with his starters"
    return ""


def star_label(c):
    s = coach_star_lean(c)
    if s >= 0.78:
        return "plays his stars"
    if s <= 0.22:
        return "plays the best man over a big name"
    return ""


# ── Weekly: who lost or won a job on tape ─────────────────────────────────────

def snapshot(team, slots, starters_n):
    """The starters a CPU staff goes into next week with (kept for INCUMBENT and the news)."""
    out = {}
    for slot in slots:
        n = starters_n.get(slot, 1)
        out[slot] = [p.id for p in team.depth(slot)[:n]]
    return out


def changes(team, old, slots, starters_n):
    """
    (slot, benched player, new starter) for every healthy starter who lost his job since the
    last snapshot because of the tape: without it he would still be starting.
    """
    out = []
    byid = {p.id: p for p in team.roster}
    for slot in slots:
        n = starters_n.get(slot, 1)
        now = team.depth(slot)
        top = now[:n]
        ids = {p.id for p in top}
        for pid in old.get(slot, ()):
            p = byid.get(pid)
            if p is None or pid in ids or p not in now:
                continue                     # gone, hurt, inactive: not a benching
            if p.position != slot:
                continue
            new = next((q for q in top if q.id not in old.get(slot, ())), None)
            if new is None:
                continue
            base_p = team.depth_score(p, slot) - tape_credit(team, p)
            base_n = team.depth_score(new, slot) - tape_credit(team, new)
            if base_p >= base_n and tape(p) < 0:
                out.append((slot, p, new))
    return out


# ── In-game: pulling a quarterback ────────────────────────────────────────────

PULL_BASE = 0.013         # chance per check at the bar
PULL_BAR = 10.0           # grade points under expectation today (live grade) where pulls begin
PULL_SCALE = 6.0          # every this many points further under, the chance rises e-fold
PULL_GAP = 0.9            # grade points of today's struggles a CA point of starter-over-backup gap cancels
PULL_REP = 12.0           # grade points of patience at reputation 100
PULL_MIN_VOL = 18         # graded snaps before he can be judged
PULL_MAX = 0.5


def pull_chance(qb, backup, line, quarter, diff, coach, star=1.0):
    """
    The chance a staff pulls its quarterback at the end of this drive. line: his stat line so
    far today; diff: his side's score minus the other's.
    """
    if backup is None or quarter < 2 or quarter > 4:
        return 0.0
    n = grades.volume(line, "QB")
    if n < PULL_MIN_VOL:
        return 0.0
    g = grades.game_grade(line, "QB")
    if g is None:
        return 0.0
    import substitutions as sub
    bad = expected(qb) - g
    bad -= 0.5 * tape(qb)                         # a run of good games buys patience, a bad run costs it
    bad -= PULL_GAP * (qb.rating_at("QB") - backup.rating_at("QB"))
    bad -= PULL_REP * sub.rep_edge(qb.reputation) * star
    bad += (coach_tape_trust(coach) - 0.5) * 8.0
    if diff < 0:
        bad += min(14, -diff) * 0.35              # the game is slipping away
    elif diff > 7:
        bad -= 6.0                                # winning anyway: leave him in
    if quarter == 2:
        bad -= 4.0                                # most staffs wait for halftime
    return min(PULL_MAX, PULL_BASE * math.exp((bad - PULL_BAR) / PULL_SCALE)) if bad > 0 else 0.0
