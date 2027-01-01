"""
crowd.py — home crowds, rest and travel: what decides how much playing at home is worth.

Each club has a home atmosphere (`Team.crowd`, 0-100) that rises and fades with its results, around a
stadium tradition of its own (`Team.crowd_tradition`, hidden) that itself moves slowly, so a long good run
can make a quiet stadium loud for good and a long bad one can quieten a famous one.

Game day (`venue`):
  loudness  = atmosphere + this season's form (after a few games) + a playoff game
  factor    = 1 + LOUD_WEIGHT x (loudness - the league's average) / 50, kept within FACTOR_RANGE.
              It scales the home edge (the engine's game-day form shift) and, a little, how much more
              often the visiting offense jumps or runs out the play clock (false starts, delays) while the
              home offense jumps less; the two even out, so the league's flag count stays where it was.
  rest      = a club coming off a bye (or a first-round playoff bye) is a little fresher and better
              prepared; how much depends on the head coach's adaptability (his game planning).
  travel    = a small cost for the visitors per time zone crossed.

Measured on every NFL regular-season game from 1999 to 2025 (nflverse), adjusted for how good both teams
were: home teams won 56.1% by 2.2 points (53.9% by 2.1 since 2021, 50.4% by 0.1 in 2020 without crowds).
A bye was worth 1.4 points and a time zone 0.1. The home edge grew with the last three seasons' record.
Roofs added nothing and division games had a slightly smaller edge, so neither makes a crowd louder here.
Top-division college conference games agree: 55.9% by 2.8 points (2002-2025). `tools/crowd_probe.py` compares.

Every effect sits under the Match Engine's "Home field advantage" switch and "Home field strength"
slider, except rest, which is not home field.
"""
import random
import zlib

from settings import settings

# Time zones from the East (0) by home city, for travel
ZONE = {"DET": 0, "MIN": 1, "PIT": 0, "CLE": 0, "HOU": 1, "NOL": 1, "MIA": 0, "JAX": 0, "PHI": 0, "NYS": 0,
        "BOS": 0, "WAS": 0, "DAL": 1, "LVG": 3, "LAC": 3, "DEN": 2, "CHI": 1, "GBY": 1, "MIL": 1, "IND": 0,
        "NAS": 1, "ATL": 0, "CHA": 0, "TAM": 0, "NWK": 0, "BAL": 0, "RIC": 0, "BUF": 0, "SFO": 3, "SEA": 3,
        "PHX": 2, "SDG": 3}

TRADITION = (50.0, 13.0)       # stadium traditions: mean and spread when a league starts
FANS_WEIGHT = 0.35             # atmosphere points per point of fan support over the league's average
WIN_WEIGHT = 50.0              # ...per unit of recent winning percentage over .500 (last three seasons)
RECENT = (0.5, 0.3, 0.2)       # weights of the last three seasons
PLAYOFF_BONUS = 4.0            # a playoff season
PLAYOFF_WIN = 2.0              # ...each playoff win
TITLE_BONUS = 3.0
PACE = 0.35                    # how far atmosphere moves toward its target each offseason
TRADITION_PACE = 0.06          # how far the tradition follows the atmosphere each offseason

SEASON_FORM = 16.0             # game-day loudness per unit of this season's winning percentage over .500...
SEASON_FULL = 6                # ...at full weight after this many games
PLAYOFF = 8.0                  # a home playoff game
LOUD_WEIGHT = 0.6
FACTOR_RANGE = (0.5, 1.6)

NOISE_FLAGS = (0.025, 0.10)    # visiting offense's extra pre-snap flags in an average stadium, and per unit of factor over 1
                               # (the home offense has as many fewer). NFL play-by-play: visitors only 4-5% more
REST_FORM = 0.35               # game-day form for a club off a bye (x 0.6-1.4 by coach adaptability)
TRAVEL_FORM = 0.035            # visitors' game-day form lost per time zone crossed

LABELS = ((85, "Deafening"), (70, "Very loud"), (55, "Loud"), (40, "Lively"), (25, "Subdued"), (0, "Quiet"))


def label(value):
    for floor, name in LABELS:
        if value >= floor:
            return name
    return LABELS[-1][1]


def ensure(lg):
    """Give every club a tradition and an atmosphere (new leagues, and old saves the first time)."""
    teams = list(lg.teams.values())
    if all(getattr(t, "crowd", None) is not None for t in teams):
        return
    fans = sum(t.fan_support for t in teams) / max(1, len(teams))
    for t in teams:
        if getattr(t, "crowd_tradition", None) is None:
            r = random.Random(zlib.crc32(f"crowd:{t.abbr}:{lg.year}".encode()))   # never the sim's own numbers
            t.crowd_tradition = max(15.0, min(90.0, r.gauss(*TRADITION)))
        if getattr(t, "crowd", None) is None:
            t.crowd = _clip(t.crowd_tradition + FANS_WEIGHT * (t.fan_support - fans) + WIN_WEIGHT * (_recent(t) - 0.5))


def _clip(v, lo=1.0, hi=99.0):
    return max(lo, min(hi, v))


def _recent(t):
    """Weighted winning percentage over the last three seasons (.500 with no history)."""
    h = list(t.history[-3:])[::-1]
    num = den = 0.0
    for w, x in zip(RECENT, h):
        g = x["w"] + x["l"] + x["t"]
        if g:
            num += w * (x["w"] + 0.5 * x["t"]) / g
            den += w
    return num / den if den else 0.5


