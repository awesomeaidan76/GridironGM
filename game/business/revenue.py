"""
revenue.py — the league's money, and the salary cap it pays for. Plain data and small functions, no UI code.

Three streams, as shares of a typical season's total:
  national  60%  television and league deals, split evenly between the clubs
  gate      20%  tickets: 66% to the home club, 34% to the visitors' shared pool
  venue     20%  suites, sponsors, parking and food: the home club keeps it all

The players' share of the total (48.8%), less their benefits, divided by the number of clubs is the next
season's cap. So the cap is never on rails:
  * A television deal is fixed for 7 to 10 years with small raises. The money falls behind what the league is
    worth, and the next deal catches up in one jump.
  * Interest in the league (close games, scoring, famous players) moves slowly and decides what the next deal,
    the gate and the venues bring.
  * The economy wobbles, and once in a long while a season is badly disrupted: the cap falls, then recovers.
Growth averages the `cap_growth` setting over the long run.

Each club's gate and venue money follow its fans (`Team.fan_support`), so big markets are richer, but the even
split of the national money keeps the gap small.

`close_year` runs when a season ends: it books the money, sets the new cap and turns the cap year over (unused
room rolls over, less what the club fell short of the spending floor).
"""
import random
import zlib

from contracts import fmt_money
from settings import settings

MIX = {"national": 0.60, "gate": 0.20, "venue": 0.20}
PLAYERS_SHARE = 0.488
BENEFITS = 0.16                 # pensions, insurance and so on, as a share of the cap
VISITORS = 0.34                 # of the gate, pooled for visiting clubs
DEAL_YEARS = (7, 10)
DEAL_RAISE = 0.6                # yearly raise inside a deal, as a share of the league's growth
ECONOMY = (0.5, 0.012)          # how much of last year's economy stays, and its yearly noise
SHOCK = 0.012                   # chance a season is badly disrupted...
SHOCK_LOSS = (0.15, 0.35)       # ...and the share of gate and venue money it costs
INTEREST_RANGE = (0.85, 1.15)
INTEREST_PACE = 0.25            # how far interest moves toward this season's showing
FANS_WEIGHT = {"gate": 0.008, "venue": 0.016}    # local money for each point of fan support over the average
FLOOR, FLOOR_YEARS = 0.89, 4    # a club must spend this share of its caps over each four seasons


def _rng(lg, tag, year):
    who = "".join(t.owner.name for t in lg.teams.values() if t.owner)
    return random.Random(zlib.crc32(f"money:{tag}:{year}:{who}".encode()))


def _total_for(cap, clubs):
    """The league revenue a cap comes from."""
    return cap * (1.0 + BENEFITS) * clubs / PLAYERS_SHARE


def cap_for(total, clubs):
    return total * PLAYERS_SHARE / clubs / (1.0 + BENEFITS)


def _opening(years, g):
    """What a deal pays in its first season against the market, so that it is fair over its whole length."""
    return 1.0 + (1.0 - DEAL_RAISE) * g * (years - 1) / 2.0


def books(lg):
    """The league's money, worked back from its cap the first time (new leagues and old saves)."""
    b = lg.revenue
    if b and b["cap"] == lg.salary_cap:
        return b
    if b:                                    # the user changed the cap by hand: every stream scales with it
        k = lg.salary_cap / b["cap"]
        for key in ("local", "market"):
            b[key] *= k
        b["deal"]["pays"] *= k
        b["cap"] = lg.salary_cap
        return b
    r = _rng(lg, "start", lg.year)
    g = settings["cap_growth"]
    total = _total_for(lg.salary_cap, len(lg.teams))
    years = r.randint(*DEAL_YEARS)
    age = r.randint(1, years - 2)
    pays = total * MIX["national"]
    behind = _opening(years, g) * ((1.0 + DEAL_RAISE * g) / (1.0 + g)) ** age
    lg.revenue = {
        "cap": lg.salary_cap,
        "deal": {"start": lg.year - age, "years": years, "pays": pays},     # this season's payment
        "market": pays / behind,             # what a season of television is worth on the open market
        "local": total * (MIX["gate"] + MIX["venue"]),
        "interest": 1.0, "economy": 0.0, "history": [],
    }
    return lg.revenue


# ── How the season went ───────────────────────────────────────────────────────

def showing(lg):
    """How watchable the season was, around 1.0: close games, scoring and famous players."""
    games = [g for wk in lg.results.values() for g in wk]
    margins = [abs(g.home_score - g.away_score) for g in games]
    points = [g.home_score + g.away_score for g in games]
    if not margins:
        return 1.0
    close = sum(m <= 8 for m in margins) / len(margins)
    scoring = sum(points) / len(points) / 2.0
    fame = sorted((p.reputation for t in lg.teams.values() for p in t.roster), reverse=True)[:25]
    v = 1.0 + (close - 0.45) * 0.8 + (scoring - 23.2) * 0.015 + (sum(fame) / len(fame) - 90.0) * 0.004   # typical seasons
    return max(INTEREST_RANGE[0], min(INTEREST_RANGE[1], v))


def split(lg, national, local):
    """Each club's money for a season: {abbr: {"national", "gate", "venue", "total"}}."""
    n = len(lg.teams)
    fans = {a: t.fan_support for a, t in lg.teams.items()}
    avg = sum(fans.values()) / n
    out = {a: {"national": national / n} for a in lg.teams}
    for stream, weight in FANS_WEIGHT.items():
        pot = local * MIX[stream] / (MIX["gate"] + MIX["venue"])
        pull = {a: max(0.3, 1.0 + (f - avg) * weight) for a, f in fans.items()}
        whole = sum(pull.values())
        for a in out:
            out[a][stream] = pot * pull[a] / whole
    pool = sum(c["gate"] for c in out.values()) * VISITORS / n
    for c in out.values():
        c["gate"] = c["gate"] * (1.0 - VISITORS) + pool
        c["total"] = c["national"] + c["gate"] + c["venue"]
    return out


