"""
season_form.py - the season a man is having (plain data and small functions, no UI).

On top of game-day form, every player carries one number through a season: a little up or down for most, and
for a few a career year, the season everything comes together. Nobody can tell in August who it will be: it is
as likely for a quiet veteran as for a star. It is gone the next spring, and the average over all players is
zero, so the league's level doesn't move, only who stands out.

Points are attribute points, added to his form in every game (engine.GameSim._build_form).
"""
import random

CAREER_YEAR = 0.04          # share of players who have a career year: about one starter a club
CAREER_LIFT = (7.0, 11.0)   # attribute points it is worth to an ordinary starter
ROOM = (76.0, 20.0, 0.6)    # the closer to the top a man already is, the less there is to add: from this grade, over
                            # this many points, down to 60% less
# a quarterback lifts everyone around him and a lead back has the ball 25 times a game, so theirs counts for less
POS_LIFT = {"QB": 0.6, "RB": 0.75}
ORDINARY_SD = 1.5           # everyone else's season
NEWS_WEEK = 6               # games played before the papers notice
NEWS_A_WEEK = 1

# {position: (stat, words, how many of the league's leaders are worth a story)}
STORY = {
    "QB": ("pass_yds", "{v:,.0f} passing yards", 6),
    "RB": ("rush_yds", "{v:,.0f} rushing yards", 6),
    "WR": ("rec_yds", "{v:,.0f} receiving yards", 8),
    "TE": ("rec_yds", "{v:,.0f} receiving yards", 20),
    "EDGE": ("sacks", "{v:g} sacks", 8),
    "DT": ("sacks", "{v:g} sacks", 12),
    "LB": ("tkl_solo", "{v:g} solo tackles", 4),
    "CB": ("def_int", "{v:g} interceptions", 5),
    "S": ("def_int", "{v:g} interceptions", 5),
}


def draw(rng=random):
    """(points, is it a career year) for one player's season."""
    if rng.random() < CAREER_YEAR:
        return rng.uniform(*CAREER_LIFT), True
    mean = -CAREER_YEAR * sum(CAREER_LIFT) / 2.0 / (1.0 - CAREER_YEAR)
    return rng.gauss(mean, ORDINARY_SD), False


def room(p):
    """Share of a career year's lift a man of this ability can use."""
    lo, span, cut = ROOM
    return (1.0 - cut * max(0.0, min(1.0, (p.play_grade - lo) / span))) * POS_LIFT.get(p.position, 1.0)


def points(p, year):
    """His season's form in attribute points; drawn the first time he plays in a season."""
    sf = p.season_form
    if sf is None or sf[0] != year:
        pts, special = draw()
        sf = p.season_form = (year, round(pts * room(p) if special else pts, 2), special)
    return sf[1]


def career_year(p, year):
    sf = p.season_form
    return bool(sf and sf[0] == year and sf[2])


def weekly_news(lg):
    """The papers notice a man having the season of his life once his numbers are among the league's best."""
    if lg.week + 1 < NEWS_WEEK:
        return
    told = lg.career_year_news
    if told.get("year") != lg.year:
        told = lg.career_year_news = {"year": lg.year, "ids": []}
    men = [p for t in lg.teams.values() for p in t.roster if p.season_stats.get("gp", 0)]
    found = []
    for pos, (stat, words, top) in STORY.items():
        ranked = sorted((p.season_stats.get(stat, 0) for p in men), reverse=True)
        floor = ranked[min(top, len(ranked)) - 1] if ranked else 0
        for p in men:
            v = p.season_stats.get(stat, 0)
            if p.position == pos and v > 0 and v >= floor and p.id not in told["ids"] and career_year(p, lg.year):
                found.append((sum(x <= v for x in ranked), p, words.format(v=v)))
    found.sort(key=lambda x: (-x[0], x[1].id))
    for _, p, what in found[:NEWS_A_WEEK]:
        told["ids"].append(p.id)
        lg.add_news("Performance", f"{p.name} ({p.position}, {p.team}) is having the season of his life: "
                                   f"{what} in {p.season_stats['gp']} games.", p.team)
