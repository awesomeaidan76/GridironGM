"""
legs.py — the last weeks of a long season: tired legs, some rookies' wall, and clubs that rest their starters.

Season wear. Every game adds to `Player.miles`: 1.0 for a normal full game at his position (the engine's end-of-game
wear), more with bad conditioning or an old body, and a week off takes some away. From LATE[0] on, `weekly` turns it into
`Player.legs`, form points against the league's average starter: a worn man plays a little below himself, a fresh one a
little above. It is zero on average on purpose. In 13 NFL seasons (2013-25) running backs, receivers, tight ends and
quarterbacks did as well per snap or throw in December as before, whatever their early workload, because everybody is
tired at once.

Rookies. The same data shows no wall for the average rookie either (their yards per snap hold up and they play more). So a
rookie only differs in spread: his conditioning counts double, which sinks the unprepared and lifts the others.

Resting starters. Before the last week `outlook` finds which seeds each club can still finish with. A club whose seed is
settled may sit its starters (`decide`: the coach's protectiveness, how worn and how old they are). NFL 2013-25: about one
playoff club in five sat a third or more of its regulars in the last game (about 4 a season since 2020), practically none a
week earlier and practically no club that was out of the race; seven regulars in ten sat, and nine quarterbacks in ten.
Rested men go to the end of every depth list for that game (`Player.rested`, Team.depth) and come in only when nobody else is
left; some are made inactive (front_office.choose_inactives).
"""
import copy
import random
import zlib

from settings import settings

# ── Season wear ──
LATE = (8, 16)               # weeks played when tired legs start to count, and when they count in full
FORM = 0.15                  # form points per normal game more than the average starter
WORST, BEST = -1.2, 0.4
WEEK_OFF = 0.8               # what a week without a game takes away
MAX_GAME = 1.6
AGED = 0.04                  # extra per year past his body clock
UNFIT = 0.5                  # extra at 100 points of conditioning under normal
FIT = 58.0
TIRED, WALL, FRESH = -0.35, -0.25, 0.22

# ── Resting starters ──
SAMPLES = 150                # ways the last week could go
REST_BASE = {"seed": 0.85, "bracket": 0.45}      # chance: his seed is settled; only home or away in round one is
REST_COACH = 1.6             # per point of protectiveness (0-1) over 0.5
SITS = 0.86                  # share of the starters with a backup who sit (quarterbacks always)
REGULARS = {"QB": 1, "RB": 1, "WR": 3, "TE": 1, "OT": 2, "IOL": 3, "DT": 2, "EDGE": 2, "LB": 3, "CB": 3, "S": 2}
GROUPS = (("QB",), ("RB",), ("WR",), ("TE",), ("OT", "IOL"), ("DT",), ("EDGE",), ("LB",), ("CB",), ("S",))


def _clip(v, lo, hi):
    return max(lo, min(hi, v))


# ── Wear ─────────────────────────────────────────────────────────────────────

def body(p):
    """How hard a game is on him: 1.0 for a fit player in his prime."""
    import injuries
    unfit = (FIT - injuries.conditioning(p)) / 100.0 * UNFIT * (2.0 if p.years_pro == 0 else 1.0)
    return max(0.6, 1.0 + unfit + AGED * max(0.0, p.age - injuries.body_clock(p)))


def played(p, game_wear):
    import substitutions as sub
    p.miles += min(MAX_GAME, game_wear / sub.TYPICAL_WEAR.get(p.position, 12.0)) * body(p)


def week_off(p):
    if p.miles:
        p.miles = max(0.0, p.miles - WEEK_OFF)


def offseason(p):
    p.miles = p.legs = 0.0


def weekly(lg):
    """Before a week's games: everybody's legs against the league's average starter."""
    k = _clip((lg.week - LATE[0]) / float(LATE[1] - LATE[0]), 0.0, 1.0) if lg.phase == "regular" else 1.0
    if k <= 0:
        return
    men = [p for t in lg.teams.values() for p in t.roster if p.position not in ("K", "P")]
    starters = [p.miles for p in men if p.season_stats.get("gs", 0) >= lg.week * 0.6]
    if not starters:
        return
    par = sum(starters) / len(starters)
    for p in men:
        p.legs = round(_clip((par - p.miles) * FORM, WORST, BEST) * k, 3)


def label(p):
    """The staff's word on his legs late in the year, or ''."""
    if p.legs <= WALL and p.years_pro == 0:
        return "Hitting the rookie wall"
    if p.legs <= TIRED:
        return "Tired legs"
    if p.legs >= FRESH and p.season_stats.get("gs", 0) >= 6:
        return "Fresh legs"
    return ""


# ── What is still at stake in the last week ──────────────────────────────────

def last_week(lg):
    return lg.phase == "regular" and lg.week == len(lg.schedule) - 1