def richness(lg, team):
    """The club's income against the average club's, last season (1.0 = average)."""
    totals = [t.income["total"] for t in lg.teams.values() if t.income]
    return team.income["total"] / (sum(totals) / len(totals)) if team.income and totals else 1.0


# ── The new cap ───────────────────────────────────────────────────────────────

def set_cap(lg):
    """Book the season that just ended and set the cap of the next one."""
    b = books(lg)
    g = settings["cap_growth"]
    r = _rng(lg, "season", lg.year)
    old = lg.salary_cap
    b["interest"] += INTEREST_PACE * (showing(lg) - b["interest"])
    b["economy"] = b["economy"] * ECONOMY[0] + r.gauss(0, ECONOMY[1])
    shock = r.uniform(*SHOCK_LOSS) if r.random() < SHOCK else 0.0
    health = b["interest"] * (1.0 + b["economy"])
    national, local = b["deal"]["pays"], b["local"] * health * (1.0 - shock)
    money = split(lg, national, local)
    for a, t in lg.teams.items():
        t.income = {k: int(v) for k, v in money[a].items()}

    # Next season: a year of growth, and a new television deal when the old one has run out
    b["market"] *= 1.0 + g
    b["local"] *= 1.0 + g
    deal, signed = b["deal"], None
    if lg.year + 1 >= deal["start"] + deal["years"]:
        years = r.randint(*DEAL_YEARS)
        pays = b["market"] * _opening(years, g) * health
        signed = pays / deal["pays"] - 1.0
        b["deal"] = {"start": lg.year + 1, "years": years, "pays": pays}
    else:
        deal["pays"] *= 1.0 + DEAL_RAISE * g
    # The league expects local money to grow from what it has just seen; a disrupted year is only half believed to pass
    expected = b["deal"]["pays"] + b["local"] * health * (1.0 - shock)
    cap = int(round(cap_for(expected, len(lg.teams)), -5))
    change = cap / old - 1.0
    b["history"].append({"year": lg.year, "national": int(national), "local": int(local),
                         "total": int(national + local), "cap": old, "next": cap})
    b["history"] = b["history"][-60:]
    b["cap"] = lg.salary_cap = cap
    lg.cap_year = lg.year + 1
    if signed is not None:
        lg.add_news("League", f"The league signs a new {b['deal']['years']}-year television deal worth "
                              f"{fmt_big(b['deal']['pays'])} a season, {'up' if signed >= 0 else 'down'} "
                              f"{abs(signed) * 100:.0f}% on the old one")
    why = ("after a badly disrupted season emptied the stadiums" if shock else
           "as the new television money arrives" if signed is not None and signed > 0.05 else
           "with interest in the league high" if b["interest"] > 1.05 else
           "with interest in the league down" if b["interest"] < 0.95 else "on steady league revenue")
    lg.add_news("League", f"The {lg.cap_year} salary cap is set at {fmt_money(cap)}, "
                          f"{'up' if change >= 0 else 'down'} {abs(change) * 100:.1f}% {why}")
    return cap


def project(lg, n):
    """Expected caps from the current cap year on: known television raises, average growth for the rest."""
    b = books(lg)
    g = settings["cap_growth"]
    lead = getattr(lg, "cap_year", None) or lg.year
    pays, start, years, market, local = b["deal"]["pays"], b["deal"]["start"], b["deal"]["years"], b["market"], b["local"]
    out = [lg.salary_cap]
    for k in range(1, n):
        market *= 1.0 + g
        local *= 1.0 + g
        if lead + k >= start + years:
            start, years = lead + k, sum(DEAL_YEARS) // 2
            pays = market * _opening(years, g) * b["interest"]
        else:
            pays *= 1.0 + DEAL_RAISE * g
        out.append(int(cap_for(pays + local * b["interest"], len(lg.teams))))
    return out


def fmt_big(v):
    return f"${v / 1e9:.1f}B" if v >= 1e9 else fmt_money(int(v))


# ── The cap year turns over ───────────────────────────────────────────────────

def floor_gap(lg, team):
    """What the club still has to spend this season to reach the floor of its four-year window (0 = nothing)."""
    done = team.spending[-(len(team.spending) % FLOOR_YEARS):] if len(team.spending) % FLOOR_YEARS else []
    if len(done) < FLOOR_YEARS - 1:
        return 0
    need = FLOOR * (sum(c for _s, c in done) + lg.salary_cap)
    return int(max(0, need - sum(s for s, _c in done) - (team.payroll - team.dead_cap)))


def close_year(lg):
    """The season is over: book what every club spent, set the new cap, roll unused room over."""
    old = lg.salary_cap
    for t in lg.teams.values():
        short = floor_gap(lg, t)
        room = max(0, t.cap_space(old))
        t.spending = (list(t.spending) + [(int(t.payroll - t.dead_cap), int(old))])[-FLOOR_YEARS * 3:]
        t.cap_carry = int(max(0, room - short))
        if short and t.abbr == lg.user_abbr:
            lg.add_news("League", f"You spent less than {FLOOR * 100:.0f}% of the cap over the last {FLOOR_YEARS} seasons. "
                                  f"{fmt_money(short)} goes to your players and can't be rolled over.", t.abbr)
        t.dead_cap, t.dead_next = t.dead_next, 0
        t.june_cuts = 0
    set_cap(lg)
