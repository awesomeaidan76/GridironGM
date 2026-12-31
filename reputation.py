"""
reputation.py — fame: how well known a player is around the league, and with his own club's fans.

No UI code; plain tables and small functions for the port. `Player.reputation` (0-100) is national
fame. It is read by contracts (name players cost more), free agency, trades, the talent pipeline
(eras.measure_prestige) and, as a small edge in close calls, by playing time (substitutions.REP_*).

How it moves:

1. On the field, every week (`weekly`). A strong game adds a little "buzz", a poor one takes a little
   away, more at the positions people watch (VISIBILITY: a quarterback's every throw is seen, a guard's
   block is not) and more for a Player of the Week.
2. At the end of the season (`season_end`). His season is ranked against everyone at his position
   (awards.position_score). The rank sets the standing his season deserves (`season_target`): the
   best few at each position are household names, a mid-table starter is known around the league, a
   backup is a name only to his own fans. Winning adds to it: starters on winning clubs, playoff wins
   and titles get noticed. Fame then moves part of the way toward that standing: quickly up (a breakout
   season is news), slowly down (people remember), faster down with every further bad season in a row
   (a slump becomes the story). Honours (All-Pro, the big awards) leave a floor he never falls below.
   A season lost to injury fades him a little; out of the league he fades fast.
3. Before the draft (`prospect_hype`). Most prospects are known only through the media's draft boards
   (higher picks, more talk). A few each year arrive famous from college: a College Player of the Year
   and a handful of All-Americans, mostly quarterbacks, backs and receivers. College fame follows
   college production, which only partly follows the NFL ceiling: some famous names are not NFL
   players (and their fame fades when they do not play), some are stars from the first day.
4. Off the field (`weekly_incidents`). A player with a short fuse now and then makes the news for the
   wrong reasons, and the more famous he is the more it costs him.

His standing with his club's fans (`fan_standing`) adds years with the club (`tenure`), being drafted
there and titles won there to his fame. A long-serving homegrown star is a fan favourite.

What a name buys on the depth chart (`name_weight`, used by Team.depth_score and the in-game
quarterback pull) depends on the club: the head coach's lean toward stars (benching.coach_star_lean),
his loyalty to players he has coached for years (`coach_loyalty`), and the owner, who wants stars to
sell tickets (more so when the stands are emptying: `Team.fan_support` now moves with winning and
star power, `fan_support_season`) or will not hear of benching a fan favourite. It never covers a big
gap for long: the club's patience runs out as the tape (benching.tape) turns against him.
"""
import math
import random
import zlib

import benching
import substitutions as sub

# How much the public sees of a position (multiplies the fame a season earns)
VISIBILITY = {"QB": 1.15, "RB": 1.05, "WR": 1.05, "TE": 0.95, "FB": 0.70, "OT": 0.85, "IOL": 0.78,
              "DT": 0.90, "EDGE": 1.00, "LB": 0.92, "CB": 0.97, "S": 0.92, "K": 0.72, "P": 0.62}

# Season-end standing a season deserves: TARGET_BASE - TARGET_LOG * ln(share of the position at or
# above him), at most TARGET_CAP, times VISIBILITY. The best few at a position ~90, the top 8% ~60,
# the median ~25.
TARGET_BASE = 12.0
TARGET_LOG = 19.0
TARGET_CAP = 90.0
TEAM_WIN = 10.0           # starters: per unit of win percentage over .500
PLAYOFF_WIN = 2.0         # starters: per playoff win
TITLE = 4.0               # starters on the champion (everyone on the roster also gets awards' +3)
UP_RATE = 0.50            # share of the way toward the season's standing, rising
DOWN_RATE = 0.22          # ... falling
SLUMP_RATE = 0.12         # extra falling rate for every further bad season in a row
SLUMP_GAP = 8.0           # a season this far under his fame counts as a bad one
DOWN_MAX = 0.60
ABSENT_FADE = 0.92        # a season with fewer than 4 games (injury, bench)
FA_FADE = 0.85            # a season out of the league
HONOUR_FLOOR = {"All-Pro": 6, "MVP": 12, "Offensive Player of the Year": 9, "Defensive Player of the Year": 9}
FLOOR_MAX = 65

