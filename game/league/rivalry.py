"""
rivalry.py - which clubs can't stand each other, and who is going back to face his old one.

Rivalries (`League.rivals`, one entry per pair of clubs that has met):
  heat      0-100, shown as a word (LEVELS). Division opponents start with some of it, different for every pair
            and every league; everyone else starts cold. Close games, games between two good clubs, late division
            games and above all playoff meetings raise it.
  base      the history behind it. Each offseason the heat falls part of the way back to it, and it moves slowly
            toward the heat, so two clubs that keep meeting in January become rivals for a generation, and an old
            rivalry between clubs that stopped mattering cools.
  series    wins for each club and ties since the league's records began, playoff wins, last result, streak.

Going back (`Player.left`): how and when a player left his last club (traded, released, signed elsewhere). His
first game against it is pointed out before it and written about after it when he had a day. Head coaches the same.

Pace: replaying every NFL season since 2002 through this (from random traditions) gives Rams-Seahawks, Ravens-Steelers
and Bears-Packers as the fiercest in 2025, and Bills-Chiefs, Broncos-Patriots and 49ers-Packers outside the divisions.

Neither changes anything on the field. Real NFL numbers, 2013-2025: players against a club they left in the last
few years scored +0.2 fantasy points a game against their usual (standard error 0.3, 417 games), and division games
were as close as any other (11.4 against 11.6 points, favourites winning 67% of both). What a rivalry does change is
business: general managers ask more of a division rival, and CPU clubs rarely trade with one (front_office.py).
"""
import random
import zlib

from stats import fantasy_like_value, summary_line

BITTER, HEATED = 62, 47
LEVELS = ((BITTER, "Bitter rivals"), (HEATED, "Heated rivals"), (30, "Rivals"), (18, "Some history"))

START = (8.0, 50.0)            # a division pair's tradition when a league starts: at least, and up to this much more
GAME = 0.3                     # a meeting between division opponents
CLOSE = ((3, 2.2), (8, 0.8))   # ...decided by this many points or fewer
GOOD = 5.0                     # both clubs at .600 or better (from week GOOD_WEEK)
GOOD_WEEK, GOOD_PCT = 8, 0.6
RACE = 3.0                     # a division game in the last RACE_WEEKS weeks between clubs within a game of each other
RACE_WEEKS = 4
PLAYOFF = {"Championship Game": 30.0, "Conference Championship": 28.0}
PLAYOFF_OTHER = 21.0
OUTSIDE = 0.5                  # regular-season meetings of clubs from different divisions count this much
TITLE_RACE = 3.0               # the top two of a division finishing within a game of each other
COOL = 0.20                    # share of the heat above (or below) the base lost each offseason
BASE_PACE = 0.08               # how far the base follows the heat each offseason
BASE_FADE = (0.95, 20.0)       # ...and how much of its distance from this (0 for clubs in different divisions) it keeps

RETURN_YEARS = 2               # seasons after he left that going back still counts
RETURN_GRADE = 76              # a player good enough for people to care (front-office grade)
BIG_DAY = 15.0                 # fantasy-like value of a game worth a story


def key(a, b):
    return (a, b) if a < b else (b, a)


def same_division(lg, a, b):
    return lg.division_of(a) == lg.division_of(b)


def _fresh(lg, a, b):
    base = 0.0
    if same_division(lg, a, b):
        x, y = key(a, b)
        seed = f"rivals:{lg.name}:{lg.rival_since}:{x}:{y}:{lg.teams[x].fan_support}"
        r = random.Random(zlib.crc32(seed.encode()))           # never the sim's own numbers
        base = START[0] + START[1] * r.random() ** 1.5
    return {"heat": base, "base": base, "w": {a: 0, b: 0}, "t": 0, "po": {a: 0, b: 0}, "last": None, "streak": None}


def ensure(lg):
    """Old saves and new leagues: division pairs get their tradition, and this season's games so far are counted."""
    if lg.rival_since is not None:
        return
    lg.rival_since = lg.year
    for divs in lg.structure.values():
        for clubs in divs.values():
            for i, a in enumerate(clubs):
                for b in clubs[i + 1:]:
                    lg.rivals[key(a, b)] = _fresh(lg, a, b)
    for w in sorted(lg.results):
        for g in lg.results[w]:
            record(lg, g, old=True)
    for games in lg.playoff_results.values():
        for g in games:
            record(lg, g, old=True)


def pair(lg, a, b):
    ensure(lg)
    return lg.rivals.get(key(a, b))


def heat(lg, a, b):
    r = pair(lg, a, b)
    return r["heat"] if r else 0.0


def level(value):
    return next((name for floor, name in LEVELS if value >= floor), "")


def word(lg, a, b):
    """'Bitter rivals', 'Heated rivals', ... ('' when there is nothing between them)."""
    return level(heat(lg, a, b)) or ("Division opponents" if same_division(lg, a, b) else "")


