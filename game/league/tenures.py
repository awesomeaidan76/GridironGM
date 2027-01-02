"""
How long the head coaches and general managers of a new league have been in their jobs.

Real leagues are never all new men: most coaches are in their first three seasons, and a few have been with their
club for ten or more. COACH and GM below are chances by completed seasons with the club, between the NFL's
(footballperspective.com 2017, profootballrumors.com 2022 and 2025, owners who act as GM left out) and where the
game's own leagues settle after ten seasons (tools/coach_probe.py): coaches average about 4, GMs about 5
and a little more once the league is under way.

The longest stays go to the better men on the better rosters, loosely, with the winning records, ages and
reputations such stays need. Uses its own random numbers, so the rest of a seed's league is unchanged.
"""
import random
import zlib

#          0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15  16  17  18  19  20
COACH = [165, 165, 140, 100, 80, 65, 60, 50, 35, 30, 25, 25, 15, 12, 12, 8, 7, 5, 0, 0, 0]
GM = [135, 135, 120, 105, 90, 68, 58, 50, 44, 32, 28, 24, 19, 16, 15, 12, 10, 8, 6, 4, 3]
ROSTER_W = 0.6               # how much a club's roster counts next to the man's own quality...
LUCK = 1.3                   # ...and how much is chance (both in spreads of the man's quality)
FIRST_JOB_AGE = 34           # nobody starts younger than this


def _rng(lg, what):
    return random.Random(zlib.crc32(f"{what}:{lg.year}:{'|'.join(t.coach.name for t in lg.teams.values())}".encode()))


def _ranks(values):
    """Each value's standing among the others, -1 (lowest) to 1 (highest)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    for place, i in enumerate(order):
        out[i] = 2.0 * place / max(1, len(values) - 1) - 1.0
    return out


def _draw(rng, table, teams, quality):
    """A tenure for every club, longer ones leaning to good men on good rosters."""
    stays = sorted(rng.choices(range(len(table)), weights=table, k=len(teams)))
    q, r = _ranks(quality), _ranks([t.overall for t in teams])
    score = [q[i] + ROSTER_W * r[i] + rng.gauss(0, LUCK) for i in range(len(teams))]
    out = [0] * len(teams)
    for stay, i in zip(stays, sorted(range(len(teams)), key=lambda i: score[i])):
        out[i] = stay
    return out


def _record(rng, seasons, stay):
    """(wins, losses) over `seasons`; only men who win are kept for long."""
    games = seasons * 17
    wins = int(round(games * max(0.34, min(0.66, rng.gauss(0.47 + 0.01 * min(stay, 12), 0.05)))))
    return wins, games - wins


def seed_coaches(lg):
    rng = _rng(lg, "coach stays")
    teams = list(lg.teams.values())
    for t, stay in zip(teams, _draw(rng, COACH, teams, [t.coach.overall for t in teams])):
        c = t.coach
        c.team_seasons = stay
        if c.seasons < stay:
            c.reputation = int(min(95, c.reputation + (stay - c.seasons) * 1.2))
            c.seasons = stay
        c.career_wins, c.career_losses = _record(rng, c.seasons, stay)
        c.age = max(c.age, FIRST_JOB_AGE + c.seasons + rng.randint(0, 6))


def seed_gms(lg, teams):
    """The general managers of `teams`, all just made by front_office.ensure."""
    rng = _rng(lg, "GM stays")
    for t, stay in zip(teams, _draw(rng, GM, teams, [t.gm.judgement for t in teams])):
        g = t.gm
        before = g.career_seasons - g.seasons            # with other clubs
        g.seasons, g.hired = stay, lg.year - stay
        g.career_seasons = stay + before
        g.club_wins, g.club_losses = _record(rng, stay, stay)
        w, l = _record(rng, before, 0)
        g.wins, g.losses = g.club_wins + w, g.club_losses + l
        g.reputation = int(max(5, min(95, g.reputation + stay * 1.2)))
        g.age = max(g.age, FIRST_JOB_AGE + g.career_seasons + rng.randint(0, 6))