# Weekly buzz: grade points over GAME_PAR, per GAME_STEP, times BUZZ and VISIBILITY, in reputation
# points (fractions carry over in Player.rep_carry)
BUZZ = 0.5
GAME_PAR = 66.0
GAME_STEP = 15.0
BUZZ_MIN_SNAPS = 15
POTW = 2.0

# Draft prospects
MEDIA_TOP = 45.0          # media fame of the consensus first pick, before VISIBILITY
MEDIA_STEP = 0.33         # less per place down the board
COLLEGE_POS = {"QB": 6.0, "RB": 3.0, "WR": 2.0, "TE": 0.3, "EDGE": 0.5, "LB": 0.3, "CB": 0.3, "S": 0.2,
               "DT": 0.2, "OT": 0.05, "IOL": 0.05, "FB": 0.05, "K": 0.02, "P": 0.02}
COLLEGE_STARS = (5, 9)    # All-Americans with national fame a class (including the Player of the Year)
POY_REP = (70, 84)
STAR_REP = (52, 72)

# Off the field
INCIDENT_TEMPER = 45      # temperament under which incidents can happen
INCIDENT_BASE = 0.0008    # weekly chance at INCIDENT_TEMPER - 15
INCIDENT_COST = (3.0, 0.10)   # reputation lost: fixed + share of his fame

# Fans and depth chart
FAV_DEPTH = 0.75          # a fan favourite's edge, relative to fame's (substitutions.REP_DEPTH)
FAV_FLOOR = 50            # fan standing under which there is no edge
FAV_OWNERS = {"Meddler": 0.25, "Traditionalist": 0.10, "Win-at-All-Costs": -0.10}
NAME_MAX = 2.5           # most a name can count (x substitutions.REP_DEPTH = 10 CA points, about 5 OVR)
PATIENCE = 3.0            # grade points under his rating on recent tape at which half a name's edge is gone
SEATS = 60                # fan support under which a ticket-selling owner pushes harder for stars


def vis(pos):
    return VISIBILITY.get(pos, 0.9)


def _add(p, d):
    """Add a (fractional) change; the shown number moves when a whole point has built up."""
    x = (getattr(p, "rep_carry", 0.0) or 0.0) + d
    whole = int(x) if abs(x) >= 1 else 0
    if whole:
        p.reputation = int(max(1, min(100, p.reputation + whole)))
    p.rep_carry = x - whole


def label(rep):
    if rep >= 85:
        return "Household name"
    if rep >= 70:
        return "Star"
    if rep >= 55:
        return "Well known"
    if rep >= 40:
        return "Known around the league"
    if rep >= 25:
        return "Known to his fans"
    return "Little known"


# ── Years with the club and standing with its fans ───────────────────────────

def tenure(p):
    """Seasons with his current club, the one he is in (or about to start) included; 0 for a free agent."""
    if not p.team:
        return 0
    n, unbroken = 1, True
    for y in sorted(p.career, reverse=True):
        if p.career[y].get("team") != p.team:
            unbroken = False
            break
        n += 1
    before = getattr(p, "club_before", None)       # (club, seasons there before this league's records)
    if unbroken and before and before[0] == p.team:
        n += before[1]
    return n


def homegrown(p):
    d = p.draft
    return bool(d and d.get("team") == p.team)


def titles_with(p):
    """Titles he won while with his current club."""
    out = 0
    for y, a in p.awards:
        if a == "Champion" and p.career.get(y, {}).get("team") == p.team:
            out += 1
    return out