def season_end(lg):
    """The offseason: atmosphere moves toward what the club's fans have seen, the tradition follows slowly.
    Run after fan support has moved (reputation.fan_support_season). Returns news lines."""
    ensure(lg)
    import reputation
    teams = list(lg.teams.values())
    fans = sum(t.fan_support for t in teams) / max(1, len(teams))
    before = {t.abbr: t.crowd for t in teams}
    rank_before = _ranks(before)
    for t in teams:
        made = lg.playoff_exit.get(t.abbr, -1) >= 0
        target = t.crowd_tradition + FANS_WEIGHT * (t.fan_support - fans) + WIN_WEIGHT * (_recent(t) - 0.5) \
            + (PLAYOFF_BONUS if made else 0.0) + PLAYOFF_WIN * reputation.playoff_wins(lg, t.abbr) \
            + (TITLE_BONUS if lg.champion == t.abbr else 0.0)
        t.crowd = _clip(t.crowd + PACE * (target - t.crowd))
        t.crowd_tradition = _clip(t.crowd_tradition + TRADITION_PACE * (t.crowd - t.crowd_tradition), 10.0, 95.0)
    rank_after = _ranks({t.abbr: t.crowd for t in teams})
    news = []
    for t in teams:
        a, b, ra, rb = before[t.abbr], t.crowd, rank_before[t.abbr], rank_after[t.abbr]
        user = t.abbr == lg.user_abbr
        if rb <= 5 and ra > 8:
            news.append((t.abbr, f"{t.full_name} fans have made their stadium one of the hardest places in the "
                                 f"league to play: the home crowd is now {label(b).lower()}."))
        elif ra <= 8 and rb > 12:
            news.append((t.abbr, f"The home crowd of the {t.full_name} has gone quiet after the club's recent "
                                 f"struggles."))
        elif user and abs(b - a) >= 4:
            news.append((t.abbr, f"Your home atmosphere {'rose' if b > a else 'fell'} this offseason, to "
                                 f"{round(b)}/100 ({label(b).lower()}, {_nth(rb)} in the league)."))
    return news


def _ranks(values):
    order = sorted(values, key=lambda a: -values[a])
    return {a: i + 1 for i, a in enumerate(order)}


def _nth(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def rating(lg, team):
    """A club's home atmosphere, 0-100 (shown on its page)."""
    ensure(lg)
    return team.crowd


def ordinal(n):
    return _nth(n)


def rank(lg, team):
    ensure(lg)
    return _ranks({t.abbr: t.crowd for t in lg.teams.values()})[team.abbr]


def _season_pct(lg, abbr):
    rec = lg.standings.get(abbr) if getattr(lg, "standings", None) else None
    if rec is None or not rec.games:
        return 0.5, 0
    return rec.pct, rec.games


def loudness(lg, home, playoff=False):
    """How loud it is at home's stadium today, 0-100."""
    ensure(lg)
    t = lg.teams[home]
    v = t.crowd
    pct, g = _season_pct(lg, home)
    v += SEASON_FORM * (pct - 0.5) * min(1.0, g / SEASON_FULL)
    if playoff:
        v += PLAYOFF
    return _clip(v, 0.0, 100.0)


def _average(lg):
    """The league's average regular-season loudness (what the flat home edge used to stand for)."""
    return sum(t.crowd for t in lg.teams.values()) / max(1, len(lg.teams))


def rested(lg, abbr, playoff=False):
    """Is this club coming off a bye? (A regular-season bye week, or a first-round playoff bye.)"""
    if playoff:
        return abbr in (getattr(lg, "playoff_rested", None) or ())
    w = lg.week
    if w <= 0 or w > len(lg.schedule):
        return False
    return all(abbr not in g for g in lg.schedule[w - 1])


def venue(lg, home, away, playoff=False, neutral=False):
    """Everything about where and when this game is played that the engine needs."""
    ensure(lg)
    out = {"loud": None, "label": None, "factor": 1.0, "zones": 0,
           "rest": int(rested(lg, home, playoff)) - int(rested(lg, away, playoff)),
           "rested": [a for a in (home, away) if rested(lg, a, playoff)]}
    if neutral:
        return out
    loud = loudness(lg, home, playoff)
    f = 1.0 + LOUD_WEIGHT * (loud - _average(lg)) / 50.0
    out.update(loud=round(loud, 1), label=label(loud), factor=max(FACTOR_RANGE[0], min(FACTOR_RANGE[1], f)),
               zones=abs(ZONE.get(home, 0) - ZONE.get(away, 0)))
    return out


# ── What the engine reads (plain functions for the port) ────────────────────

def form_shift(venue_info, is_home, coach_adaptability):
    """Game-day form from rest and travel for one side (home field itself is scaled by `factor`)."""
    if not venue_info:
        return 0.0
    f = 0.0
    me = venue_info.get("rest", 0) if is_home else -venue_info.get("rest", 0)
    if me > 0:
        f += REST_FORM * (0.6 + 0.8 * max(0.0, min(20.0, coach_adaptability)) / 20.0)
    if not is_home and settings["home_field_advantage"]:
        f -= TRAVEL_FORM * min(3, venue_info.get("zones", 0)) * settings["home_field_strength"]
    return f


def noise_flags(venue_info, offense_is_home):
    """Multiplier on the offense's pre-snap flags (false starts, delays) from the crowd."""
    if not venue_info or venue_info.get("loud") is None or not settings["home_field_advantage"]:
        return 1.0
    k = (NOISE_FLAGS[0] + NOISE_FLAGS[1] * (venue_info.get("factor", 1.0) - 1.0)) * settings["home_field_strength"]
    return 1.0 - k if offense_is_home else 1.0 + k