def outlook(lg):
    """{club: the seeds it can still finish with (0: out)} before the last week's games. Changes nothing."""
    r = random.Random(zlib.crc32(f"outlook:{lg.year}".encode()))
    out = {a: set() for a in lg.teams}
    keep = lg.standings
    games = [(h, a, lg.division_of(h) == lg.division_of(a), lg.division_of(h)[0] == lg.division_of(a)[0])
             for h, a in lg.schedule[lg.week]]
    try:
        for _ in range(SAMPLES):
            lg.standings = {a: copy.copy(rec) for a, rec in keep.items()}
            for rec in lg.standings.values():
                rec.h2h, rec.last5 = rec.h2h.copy(), list(rec.last5)
            for h, a, div, conf in games:
                d = max(1, int(abs(r.gauss(0, 13))))
                win = r.random() < 0.5
                lg.standings[h].add("W" if win else "L", 20 + d * win, 20 + d * (not win), div, conf, True, a)
                lg.standings[a].add("L" if win else "W", 20 + d * (not win), 20 + d * win, div, conf, False, h)
            for conf in lg.structure:
                seeds = lg.conference_seeds(conf)
                for t in (a for div in lg.structure[conf].values() for a in div):
                    out[t].add(seeds.index(t) + 1 if t in seeds else 0)
    finally:
        lg.standings = keep
    return out


def settled(lg, seeds):
    """'seed' when nothing can change, 'bracket' when only the opponent can (same round, home or away), else ''."""
    if 0 in seeds or not seeds:
        return ""
    if len(seeds) == 1:
        return "seed"
    n = settings["playoff_teams"]
    byes = (1 << (n - 1).bit_length()) - n if n > 1 else 0
    home = byes + (n - byes) // 2

    def kind(s):
        return 0 if s <= byes else 1 if s <= home else 2
    return "bracket" if len({kind(s) for s in seeds}) == 1 else ""


# ── Who sits ─────────────────────────────────────────────────────────────────

def rest_list(lg, team):
    """The starters a staff would sit: most of them, but no more at a spot than it has healthy backups for."""
    def sits(p):
        return p.position == "QB" or random.Random(zlib.crc32(f"sit:{p.id}:{lg.year}".encode())).random() < SITS
    out = []
    for group in GROUPS:
        ready = {pos: [p for p in team.depth(pos) if p.position == pos] for pos in group}
        first = [p for pos in group for p in ready[pos][:REGULARS[pos]]]
        spare = sum(len(ready[pos]) for pos in group) - len(first)
        first.sort(key=lambda p: -(p.grade + max(0, p.age - 28) * 1.5 - p.legs * 8))
        out += [p for p in first if sits(p)][:max(0, spare)]
    return out


def chance(team, what, men):
    """How likely this head coach is to rest them."""
    import substitutions as sub
    if not men:
        return 0.0
    tired = sum(max(0.0, -p.legs) for p in men) / len(men)
    old = sum(p.age >= 30 for p in men) / len(men)
    c = REST_BASE[what] * (1.0 + (sub.coach_protect(team.coach) - 0.5) * REST_COACH + tired + (old - 0.2))
    return _clip(c, 0.0, 0.95)


def decide(lg, team, what, men):
    """The head coach's call; the user's own answer when he gave one (Team.rest_plan)."""
    if team.abbr == lg.user_abbr and not team.vacation:
        return team.rest_plan == (lg.year, "rest")
    r = random.Random(zlib.crc32(f"rest:{team.abbr}:{lg.year}".encode()))
    return r.random() < chance(team, what, men)


def rest_starters(lg):
    """Before the last week's games: clubs with nothing left to play for sit their starters. Returns {club: men}."""
    if not last_week(lg):
        return {}
    got = {}
    for abbr, seeds in outlook(lg).items():
        what = settled(lg, seeds)
        if not what:
            continue
        team = lg.teams[abbr]
        men = rest_list(lg, team)
        if not men or not decide(lg, team, what, men):
            continue
        for p in men:
            p.rested = True
        team.resting = True
        team.sat_out = (lg.year, frozenset(p.id for p in men))
        got[abbr] = men
        seed = f"the No. {min(seeds)} seed" if what == "seed" else "a playoff spot"
        star = max(men, key=lambda p: (p.position == "QB", p.grade))
        lg.add_news("Depth Chart", f"With {seed} settled, the {team.name} rest {star.position} {star.name} and "
                                   f"{len(men) - 1} other starters in the final week.", abbr)
    return got


def clear(team):
    if team.resting:
        team.resting = False
        for p in team.roster:
            p.rested = False


def sat(lg, team, p):
    """Did he sit out this season's last game by plan? (He neither lost his job nor minds.)"""
    return bool(team.sat_out) and team.sat_out[0] == lg.year and p.id in team.sat_out[1]


def question(lg):
    """The user's club has nothing left to play for: (what is settled, its seeds, who would sit), or None."""
    team = lg.user_team
    if team is None or not last_week(lg):
        return None
    if lg.rest_outlook is None or lg.rest_outlook[0] != lg.year:
        lg.rest_outlook = (lg.year, sorted(outlook(lg)[team.abbr]))
    seeds = set(lg.rest_outlook[1])
    what = settled(lg, seeds)
    men = rest_list(lg, team) if what else []
    return (what, seeds, men) if men else None


def answer(lg, rest):
    lg.user_team.rest_plan = (lg.year, "rest" if rest else "play")
    return True, ("Your starters will sit out the last game." if rest else "Your starters will play.")