def fan_standing(p):
    """0-100: how his own club's fans see him (fame, years with them, drafted there, titles there)."""
    if not p.team:
        return 0
    t = tenure(p)
    v = p.reputation * 0.6 + 5.0 * min(t, 8) + (8.0 if homegrown(p) and t >= 2 else 0.0) \
        + 6.0 * min(2, titles_with(p))
    return int(max(0, min(100, v)))


def fan_favourite(p):
    return p.team is not None and tenure(p) >= 4 and fan_standing(p) >= 65


def fan_edge(p):
    s = fan_standing(p)
    return 0.0 if s <= FAV_FLOOR else min(1.0, (s - FAV_FLOOR) / (100.0 - FAV_FLOOR))


# ── What a name buys on the depth chart ──────────────────────────────────────

def coach_loyalty(c):
    """0-1: how much this head coach sticks with the players he has coached for years (0.5 = the usual)."""
    v = getattr(c, "loyalty", None)
    if v is None:
        r = random.Random(zlib.crc32(f"coach:loyal:{c.name}:{c.age}".encode()))
        v = round(min(1.0, max(0.0, r.gauss(0.5, 0.22) + (c.r("motivation") - 10) * 0.01)), 3)
        c.loyalty = v
    return v


def loyalty_label(c):
    v = coach_loyalty(c)
    if v >= 0.78:
        return "loyal to his veterans"
    if v <= 0.22:
        return "no favourites"
    return ""


def _owner(team):
    o = getattr(team, "owner", None)
    if o is None:
        return None
    import front_office as fo
    return fo.owner_type(o)


def star_mult(team):
    """Multiplier on fame's edge at this club (1.0 = the usual): head coach, owner, empty seats."""
    lean = benching.coach_star_lean(team.coach)
    push = benching.STAR_OWNERS.get(_owner(team), 0.0)
    if push > 0:
        push *= 1.0 + max(0.0, SEATS - getattr(team, "fan_support", SEATS)) / 80.0
    return max(0.0, 2.0 * (lean + push))


def loyal_mult(team, p):
    """Multiplier on a fan favourite's edge: the coach's loyalty to men he has coached, and the owner."""
    c = team.coach
    together = min(tenure(p), getattr(c, "team_seasons", 0) + 1)
    lean = coach_loyalty(c) * min(1.0, together / 4.0) + FAV_OWNERS.get(_owner(team), 0.0)
    return max(0.0, 2.0 * lean)


def patience(p):
    """1.0 while his tape is fine, falling toward 0 as it turns against him."""
    bad = max(0.0, -benching.tape(p))
    return 1.0 / (1.0 + (bad / PATIENCE) ** 2)


def name_weight(team, p):
    """0-~2.5: how much his name counts with this staff today (fame and fan standing, less as he struggles)."""
    w = sub.rep_edge(p.reputation) * star_mult(team)
    if p.team == team.abbr:
        w += FAV_DEPTH * fan_edge(p) * loyal_mult(team, p)
    return min(NAME_MAX, w) * patience(p)


def depth_credit(team, p):
    """CA points a CPU staff adds for a name (Team.depth_score)."""
    return sub.REP_DEPTH * name_weight(team, p)


# ── In season ────────────────────────────────────────────────────────────────

def weekly(lg, results, potw=()):
    """Buzz from this week's games: strong games add a little fame, poor ones take a little away."""
    import grades
    for res in results:
        for abbr in (res.home, res.away):
            for p in lg.teams[abbr].roster:
                line = res.player_stats.get(p.id)
                if not line or line.get("grade_n", 0) < BUZZ_MIN_SNAPS:
                    continue
                g = grades.grade_of(line)
                if g is None:
                    continue
                w = min(1.0, line["grade_n"] / (benching.FULL_GAME_KICK if p.position in ("K", "P")
                                                 else benching.FULL_GAME))
                d = BUZZ * vis(p.position) * (g - GAME_PAR) / GAME_STEP * w
                if d > 0:
                    d *= max(0.0, 1.0 - p.reputation / 120.0) * 1.6   # harder to add to a big name
                _add(p, d)
    for pid in potw:
        p = lg.find_player(pid)
        if p is not None:
            _add(p, POTW * vis(p.position))