# ── Games ────────────────────────────────────────────────────────────────────

def _gain(lg, res):
    a, b = res.home, res.away
    gap = abs(res.home_score - res.away_score)
    close = next((v for pts, v in CLOSE if gap <= pts), 0.0)
    if res.playoff:
        return PLAYOFF.get(res.playoff, PLAYOFF_OTHER) + close
    div = same_division(lg, a, b)
    v = (GAME if div else 0.0) + close
    ra, rb = lg.standings.get(a), lg.standings.get(b)
    if ra and rb:
        if res.week >= GOOD_WEEK and min(ra.pct, rb.pct) >= GOOD_PCT:
            v += GOOD
        if div and res.week > len(lg.schedule) - RACE_WEEKS and max(ra.pct, rb.pct) >= 0.5 and abs(ra.w - rb.w) <= 1:
            v += RACE
    return v if div else v * OUTSIDE


def record(lg, res, old=False):
    """One game: the series, and the feeling between the clubs. Changes nothing about the game."""
    if not old:
        ensure(lg)
    a, b = res.home, res.away
    k = key(a, b)
    r = lg.rivals.get(k)
    if r is None:
        r = lg.rivals[k] = _fresh(lg, a, b)
    v = _gain(lg, res)
    r["heat"] = min(100.0, r["heat"] + v * (1.0 - r["heat"] / 160.0))       # harder to raise the hotter it is
    w = res.winner
    if w is None:
        r["t"] += 1
        r["streak"] = None
    else:
        r["w"][w] += 1
        if res.playoff:
            r["po"][w] += 1
        n = r["streak"][1] if r["streak"] and r["streak"][0] == w else 0
        r["streak"] = (w, n + 1)
    hi, lo = max(res.home_score, res.away_score), min(res.home_score, res.away_score)
    r["last"] = (res.season if getattr(res, "season", None) else lg.year, res.playoff or f"week {res.week}", w, f"{hi}-{lo}")


def series_text(lg, a, b):
    """The all-time record as club a sees it: 'BUF lead 7-4', 'Level at 3-3', '' if they have not met."""
    r = pair(lg, a, b)
    if not r or not (r["w"][a] + r["w"][b] + r["t"]):
        return ""
    x, y, tie = r["w"][a], r["w"][b], f"-{r['t']}" if r["t"] else ""
    if x == y:
        return f"Level at {x}-{y}{tie}"
    lead = a if x > y else b
    return f"{lead} lead {max(x, y)}-{min(x, y)}{tie}"


def last_text(lg, a, b):
    """'BUF won 24-17 (week 3, 2031)' or ''."""
    r = pair(lg, a, b)
    if not r or not r["last"]:
        return ""
    year, when, w, score = r["last"]
    when = when if when.startswith("week") else when[0].upper() + when[1:]
    return (f"{w} won {score}" if w else f"A {score} tie") + f" ({when}, {year})"


def rivals_of(lg, abbr, floor=0.0):
    """[(club, entry)] of every club this one has history with, the fiercest first."""
    ensure(lg)
    out = [(k[1] if k[0] == abbr else k[0], r) for k, r in lg.rivals.items() if abbr in k and r["heat"] >= floor]
    return sorted(out, key=lambda x: -x[1]["heat"])


def season_end(lg):
    """The offseason: heat falls back toward the history between the clubs, and the history slowly catches up.
    Returns news as (club, text)."""
    ensure(lg)
    for conf, divs in lg.structure.items():
        for div in divs:
            one, two = lg.division_standings(conf, div)[:2]
            if one.w - two.w <= 1:
                r = lg.rivals[key(one.abbr, two.abbr)]
                r["heat"] = min(100.0, r["heat"] + TITLE_RACE)
    news = []
    for k, r in list(lg.rivals.items()):
        div = same_division(lg, *k)
        if not div and r["heat"] >= HEATED and not r.get("born"):
            r["born"] = lg.year
            a, b = (lg.teams[x] for x in k)
            news.append((lg.user_abbr if lg.user_abbr in k else k[0],
                         f"A rivalry has grown between the {a.full_name} and the {b.full_name}, who are not even in the "
                         f"same division: {_met(r)}."))
        r["base"] = max(0.0, r["base"] + BASE_PACE * (r["heat"] - r["base"]))
        rest = BASE_FADE[1] if div else 0.0
        r["base"] = rest + (r["base"] - rest) * BASE_FADE[0]
        r["heat"] += COOL * (r["base"] - r["heat"])
    return news


def _met(r):
    n = sum(r["po"].values())
    games = sum(r["w"].values()) + r["t"]
    return f"{games} meetings, {n} of them in the playoffs" if n else f"{games} meetings"


# ── Going back to an old club ─────────────────────────────────────────────────

HOW = {"trade": "traded him", "release": "released him", "walk": "lost him in free agency",
       "sheet": "let him go on an offer sheet"}


def note_left(lg, abbr, p, how):
    """A player leaves his club. Called before he is gone."""
    if p.ps or p.grade < RETURN_GRADE - 4:
        p.left = None
        return
    p.left = {"club": abbr, "year": lg.year, "how": how, "met": 0}


def going_back(lg, team, opp):
    """Healthy players of `team` good enough to talk about who left `opp` lately and have not faced it since."""
    out = []
    for p in team.roster:
        x = p.left
        if x and x["club"] == opp and not x["met"] and lg.year - x["year"] <= RETURN_YEARS and p.grade >= RETURN_GRADE \
                and not p.is_injured and not p.ps:
            out.append(p)
    return sorted(out, key=lambda p: -p.grade)


def coach_back(lg, team, opp):
    """The season this club's head coach last ran `opp`, when he was let go lately (else None)."""
    past = [h for h in team.coach.history if h[1] != team.abbr]
    if past and past[-1][1] == opp and lg.year - past[-1][0] <= RETURN_YEARS + 1 and team.coach.faced_old != opp:
        return past[-1][0]
    return None


def preview(lg, a, b):
    """What to know before a meets b: [line, ...], most important first."""
    lines = []
    feel = word(lg, a, b)
    series = series_text(lg, a, b)
    bits = [x for x in (feel, series and series + " all time", last_text(lg, a, b) and "last time " + last_text(lg, a, b)) if x]
    if bits:
        lines.append(" · ".join(bits))
    for team, opp in ((lg.teams[a], lg.teams[b]), (lg.teams[b], lg.teams[a])):
        for p in going_back(lg, team, opp.abbr)[:2]:
            lines.append(f"{p.position} {p.name} ({team.abbr}) faces the {opp.name} for the first time since they "
                         f"{HOW[p.left['how']]} in {p.left['year']}.")
        if coach_back(lg, team, opp.abbr):
            lines.append(f"{team.name} head coach {team.coach.name} faces the club he used to run.")
    return lines


def after_games(lg, results):
    """After a week or a playoff round: news about rivals, and about players and coaches who faced an old club."""
    ensure(lg)
    me = lg.user_abbr
    rows, back = [], []
    for res in results:
        a, b = res.home, res.away
        mine = me in (a, b)
        r = pair(lg, a, b)
        if r["heat"] >= (HEATED if mine else BITTER) and res.winner:
            w, x = res.winner, res.loser
            n = r["streak"][1]
            tail = series_text(lg, w, x)
            tail = f" {tail[0]}{tail[1:]} all time." if tail.startswith("Level") else f" {tail} all time." if tail else ""
            run = f", their {_nth(n)} win in a row over them" if n >= 3 else ""
            rows.append((1000 * mine + r["heat"],
                         f"The {lg.teams[w].name} beat their {word(lg, a, b).lower()} the {lg.teams[x].name}, "
                         f"{r['last'][3]}{run}.{tail}", me if mine else w))
        for abbr in (a, b):
            team, opp = lg.teams[abbr], lg.teams[res.opponent(abbr)]
            for p in team.roster:
                left = p.left
                if not left or left["club"] != opp.abbr or p.id not in res.player_stats:
                    continue
                first = not left["met"] and lg.year - left["year"] <= RETURN_YEARS
                left["met"] += 1
                line = res.player_stats[p.id]
                v = fantasy_like_value(line)
                if first and v >= BIG_DAY and p.grade >= RETURN_GRADE - 4:
                    back.append((1000 * mine + v,
                                 f"{p.position} {p.name} ({abbr}) had {summary_line(line, p.position)} in his first game "
                                 f"against the {opp.name}, who {HOW[left['how']]} in {left['year']}. "
                                 + _result(res, abbr), me if mine else abbr))
            if coach_back(lg, team, opp.abbr):
                team.coach.faced_old = opp.abbr
                if res.winner == abbr:
                    back.append((1000 * mine + 30, f"Head coach {team.coach.name} beat his old club: the {team.name} got "
                                                   f"past the {opp.name}, {r['last'][3]}.", me if mine else abbr))
    for items, most in ((rows, 1), (back, 2)):
        items.sort(key=lambda x: -x[0])
        for i, (score, text, abbr) in enumerate(items):
            if i < most or score >= 1000:
                lg.add_news("Rivalry", text, abbr)


def _result(res, abbr):
    mine, theirs = res.score_of(abbr), res.score_of(res.opponent(abbr))
    return f"His side {'won' if mine > theirs else 'lost' if mine < theirs else 'tied'} {max(mine, theirs)}-{min(mine, theirs)}."


def _nth(n):
    return {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth",
            9: "ninth", 10: "tenth"}.get(n, f"{n}th")