def weekly_incidents(lg):
    """Now and then a player with a short fuse makes the news for the wrong reasons."""
    r = random.Random(zlib.crc32(f"incidents:{lg.year}:{lg.week}".encode()))
    for team in lg.teams.values():
        for p in team.roster:
            t = p.hidden.get("temperament", 50)
            if t >= INCIDENT_TEMPER:
                continue
            ch = INCIDENT_BASE * ((INCIDENT_TEMPER - t) / 15.0) ** 2
            if p.morale < 40:
                ch *= 1.5
            if r.random() >= ch:
                continue
            lost = INCIDENT_COST[0] + p.reputation * INCIDENT_COST[1]
            p.reputation = int(max(1, p.reputation - lost))
            p.morale = int(max(1, p.morale - 4))
            p.incidents = list(getattr(p, "incidents", None) or []) + [lg.year]
            import locker_room
            locker_room.on_incident(lg, team, p)
            if p.reputation >= 25 or team.abbr == lg.user_abbr:
                lg.add_news("Off the Field", f"{p.name} ({p.position}, {team.abbr}) is in the headlines for the "
                                             f"wrong reasons after an incident away from the field.", team.abbr)


# ── End of season ────────────────────────────────────────────────────────────

def honour_floor(p):
    v = sum(HONOUR_FLOOR.get(a, 0) for _y, a in p.awards)
    return min(FLOOR_MAX, v)


def season_target(rank, n, pos):
    """The standing a season deserves from its rank at the position (1 = best of n)."""
    q = (rank - 0.5) / max(1, n)
    return vis(pos) * min(TARGET_CAP, TARGET_BASE - TARGET_LOG * math.log(q))


def team_term(lg, abbr, p):
    if p.season_stats["gs"] < 8:
        return 0.0
    v = TEAM_WIN * (lg.standings[abbr].pct - 0.5)
    ex = lg.playoff_exit.get(abbr, -1)
    if ex >= 0:
        v += PLAYOFF_WIN * playoff_wins(lg, abbr)
    if lg.champion == abbr:
        v += TITLE
    return v


def playoff_wins(lg, abbr):
    n = 0
    for games in (getattr(lg, "playoff_results", None) or {}).values():
        for g in games:
            if g.winner == abbr:
                n += 1
    return n


def season_end(lg):
    """Move every player's fame part of the way toward what his season earned."""
    import awards as awards_mod
    by_pos = {}
    for t in lg.teams.values():
        for p in t.roster:
            by_pos.setdefault(p.position, []).append((p, t.abbr))
    for pos, group in by_pos.items():
        scored = sorted(group, key=lambda x: awards_mod.position_score(x[0], lg), reverse=True)
        n = len(scored)
        for i, (p, abbr) in enumerate(scored):
            rep = p.reputation + (getattr(p, "rep_carry", 0.0) or 0.0)
            if p.season_stats["gp"] < 4:
                new = rep * ABSENT_FADE
                p.rep_slump = 0
            else:
                target = season_target(i + 1, n, pos) + team_term(lg, abbr, p) * vis(pos)
                if target >= rep:
                    new = rep + UP_RATE * (target - rep)
                else:
                    slump = getattr(p, "rep_slump", 0) or 0
                    rate = min(DOWN_MAX, DOWN_RATE + SLUMP_RATE * slump)
                    new = rep + rate * (target - rep)
                p.rep_slump = (getattr(p, "rep_slump", 0) or 0) + 1 if target < rep - SLUMP_GAP else 0
            new = max(new, honour_floor(p))
            p.reputation = int(max(1, min(100, round(new))))
            p.rep_carry = 0.0
    for p in lg.free_agents:
        p.reputation = int(max(1, p.reputation * FA_FADE))
        p.rep_carry = 0.0


def fan_support_season(lg):
    """Fans come and go with winning and stars; each club drifts around its own market (Team.fan_base)."""
    for t in lg.teams.values():
        base = getattr(t, "fan_base", None)
        if base is None:
            base = t.fan_base = t.fan_support
        h = t.history[-3:]
        g = sum(x["w"] + x["l"] + x["t"] for x in h)
        pct = sum(x["w"] + 0.5 * x["t"] for x in h) / g if g else 0.5
        stars = sorted((p.reputation for p in t.roster), reverse=True)[:3]
        star = sum(stars) / len(stars) if stars else 50
        made = lg.playoff_exit.get(t.abbr, -1) >= 0
        target = base + 40.0 * (pct - 0.5) + (3.0 if made else 0.0) + 2.0 * playoff_wins(lg, t.abbr) \
            + (4.0 if lg.champion == t.abbr else 0.0) + (star - 70.0) * 0.2
        t.fan_support = int(max(1, min(100, round(t.fan_support + 0.3 * (target - t.fan_support)))))


# ── Draft prospects ──────────────────────────────────────────────────────────

def prospect_hype(lg, ranked):
    """Fame a draft class arrives with: draft-board talk for everyone, national fame for a few college stars."""
    r = random.Random(zlib.crc32(f"hype:{lg.year}:{len(ranked)}".encode()))
    for p in ranked:
        media = vis(p.position) * max(0.0, MEDIA_TOP - MEDIA_STEP * ((p.proj_rank or 999) - 1))
        p.reputation = int(max(p.reputation, min(60, media + r.gauss(0, 3))))
        p.college_honour = None
    # Awards follow college production, which follows talent loosely: the best college players are not always the best pros
    import college as college_mod
    pool = [p for p in ranked if p.proj_rank and p.proj_rank <= 160]

    def college(p):        # the best seasons on paper (college.py), not the best pros
        return COLLEGE_POS.get(p.position, 0.05) * college_mod.honour_score(p, r)
    weighted = sorted(pool, key=college, reverse=True)
    stars = weighted[:r.randint(*COLLEGE_STARS)]
    for i, p in enumerate(stars):
        lo, hi = POY_REP if i == 0 else STAR_REP
        p.reputation = max(p.reputation, r.randint(lo, hi))
        p.college_honour = "College Player of the Year" if i == 0 else "All-American"
    if stars:
        p = stars[0]
        lg.add_news("Draft", f"{p.name} ({p.position}, {p.college}), the College Player of the Year, "
                             f"enters the draft as its most famous name.", None)


def board_hype(team, p):
    """Draft-board points an owner who sells tickets adds for a famous prospect."""
    push = benching.STAR_OWNERS.get(_owner(team), 0.0)
    if push <= 0:
        return 0.0
    return 24.0 * push * sub.rep_edge(p.reputation)


# ── New leagues ──────────────────────────────────────────────────────────────

def seed_league(lg):
    """Starting fame for a new league's players (by rank at their position and years in the league),
    and the season each joined his club."""
    by_pos = {}
    for t in lg.teams.values():
        for p in t.roster:
            by_pos.setdefault(p.position, []).append(p)
            d = p.draft
            if d and d.get("team") == t.abbr:
                p.club_before = (t.abbr, max(0, p.years_pro))
            else:
                h = zlib.crc32(f"since:{p.id}:{p.name}".encode()) % 5
                p.club_before = (t.abbr, min(p.years_pro, h))
    for pos, group in by_pos.items():
        ranked = sorted(group, key=lambda p: -p.ca)
        n = len(ranked)
        for i, p in enumerate(ranked):
            seen = min(1.0, 0.35 + 0.13 * p.years_pro)          # fame takes a few seasons to build
            target = season_target(i + 1, n, pos) * seen
            p.reputation = int(max(1, min(95, round(0.65 * target + 0.35 * p.reputation))))
    for p in lg.free_agents:
        p.reputation = int(max(1, p.reputation * 0.8))
