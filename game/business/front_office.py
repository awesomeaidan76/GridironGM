"""
front_office.py — the brains of every CPU front office.

No UI code. Each club has three people who shape its roster:

  * The OWNER sets the budget and the mood: how much he spends, how long he
    waits, how high the bar is and how much he meddles. He hires and fires.
  * The GENERAL MANAGER has a personality: a set of traits (patience, appetite
    for risk, how often he deals, analytics vs. old-school, youth vs.
    veterans, cap discipline, loyalty, stars vs. depth, best-player vs. need,
    trenches, defense vs. offense, how hard he bargains) plus judgement - how
    good he is at it, which is separate from his style. Every GM comes from
    an archetype ("Draft-and-Develop Builder", "Win-Now Aggressor", ...) with
    his own twist on it.
  * The HEAD COACH has a style (players' coach, disciplinarian, teacher ...)
    and a level of trust in young players.

Every offseason (and again before the trade deadline) the GM chooses a PLAN
for the club - All-In, Contend, Last Dance, Playoff Push, Stay the Course,
Retool, Youth Movement, Rebuild, Tank or Cap Reset - from where the roster
stands, its age, its quarterback, its cap sheet, the owner's mandate and his
own personality. Plans stick for a while (a rebuild isn't abandoned after one
good month). The plan and the personality feed one valuation that every
decision uses: trades, draft boards, free agency, re-signings and depth
charts.

GMs remember how their picks turned out and trust positions where they have
hit, distrust ones where they have missed. Owners fire GMs and coaches who
miss the mark (patient owners wait longer); new hires tend to be unlike the
man they replace, and copy whatever front offices have been winning titles -
so front-office fashions come and go on their own over the decades.

Everything here is plain tables and small functions so it ports cleanly.
"""
import math
import random
import zlib

import names
import scheme_ovr
from settings import settings

# ── GM personality ────────────────────────────────────────────────────────────

TRAITS = ("patience", "risk", "activity", "analytics", "youth", "cap_disc", "loyalty", "stars",
          "bpa", "trenches", "defense", "hardness")

TRAIT_INFO = {
    # key: (low label, high label, what it does)
    "patience":  ("Impatient", "Patient",
                  "How far ahead he plans. Patient GMs value picks and young players and will sit "
                  "through a rebuild; impatient ones want results this year."),
    "risk":      ("Cautious", "Gambler",
                  "Appetite for boom-or-bust moves: trading up, drafting upside over polish, betting "
                  "on injured or raw players."),
    "activity":  ("Quiet", "Wheeler-dealer",
                  "How often he makes trades and chases free agents."),
    "analytics": ("Old-school", "Analytics-driven",
                  "Reads the league's current numbers when valuing positions, trades down, avoids "
                  "paying running backs and off-ball linebackers; old-school GMs trust traditional "
                  "values and what used to win."),
    "youth":     ("Trusts veterans", "Youth-focused",
                  "Premium on young players versus proven veterans."),
    "cap_disc":  ("Spends freely", "Cap-disciplined",
                  "Keeps money in reserve and avoids big contracts, or pushes the cap to the limit."),
    "loyalty":   ("Unsentimental", "Loyal",
                  "Keeps and re-signs his own players, rarely trades them."),
    "stars":     ("Builds depth", "Star-chaser",
                  "Consolidates resources into a few stars, or spreads them across a deep roster."),
    "bpa":       ("Drafts for need", "Best player available",
                  "On draft day: take the highest player on the board or fill the biggest hole."),
    "trenches":  ("Skill-position focus", "Builds the trenches",
                  "Extra value on linemen on both sides of the ball."),
    "defense":   ("Offense-first", "Defense-first",
                  "Which side of the ball he invests in."),
    "hardness":  ("Easy to deal with", "Hard bargainer",
                  "How much extra he demands before saying yes to a trade."),
}

# Archetype: (description, base traits, how common)
GM_ARCHETYPES = {
    "Analytics Disruptor": (
        "Trusts the numbers. Trades down for extra picks, lets mid-priced veterans walk for "
        "compensatory picks, won't pay running backs, and hires aggressive 4th-down coaches.",
        dict(patience=0.70, risk=0.45, activity=0.75, analytics=0.92, youth=0.65, cap_disc=0.80,
             loyalty=0.30, stars=0.45, bpa=0.80, trenches=0.50, defense=0.50, hardness=0.65), 1.0),
    "Draft-and-Develop Builder": (
        "Builds through the draft, re-signs his own, barely touches free agency and is happy to "
        "wait for young players to grow.",
        dict(patience=0.90, risk=0.40, activity=0.30, analytics=0.55, youth=0.82, cap_disc=0.82,
             loyalty=0.78, stars=0.40, bpa=0.82, trenches=0.55, defense=0.50, hardness=0.55), 1.3),
    "Win-Now Aggressor": (
        "Picks are for trading. Chases stars, pushes the cap to the limit and lives for this "
        "season's title run.",
        dict(patience=0.12, risk=0.80, activity=0.90, analytics=0.50, youth=0.22, cap_disc=0.18,
             loyalty=0.40, stars=0.92, bpa=0.40, trenches=0.45, defense=0.50, hardness=0.40), 1.0),
    "Old-School Football Man": (
        "Football is won up front. Builds the lines, values toughness and veterans, drafts the "
        "player he can see on tape and doesn't care what the spreadsheets say.",
        dict(patience=0.55, risk=0.35, activity=0.40, analytics=0.12, youth=0.38, cap_disc=0.55,
             loyalty=0.65, stars=0.45, bpa=0.45, trenches=0.88, defense=0.62, hardness=0.55), 1.2),
    "Wheeler-Dealer": (
        "Never stops working the phones. More trades than anyone, creative with the cap, always "
        "looking to buy low and sell high.",
        dict(patience=0.50, risk=0.65, activity=1.00, analytics=0.62, youth=0.50, cap_disc=0.40,
             loyalty=0.22, stars=0.60, bpa=0.55, trenches=0.50, defense=0.50, hardness=0.60), 0.9),
    "Moneyball Value Hunter": (
        "Hates overpaying. Hunts bargains in the middle of free agency, avoids big contracts and "
        "spreads money across a deep roster.",
        dict(patience=0.62, risk=0.40, activity=0.62, analytics=0.78, youth=0.58, cap_disc=0.95,
             loyalty=0.35, stars=0.18, bpa=0.65, trenches=0.50, defense=0.50, hardness=0.75), 1.0),
    "Star Chaser": (
        "Makes the splash signing. The biggest name on the market is his first call, and he'll "
        "worry about the bill later.",
        dict(patience=0.32, risk=0.70, activity=0.75, analytics=0.40, youth=0.38, cap_disc=0.22,
             loyalty=0.45, stars=0.95, bpa=0.50, trenches=0.35, defense=0.45, hardness=0.45), 0.9),
    "Loyalist": (
        "Pays his own. Re-signs the players he drafted, hates trading them and builds a culture "
        "of continuity.",
        dict(patience=0.68, risk=0.30, activity=0.25, analytics=0.45, youth=0.55, cap_disc=0.50,
             loyalty=0.95, stars=0.55, bpa=0.60, trenches=0.55, defense=0.50, hardness=0.50), 1.0),
    "Boom-or-Bust Gambler": (
        "Swings for the fences: trades up for raw talent, takes chances on injured stars and "
        "high-ceiling prospects.",
        dict(patience=0.45, risk=0.95, activity=0.70, analytics=0.40, youth=0.62, cap_disc=0.40,
             loyalty=0.40, stars=0.75, bpa=0.62, trenches=0.45, defense=0.50, hardness=0.45), 0.8),
    "Steady Caretaker": (
        "Avoids mistakes rather than chasing glory. Few trades, sensible contracts, a balanced "
        "roster.",
        dict(patience=0.58, risk=0.15, activity=0.20, analytics=0.45, youth=0.50, cap_disc=0.72,
             loyalty=0.62, stars=0.42, bpa=0.55, trenches=0.52, defense=0.50, hardness=0.62), 1.1),
    "Defense-First Architect": (
        "Defense wins championships. Pass rushers and cover men first, an offense that doesn't "
        "lose the game second.",
        dict(patience=0.60, risk=0.45, activity=0.50, analytics=0.50, youth=0.55, cap_disc=0.60,
             loyalty=0.55, stars=0.55, bpa=0.55, trenches=0.65, defense=0.92, hardness=0.55), 0.9),
    "Quarterback Whisperer": (
        "Everything starts at quarterback. Spends whatever it takes at the position and builds "
        "weapons around him.",
        dict(patience=0.55, risk=0.62, activity=0.55, analytics=0.62, youth=0.55, cap_disc=0.45,
             loyalty=0.55, stars=0.68, bpa=0.50, trenches=0.40, defense=0.25, hardness=0.50), 0.9),
}

ARCH_QB_FOCUS = {"Quarterback Whisperer": 1.25}

# ── Owners ────────────────────────────────────────────────────────────────────

OWNER_TYPES = {
    # label: description
    "Win-at-All-Costs": "Spends to the cap, expects titles and runs out of patience fast.",
    "Patient Steward": "Gives his football people time and backs a long-term plan.",
    "Penny-Pincher": "Watches every dollar; free agency budgets are tight.",
    "Meddler": "Has opinions on everything, pushes for big names and vetoes trading fan favourites.",
    "Hands-Off": "Hires people and lets them work.",
    "Showman": "Wants stars and headlines to fill the stadium.",
    "Trigger-Happy": "Fires coaches and GMs at the first sign of trouble.",
    "Traditionalist": "Values stability and loyalty; rarely makes a change.",
}

POWER_TYPES = {
    "GM-led": "The general manager controls the roster; the coach coaches.",
    "Coach-led": "The head coach has the final say on personnel - he wants players who fit his "
                 "scheme, and veterans when his job is on the line.",
    "Owner-run": "The owner effectively acts as GM: star signings, sentimental decisions.",
}

# ── Coaches ───────────────────────────────────────────────────────────────────

COACH_STYLES = {
    "offense": "Offensive Mastermind",
    "defense": "Defensive Mastermind",
    "development": "Teacher and Developer",
    "motivation": "Players' Coach",
    "game_management": "Game-Day Tactician",
    "adaptability": "Adaptable Problem-Solver",
    "discipline": "Disciplinarian",
}

# ── Plans ─────────────────────────────────────────────────────────────────────
#   pick : value of draft picks         youth: value of players 25 and under
#   vet  : value of players 29+         buy  : appetite to add veterans by trade
#   sell : appetite to sell veterans    fa   : free-agent spending
#   kids : how much playing time young players get (CA points on the depth chart)
#   commit: seasons a plan is kept before it's reconsidered
PLANS = {
    "All-In": dict(pick=0.62, youth=0.85, vet=1.28, buy=1.00, sell=0.00, fa=1.30, kids=0.0, commit=1,
                   desc="Championship or bust: future picks and prospects are currency for stars "
                        "who help right now."),
    "Contend": dict(pick=0.85, youth=0.95, vet=1.12, buy=0.70, sell=0.08, fa=1.12, kids=0.0, commit=1,
                    desc="A contender protecting its window: adds at the deadline, keeps its "
                         "best young players."),
    "Last Dance": dict(pick=0.60, youth=0.78, vet=1.32, buy=0.90, sell=0.00, fa=1.20, kids=0.0, commit=1,
                       desc="An ageing core gets one more run before the bill comes due."),
    "Playoff Push": dict(pick=0.95, youth=1.00, vet=1.06, buy=0.45, sell=0.12, fa=1.02, kids=0.0, commit=1,
                         desc="On the fringe of the playoffs and buying modestly to get in."),
    "Stay the Course": dict(pick=1.00, youth=1.00, vet=1.00, buy=0.22, sell=0.22, fa=0.95, kids=0.0,
                            commit=1, desc="No big swings: keep the roster together and see."),
    "Retool": dict(pick=1.10, youth=1.10, vet=0.88, buy=0.12, sell=0.45, fa=0.85, kids=1.5, commit=1,
                   desc="Getting younger on the fly: selling some veterans while trying to stay "
                        "competitive."),
    "Youth Movement": dict(pick=1.15, youth=1.25, vet=0.80, buy=0.08, sell=0.40, fa=0.72, kids=3.5, commit=2,
                           desc="A young core is the future: playing time for the kids, no "
                                "expensive veterans."),
    "Rebuild": dict(pick=1.30, youth=1.30, vet=0.66, buy=0.00, sell=0.80, fa=0.60, kids=4.0, commit=2,
                    desc="Selling veterans for picks and young players; wins can wait."),
    "Tank": dict(pick=1.45, youth=1.35, vet=0.52, buy=0.00, sell=1.00, fa=0.45, kids=6.0, commit=2,
                 desc="A full teardown aimed at the top of the draft."),
    "Cap Reset": dict(pick=1.10, youth=1.10, vet=0.80, buy=0.00, sell=0.60, fa=0.40, kids=2.0, commit=1,
                      desc="Too much money committed: shedding salary and avoiding new contracts."),
}
BUYERS = ("All-In", "Contend", "Last Dance", "Playoff Push")
SELLERS = ("Rebuild", "Tank", "Retool", "Cap Reset", "Youth Movement")
NEUTRAL_PLAN = "Stay the Course"

# Analytics GMs value positions by today's game, old-school GMs by tradition
TRADITIONAL_VALUE = {"QB": 1.00, "EDGE": 0.58, "OT": 0.60, "WR": 0.50, "CB": 0.52, "DT": 0.56,
                     "IOL": 0.52, "S": 0.44, "LB": 0.50, "TE": 0.46, "RB": 0.48, "FB": 0.18,
                     "K": 0.15, "P": 0.10}
ANALYTICS_VALUE = {"QB": 1.10, "EDGE": 0.66, "OT": 0.58, "WR": 0.60, "CB": 0.58, "DT": 0.50,
                   "IOL": 0.40, "S": 0.42, "LB": 0.34, "TE": 0.40, "RB": 0.26, "FB": 0.06,
                   "K": 0.14, "P": 0.10}
# How much each position's value rises when the league throws more (per 10 points of pass rate)
PASS_SENSITIVITY = {"QB": 0.06, "WR": 0.10, "TE": 0.02, "OT": 0.06, "CB": 0.10, "S": 0.05,
                    "EDGE": 0.07, "RB": -0.12, "FB": -0.15, "IOL": -0.05, "DT": -0.06, "LB": -0.07}
TRENCH = {"OT", "IOL", "DT", "EDGE"}
DEFENSE = {"DT", "EDGE", "LB", "CB", "S"}
OFFENSE = {"QB", "RB", "FB", "WR", "TE", "OT", "IOL"}


def _clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


# ── People ────────────────────────────────────────────────────────────────────

class GM:
    club_wins = club_losses = club_ties = 0
    memory = None                    # [{club, who, year, w, why}] grudges against other GMs (remember)

    def __init__(self, archetype=None, rng=random, base=None):
        self.name = names.random_name()
        self.age = rng.randint(36, 60)
        if archetype is None:
            arch = list(GM_ARCHETYPES)
            archetype = rng.choices(arch, weights=[GM_ARCHETYPES[a][2] for a in arch])[0]
        self.archetype = archetype
        src = base if base is not None else GM_ARCHETYPES[archetype][1]
        spread = settings["ai_personality_strength"]
        self.traits = {k: round(_clamp(0.5 + (src.get(k, 0.5) - 0.5) * spread + rng.gauss(0, 0.09)), 3)
                       for k in TRAITS}
        self.judgement = int(_clamp(round(rng.gauss(11, 3.2)), 3, 20))   # 1-20 competence
        self.reputation = int(_clamp(rng.gauss(40, 12), 5, 95))
        self.team = None
        self.hired = None
        self.seasons = 0                 # seasons with the current club
        self.career_seasons = 0
        self.wins = self.losses = self.ties = 0
        self.titles = 0
        self.playoffs = 0
        self.club_wins = self.club_losses = self.club_ties = 0     # with his current club
        self.mentor = None               # "Name (ABBR)" whose front office he came from
        self.history = []                # [(year, team, record, plan, result)]
        self.picks = []                  # [(year, pid, round, pick, pos)]
        self.pos_belief = {}             # pos -> trust multiplier from his own draft record
        self.draft_hits = 0
        self.draft_misses = 0
        self.draft_graded = 0

    def t(self, key):
        return self.traits.get(key, 0.5)

    @property
    def record_str(self):
        s = f"{self.wins}-{self.losses}"
        return s + (f"-{self.ties}" if self.ties else "")

    @property
    def club_record(self):
        s = f"{self.club_wins}-{self.club_losses}"
        return s + (f"-{self.club_ties}" if self.club_ties else "")

    @property
    def win_pct(self):
        g = self.wins + self.losses + self.ties
        return (self.wins + 0.5 * self.ties) / g if g else 0.0

    def trait_words(self, n=4):
        """The most distinctive traits as words, strongest first."""
        out = []
        for k in sorted(TRAITS, key=lambda k: -abs(self.t(k) - 0.5)):
            d = self.t(k) - 0.5
            if abs(d) < 0.17:
                break
            lo, hi, _ = TRAIT_INFO[k]
            out.append(hi if d > 0 else lo)
            if len(out) >= n:
                break
        return out


def owner_traits(o, rng=random):
    """Owners from older saves only know patience and ambition; fill in the rest."""
    if getattr(o, "spending", None) is None:
        seed = zlib.crc32(f"owner:{o.name}".encode())
        r = random.Random(seed)
        o.spending = int(_clamp(round(r.gauss(10.5, 4)), 1, 20))      # 1 = cheap, 20 = spends anything
        o.meddling = int(_clamp(round(r.gauss(8, 4.5)), 1, 20))       # 1 = hands-off, 20 = runs the team
    return o


def owner_type(o):
    owner_traits(o)
    if o.meddling >= 16:
        return "Meddler" if o.spending < 14 else "Showman"
    if o.ambition >= 15 and o.spending >= 13:
        return "Win-at-All-Costs"
    if o.patience <= 5:
        return "Trigger-Happy"
    if o.spending <= 6:
        return "Penny-Pincher"
    if o.patience >= 15:
        return "Patient Steward" if o.ambition >= 9 else "Traditionalist"
    if o.meddling <= 4:
        return "Hands-Off"
    if o.ambition >= 14:
        return "Showman" if o.meddling >= 11 else "Win-at-All-Costs"
    return "Traditionalist" if o.patience >= 12 else "Hands-Off"


def coach_youth_trust(c):
    v = getattr(c, "youth_trust", None)
    if v is None:
        r = random.Random(zlib.crc32(f"coach:{c.name}:{c.age}".encode()))
        v = round(_clamp(r.gauss(0.5, 0.18) + (c.r("development") - 10) * 0.015), 3)
        c.youth_trust = v
    return v


def coach_rotation(c):
    import substitutions as sub
    return sub.coach_rotation(c)


def coach_protect(c):
    import substitutions as sub
    return sub.coach_protect(c)


def coach_style(c):
    best = max(COACH_STYLES, key=lambda k: c.r(k) + (0.4 if k in ("offense", "defense") else 0))
    style = COACH_STYLES[best]
    extra = []
    aggr = c.tendencies.get("aggression", 0.45)
    if aggr >= 0.62:
        extra.append("aggressive on 4th down")
    elif aggr <= 0.28:
        extra.append("conservative")
    yt = coach_youth_trust(c)
    if yt >= 0.66:
        extra.append("plays young players")
    elif yt <= 0.34:
        extra.append("trusts veterans")
    import substitutions as sub
    import benching
    import reputation
    for note in (sub.STYLE_NOTES.get(coach_rotation(c), ""), sub.protect_label(coach_protect(c)),
                 benching.label(c), benching.star_label(c), reputation.loyalty_label(c)):
        if note:
            extra.append(note)
    return style + (f" ({', '.join(extra)})" if extra else "")


# ── Setup ─────────────────────────────────────────────────────────────────────

def ensure(lg):
    """Give every CPU club a GM, every owner a full personality, and the league its pools."""
    if not hasattr(lg, "gm_pool") or lg.gm_pool is None:
        lg.gm_pool = []
    if not hasattr(lg, "fo_log") or lg.fo_log is None:
        lg.fo_log = []
    fresh = []
    for t in lg.teams.values():
        o = getattr(t, "owner", None)
        if o is not None:
            owner_traits(o)
        if getattr(t, "power", None) is None:
            t.power = _roll_power(o)
        coach_youth_trust(t.coach)
        if t.abbr == lg.user_abbr:
            if getattr(t, "gm", None) is not None:
                old = t.gm
                old.team = None
                lg.gm_pool.append(old)
                t.gm = None
            continue
        if getattr(t, "gm", None) is None:
            g = GM()
            g.team = t.abbr
            g.hired = lg.year
            g.seasons = random.randint(0, 6)
            g.career_seasons = g.seasons + random.randint(0, 6)
            t.gm = g
            fresh.append(t)
        if getattr(t, "plan", None) is None:
            t.plan = choose_plan(lg, t, initial=True)
            t.youth_boost = PLANS[t.plan["mode"]]["kids"]
    if len(fresh) > 1:                   # a new league's front offices (not one club gone back to the CPU)
        import tenures
        tenures.seed_gms(lg, fresh)


def _roll_power(o):
    meddle = getattr(o, "meddling", 8) if o is not None else 8
    r = random.random()
    if meddle >= 17 and r < 0.6:
        return "Owner-run"
    if r < 0.14:
        return "Coach-led"
    return "GM-led"


def rescale_personalities(lg, old, new):
    """The front office variety setting changed in a running career: today's GMs move with it, as if they had
    been made that way. Each keeps his archetype and what is his own beyond it."""
    if old == new:
        return
    for g in [gm_of(t) for t in lg.teams.values()] + list(getattr(lg, "gm_pool", None) or []):
        if g is None:
            continue
        src = GM_ARCHETYPES[g.archetype][1]
        for k in TRAITS:
            lean = src.get(k, 0.5) - 0.5
            own = max(-0.2, min(0.2, g.traits.get(k, 0.5) - _clamp(0.5 + lean * old)))
            g.traits[k] = round(_clamp(0.5 + lean * new + own), 3)


def gm_of(team):
    return getattr(team, "gm", None)


def plan_of(team):
    p = getattr(team, "plan", None)
    return p["mode"] if p else NEUTRAL_PLAN


def param(team, key):
    return PLANS[plan_of(team)][key]


# ── Situation assessment ──────────────────────────────────────────────────────

# Quarterback situations are judged against the league: a club whose starter is one of the
# league's best has its answer even when the whole league's crop is thin.
QB_FRANCHISE = 80         # a franchise quarterback anywhere...
QB_TOP = (8, 76)          # ...or one of the league's eight best starters, rated this high
QB_BRIDGE = (22, 70)      # a stopgap: one of the top twenty-two, or rated this high


def _qb_status(team, lg=None):
    qbs = sorted(team.players_at("QB", include_inactive=True), key=lambda p: -p.grade)
    if not qbs:
        return "searching", None
    q = qbs[0]
    rank = 1 + sum(1 for t in lg.teams.values() if t is not team and _qb1_ovr(t) > q.grade) if lg else 16
    young = [p for p in qbs if p.age <= 24 and p.pot_grade >= 78]
    franchise = q.grade >= QB_FRANCHISE or (rank <= QB_TOP[0] and q.grade >= QB_TOP[1])
    if franchise and q.age >= 35:
        return "ageing star", q
    if franchise:
        return "franchise", q
    if young:
        return "developing", young[0]
    if rank <= QB_BRIDGE[0] or q.grade >= QB_BRIDGE[1]:
        return "bridge", q
    return "searching", q


def _qb1_ovr(team):
    return max((p.grade for p in team.players_at("QB", include_inactive=True)), default=0)


def assess(lg, team, midseason=False):
    order = lg.strength_order()
    rank = order.index(team.abbr) if team.abbr in order else 16
    n = max(1, len(order) - 1)
    s = 1.0 - rank / n
    rec = lg.standings.get(team.abbr)
    w = 0.5
    if rec is not None and rec.games >= (4 if midseason else 10):
        w = rec.pct
    elif team.history:
        h = team.history[-1]
        g = h["w"] + h["l"] + h["t"]
        w = (h["w"] + 0.5 * h["t"]) / g if g else 0.5
    c = 0.62 * s + 0.38 * w if not midseason else 0.45 * s + 0.55 * w
    top = sorted(team.roster, key=lambda p: -p.grade)[:22]
    core_age = sum(p.age for p in top) / len(top) if top else 27.0
    young = sum(1 for p in team.roster if p.age <= 25 and p.grade >= 74)
    stars = sum(1 for p in top if p.grade >= 85)
    qb_status, qb = _qb_status(team, lg)
    cap = lg.salary_cap
    committed = sum(p.salary for p in team.roster if p.contract and p.contract.get("years", 0) >= 1)
    if lg.phase in ("regular", "playoffs"):
        committed = sum(p.salary for p in team.roster if p.contract and p.contract.get("years", 0) >= 2)
    return dict(rank=rank + 1, s=s, w=w, c=c, core_age=core_age, young=young, stars=stars,
                qb_status=qb_status, qb=qb, cap_load=committed / cap if cap else 0.0,
                hot=hot_seat(lg, team))


def hot_seat(lg, team):
    """0-1: how close the GM is to being fired (the owner's bar against the last three seasons)."""
    g = gm_of(team)
    if g is None or g.seasons < 2 or not team.history:
        return 0.0
    o = owner_traits(team.owner)
    gap = 0.50 + (o.ambition - 10) * 0.012 - _judged_pct(team)
    if plan_of(team) in ("Rebuild", "Tank", "Youth Movement") and g.seasons <= 4:
        gap *= 0.5                       # the owner signed off on the rebuild
    return _clamp(gap * 4.0 * (1.45 - o.patience * 0.045))


def _utilities(lg, team, a):
    g = gm_of(team)
    o = owner_traits(team.owner) if getattr(team, "owner", None) else None
    gt = g.t if g else (lambda k: 0.5)
    amb = ((o.ambition if o else 10) - 10) / 10.0
    pat = ((o.patience if o else 10) - 10) / 10.0
    med = ((o.meddling if o else 8) - 8) / 10.0
    c, age, qs = a["c"], a["core_age"], a["qb_status"]
    u = {
        "All-In": 3.0 * (c - 0.70) + 0.55 * (0.5 - gt("patience")) + 0.30 * (gt("risk") - 0.5)
        + 0.25 * amb + (0.25 if qs == "ageing star" else 0.0) + 0.03 * a["stars"] - 0.13,
        "Contend": 3.0 * (c - 0.62) + 0.10,
        "Last Dance": 3.0 * (c - 0.62) + 0.9 * (age - 28.2) + (0.35 if qs == "ageing star" else 0.0) - 0.15,
        "Playoff Push": 0.45 - 5.0 * abs(c - 0.56) + 0.20 * amb + 0.15 * (gt("activity") - 0.5),
        "Stay the Course": 0.42 - 3.0 * abs(c - 0.50) + 0.35 * (0.5 - gt("activity"))
        + 0.25 * (0.5 - gt("risk")),
        "Retool": 0.30 - 4.5 * abs(c - 0.45) + 0.8 * (age - 27.6) + 0.20 * (gt("patience") - 0.5),
        "Youth Movement": 0.20 - 4.0 * abs(c - 0.36) + 0.10 * (a["young"] - 4)
        + (0.35 if qs == "developing" else 0.0) + 0.30 * (gt("youth") - 0.5) + 0.2 * pat,
        "Rebuild": 3.0 * (0.33 - c) + 0.30 * (age - 27.3) + 0.15 * pat + 0.20 * (gt("patience") - 0.5),
        "Tank": 5.0 * (0.24 - c) - 0.12 + 0.65 * (gt("patience") - 0.5) + 0.30 * pat - 0.40 * amb
        - 0.45 * max(0.0, med) + (0.35 if qs == "searching" else 0.0) - (0.4 if qs == "franchise" else 0.0),
        "Cap Reset": 7.0 * (a["cap_load"] - 0.96) - 0.25 - 1.5 * max(0.0, c - 0.60)
        + 0.40 * (gt("cap_disc") - 0.5),
    }
    # A GM about to lose his job wants wins now, and won't start a teardown
    hot = a.get("hot", 0.0)
    for k in ("All-In", "Contend", "Playoff Push"):
        u[k] += 0.30 * hot
    for k in ("Rebuild", "Tank", "Youth Movement"):
        u[k] -= 0.40 * hot
    return u


# ── Priorities ────────────────────────────────────────────────────────────────
# Every front office works on two or three things a year. Each club scores every candidate
# from its own situation: how each position group ranks in the league and how old it is,
# what its GM values (position_value: analytics, trenches, defense, his draft record), what
# its head coach's system needs, its plan, its owner, its cap sheet and its quarterback. A
# small personal lean (seeded by club, GM and year) breaks ties, so two clubs with the same
# holes don't always chase the same fix. The best two always count; a third only if it
# matters nearly as much.

PRIORITY_GROUPS = {
    "QB": ("QB",), "OL": ("OT", "IOL"), "RB": ("RB",), "WEAPONS": ("WR", "TE"),
    "EDGE": ("EDGE",), "DT": ("DT",), "LB": ("LB",), "DB": ("CB", "S"), "ST": ("K", "P"),
}
# name: (position group or None, what it changes - read by needs(), the valuation below, the
# draft board, re-signing and free agency)
PRIORITIES = {
    "Find a franchise QB": ("QB", "Pays up for quarterbacks in trades, free agency and on draft day."),
    "Groom the QB's successor": ("QB", "Drafts and trades for a young quarterback to learn behind the starter."),
    "Develop the young QB": ("QB", "Won't spend on a veteran quarterback who would block the kid."),
    "Rebuild the offensive line": ("OL", "Tackles and interior linemen move up its draft board, free-agent "
                                         "list and trade targets."),
    "Find a lead back": ("RB", "Running backs move up its draft board, free-agent list and trade targets."),
    "Add weapons for the passing game": ("WEAPONS", "Receivers and tight ends move up its draft board, "
                                                    "free-agent list and trade targets."),
    "Find a pass rusher": ("EDGE", "Edge rushers move up its draft board, free-agent list and trade targets."),
    "Strengthen the defensive interior": ("DT", "Defensive tackles move up its draft board, free-agent list "
                                                "and trade targets."),
    "Find linebackers": ("LB", "Linebackers move up its draft board, free-agent list and trade targets."),
    "Fix the secondary": ("DB", "Cornerbacks and safeties move up its draft board, free-agent list and "
                                "trade targets."),
    "Upgrade the kicking game": ("ST", "Looks for a better kicker or punter."),
    "Land a star": (None, "Chases the biggest names in trades and free agency."),
    "Stockpile draft picks": (None, "Values its draft picks more and is happy to trade down."),
    "Get younger": (None, "Pays more for players 25 and under, less for veterans past 29."),
    "Cap is tight": (None, "Keeps money back in re-signing and free agency."),
    "Window is closing": (None, "Pays more for proven veterans and less for future picks."),
    "Lock up the young core": (None, "Extends young core players a year early, before their price rises."),
    "On the hot seat": (None, "Trades future picks for help now and won't start a rebuild."),
}
FOCUS_EFFECTS = {k: v[1] for k, v in PRIORITIES.items()}
GROUP_PRIORITY = {v[0]: k for k, v in PRIORITIES.items() if v[0] and v[0] != "QB"}
# How much a club cares about a group when its rank alone says nothing
GROUP_BASE = {"QB": 0.35, "OL": 0.15, "EDGE": 0.15, "WEAPONS": 0.10, "DB": 0.10, "DT": 0.0,
              "LB": -0.10, "RB": -0.10, "ST": -0.55}
PRIORITY_WEAKNESS = 0.75      # score per standard deviation a group sits below the league's average
PRIORITY_AGE = 0.20           # per year the group's starters sit past the end of their prime (from -1)
PRIORITY_LEAN = 0.25          # spread of a club's personal lean on each candidate
PRIORITY_BAR = 0.80           # a third priority needs at least this score
PRIORITY_MAX = 3
PRIORITY_NEED = (1.35, 0.06)  # needs() at a priority group's positions: x this, plus this


def group_strengths(lg):
    """
    {abbr: {group: (average rating of its starters, their average years past their prime)}},
    plus the league's mean and spread of each group. Cached until rosters change.
    """
    token = (lg.year, lg.phase, lg.week, getattr(lg, "draft_index", 0), len(lg.transactions),
             len(lg.free_agents))
    cache = getattr(lg, "_group_cache", None)
    if cache is not None and cache[0] == token:
        return cache[1]
    from ratings import AGE_CURVES
    clubs = {}
    for t in lg.teams.values():
        s = t.starters()
        row = {}
        for grp, positions in PRIORITY_GROUPS.items():
            ps = [(p, pos) for pos in positions for p in s.get(pos, [])]
            if not ps:
                row[grp] = (50.0, 0.0)
                continue
            rating = sum(p.rating_at(pos) for p, pos in ps) / len(ps)
            past = sum(p.age - AGE_CURVES[pos][1] for p, pos in ps) / len(ps)
            row[grp] = (rating, past)
        clubs[t.abbr] = row
    league = {}
    for grp in PRIORITY_GROUPS:
        vals = [r[grp][0] for r in clubs.values()]
        mu = sum(vals) / len(vals)
        sd = (sum((v - mu) ** 2 for v in vals) / len(vals)) ** 0.5
        league[grp] = (mu, max(1.0, sd))
    out = (clubs, league)
    lg._group_cache = (token, out)
    return out


def _scheme_lean(c):
    """What the head coach's system asks of each group (added to its score)."""
    t = c.tendencies
    pl = t.get("pass_lean", 0.0)
    out = {"WEAPONS": 0.30 * pl, "RB": -0.25 * pl, "OL": 0.15 * max(0.0, -pl),
           "DB": 0.25 * (t.get("blitz", 0.35) - 0.35)}
    if t.get("front") == "3-4":
        out["EDGE"] = 0.15
        out["LB"] = 0.10
    elif t.get("front") == "4-3":
        out["DT"] = 0.12
        out["EDGE"] = 0.05
    return out


def priority_scores(lg, team, a, mode):
    """Every candidate priority for this club and its score (higher matters more)."""
    from ratings import POSITION_VALUE
    g = gm_of(team)
    gt = g.t if g else (lambda k: 0.5)
    clubs, league = group_strengths(lg)
    mine = clubs.get(team.abbr, {})
    lean = _scheme_lean(team.coach)
    seller = mode in SELLERS
    scores = {}
    for grp, positions in PRIORITY_GROUPS.items():
        rating, past = mine.get(grp, (50.0, 0.0))
        mu, sd = league[grp]
        v = -PRIORITY_WEAKNESS * (rating - mu) / sd + GROUP_BASE[grp] + lean.get(grp, 0.0)
        taste = sum(position_value(lg, team, pos) / POSITION_VALUE[pos] for pos in positions) / len(positions)
        v += (taste - 1.0) * 1.2
        if not seller:
            v += PRIORITY_AGE * _clamp(past + 1.0, 0.0, 3.0)    # an ageing group needs replacing soon
        elif grp != "QB":
            v *= 0.8 if mode != "Tank" else 0.6                  # a rebuild buys the future, not fixes
        if grp == "QB":
            qs = a["qb_status"]
            if qs == "searching":
                scores["Find a franchise QB"] = v + 0.5
            elif qs == "bridge":
                scores["Find a franchise QB"] = v - (0.7 if mode in BUYERS else 0.4)
            elif qs == "ageing star":
                scores["Groom the QB's successor"] = 1.3
            elif qs == "developing":
                scores["Develop the young QB"] = 1.1 + (0.2 if seller else 0.0)
        else:
            scores[GROUP_PRIORITY[grp]] = v
    o = owner_traits(team.owner) if getattr(team, "owner", None) else None
    ot = owner_type(o) if o else ""
    if a["cap_load"] > 0.95 and mode != "Cap Reset":
        scores["Cap is tight"] = 0.9 + (a["cap_load"] - 0.95) * 8.0 + (0.2 if ot == "Penny-Pincher" else 0.0)
    if a["core_age"] >= 28.6 and mode in BUYERS:
        scores["Window is closing"] = 0.7 + (a["core_age"] - 28.6) * 0.8
    if a["young"] >= 6:
        scores["Lock up the young core"] = 0.4 + 0.12 * (a["young"] - 6) + (gt("patience") - 0.5) * 0.4 \
            + (gt("loyalty") - 0.5) * 0.4
    if a.get("hot", 0.0) >= 0.5:
        scores["On the hot seat"] = 0.8 + a["hot"] * 0.6
    if mode in ("Rebuild", "Tank", "Youth Movement"):
        scores["Stockpile draft picks"] = (0.9 if mode != "Youth Movement" else 0.5) \
            + (gt("patience") - 0.5) + (gt("analytics") - 0.5) * 0.4
    if seller and a["core_age"] >= 27.8:
        scores["Get younger"] = 0.6 + (a["core_age"] - 27.8) * 0.8 + (gt("youth") - 0.5) * 0.8
    if mode in BUYERS and a["stars"] <= 2 and gt("stars") >= 0.6:
        scores["Land a star"] = 0.5 + (gt("stars") - 0.6) * 2.0 + (0.3 if ot in ("Showman", "Meddler") else 0.0)
    r = random.Random(zlib.crc32(f"prio:{team.abbr}:{lg.year}:{g.name if g else ''}".encode()))
    for k in sorted(scores):
        scores[k] += r.gauss(0, PRIORITY_LEAN)
    return scores


def priorities(lg, team, a, mode):
    """The club's priorities this year, most important first."""
    scores = priority_scores(lg, team, a, mode)
    ranked = sorted(scores, key=lambda k: -scores[k])
    out = ranked[:2]
    for k in ranked[2:PRIORITY_MAX]:
        if scores[k] >= PRIORITY_BAR:
            out.append(k)
    return out


def priority_positions(team):
    """Positions the club's priorities point at."""
    out = set()
    for f in focus_of(team):
        grp = PRIORITIES.get(f, (None,))[0]
        if grp:
            out.update(PRIORITY_GROUPS[grp])
    return out


def needs(team):
    """
    How badly a CPU club wants help at each position (Team.needs, raised where its priorities
    point). The user's club gets the plain roster read.
    """
    out = team.needs()
    if gm_of(team) is None:
        return out
    k, add = PRIORITY_NEED
    for pos in priority_positions(team):
        if pos in out:
            out[pos] = out[pos] * k + add
    return out


def focus_of(team):
    return (getattr(team, "plan", None) or {}).get("focus", ())


def _reason(lg, team, a, mode):
    o = team.owner
    bits = [f"#{a['rank']} roster"]
    if a["core_age"] >= 28.8:
        bits.append(f"veteran core (avg age {a['core_age']:.1f})")
    elif a["core_age"] <= 26.3:
        bits.append(f"young core (avg age {a['core_age']:.1f})")
    q = a["qb"]
    qs = a["qb_status"]
    if q is not None:
        word = {"franchise": "franchise QB", "ageing star": "ageing star QB", "developing": "young QB",
                "bridge": "stopgap QB", "searching": "no answer at QB"}[qs]
        bits.append(f"{word} {q.name}" if qs != "searching" else word)
    if a["cap_load"] > 0.95:
        bits.append(f"{a['cap_load'] * 100:.0f}% of next year's cap committed")
    ot = owner_type(o)
    if ot in ("Win-at-All-Costs", "Showman", "Trigger-Happy") and mode in BUYERS:
        bits.append(f"owner {o.name} wants to win now")
    elif ot in ("Patient Steward", "Traditionalist") and mode in SELLERS:
        bits.append(f"owner {o.name} is willing to wait")
    return "; ".join(bits)


def choose_plan(lg, team, initial=False, midseason=False):
    a = assess(lg, team, midseason=midseason)
    u = _utilities(lg, team, a)
    cur = getattr(team, "plan", None)
    sd = 0.10 * fx()["read"]                 # a sharper front office misreads its own roster less
    for k in u:
        u[k] += random.gauss(0, sd)
    if cur and not initial:
        held = cur["mode"]
        if held in u:
            locked = cur.get("commit_until", 0) >= lg.year
            u[held] += 0.40 if locked else 0.15
            if midseason:
                u[held] += 0.45          # in-season changes need a real surprise
    mode = max(u, key=u.get)
    if cur and cur["mode"] == mode and not initial:
        plan = dict(cur)
        plan["focus"] = priorities(lg, team, a, mode)
        plan["reason"] = _reason(lg, team, a, mode)
        plan["rank"] = a["rank"]
        return plan
    return {"mode": mode, "since": lg.year, "commit_until": lg.year + PLANS[mode]["commit"] - 1,
            "focus": priorities(lg, team, a, mode), "reason": _reason(lg, team, a, mode), "rank": a["rank"],
            "history": list((cur or {}).get("history", []))[-12:]}


def _bucket(mode):
    return "buy" if mode in BUYERS else "sell" if mode in SELLERS else "hold"


def update_plans(lg, midseason=False):
    """Every CPU club sets (or reconsiders) its plan. Returns the clubs that changed course."""
    ensure(lg)
    changed = []
    for t in lg.teams.values():
        if t.abbr == lg.user_abbr:
            continue
        old = plan_of(t)
        new = choose_plan(lg, t, midseason=midseason)
        if midseason and new["mode"] != old and _bucket(new["mode"]) == _bucket(old):
            new = dict(t.plan, focus=new["focus"], reason=new["reason"])   # only buy/sell flips mid-season
        if new["mode"] != old:
            new.setdefault("history", []).append((lg.year, old))
            changed.append((t, old, new["mode"]))
            if midseason or new["mode"] in ("Tank", "All-In", "Last Dance", "Rebuild", "Cap Reset"):
                lg.add_news("Front Office", f"{t.full_name} change course: {old} → {new['mode']}. "
                                            f"{PLANS[new['mode']]['desc']} ({new['reason']})", t.abbr)
        t.plan = new
        t.youth_boost = PLANS[new["mode"]]["kids"]
    lg.fo_log.append((lg.year, "midseason" if midseason else "offseason",
                      {t.abbr: plan_of(t) for t in lg.teams.values() if t.abbr != lg.user_abbr}))
    lg.fo_log = lg.fo_log[-60:]
    return changed


# ── Valuation ─────────────────────────────────────────────────────────────────

def _league_pass_rate(lg, years):
    rows = [h.get("averages") or {} for h in lg.history[-years:]]
    vals = [r.get("pass_rate") for r in rows if r.get("pass_rate")]
    return sum(vals) / len(vals) if vals else 56.5


def position_value(lg, team, pos):
    """How much this club's GM values a position (QB = 1.0 scale, like ratings.POSITION_VALUE)."""
    from ratings import POSITION_VALUE
    g = gm_of(team)
    if g is None:
        return POSITION_VALUE[pos]
    an = g.t("analytics")
    v = TRADITIONAL_VALUE[pos] * (1 - an) + ANALYTICS_VALUE[pos] * an
    # Analytics GMs read the last three seasons; old-school ones remember the last fifteen
    pr = _league_pass_rate(lg, 3) if an >= 0.5 else _league_pass_rate(lg, 15)
    v *= 1.0 + PASS_SENSITIVITY.get(pos, 0.0) * (pr - 56.5) / 10.0
    if pos in TRENCH:
        v *= 1.0 + (g.t("trenches") - 0.5) * 0.35
    if pos in DEFENSE:
        v *= 1.0 + (g.t("defense") - 0.5) * 0.30
    elif pos in OFFENSE:
        v *= 1.0 - (g.t("defense") - 0.5) * 0.20
    if pos == "QB":
        v *= ARCH_QB_FOCUS.get(g.archetype, 1.0)
    v *= g.pos_belief.get(pos, 1.0)
    return v


# ── What a front office can see ──────────────────────────────────────────────
# There is no difficulty setting: every CPU front office judges, scouts and deals exactly as
# well as its own GM and scouting department are rated. fx() is the neutral staff-sharpness
# table (gameday.effects at its fixed level), kept as one hook so the formulas below read the
# same way the game-day ones do.

def fx():
    """Staff sharpness as plain numbers (gameday.effects at the game's fixed level)."""
    import gameday
    return gameday.NEUTRAL


def judgement(g):
    """A GM's judgement as he uses it (his own rating; fx() is neutral)."""
    import gameday
    return gameday.sharpen(g.judgement, fx())


def smarts():
    """How fully a front office applies roster economics in a deal (1.0, the fixed level)."""
    return fx()["plan"]


def _noise(g, pid, year):
    """His judgement: a stable personal error on each player each season."""
    sd = (20 - judgement(g)) * 0.011
    if sd <= 0:
        return 1.0
    r = random.Random(zlib.crc32(f"{g.name}:{pid}:{year}".encode()))
    return max(0.6, 1.0 + r.gauss(0, sd))


def seen_pa(lg, team, p):
    """
    The potential (CA scale) a club believes a player has. A club knows its own players;
    for everyone else it has its scouts' range (the same one the user sees, read through
    this club's scouting department) and its own lean within it. Ratings now are public.
    """
    if team is None or gm_of(team) is None or p.team == team.abbr:
        return p.pa
    if p.years_to_peak() <= 0 and not p.converted_from:
        return p.pa
    import gameday
    sc = gameday.sharpen(getattr(team, "scouting", 10), fx())
    lo, hi = p.scouted_pa_range(sc)
    r = random.Random(zlib.crc32(f"pa:{team.abbr}:{p.id}:{lg.year}".encode()))
    return max(p.ca, (lo + hi) / 2.0 + r.gauss(0, (hi - lo) * 0.15))


def seen_rate(team, p):
    """
    The development speed a club believes a player has (Player.dev_rate): a club comes to know its
    own players after a year; for others, and for prospects above all, it is mostly a guess that
    leans toward ordinary. The user's screens read his club's view of it.
    """
    mine = team is not None and p.team == team.abbr
    known = (0.65 if p.years_pro == 0 else 1.0) if mine else 0.35 if p.years_pro == 0 else 0.7
    if known >= 1.0:
        return p.dev_rate()
    known = min(0.95, known * (0.85 + (getattr(team, "scouting", 10) if team is not None else 10) * 0.015))
    r = random.Random(zlib.crc32(f"rate:{team.abbr if team is not None else ''}:{p.id}".encode()))
    return max(0.5, min(2.0, math.exp(math.log(p.dev_rate()) * known + r.gauss(0, (1.0 - known) * 0.35))))


def seen_peak(lg, team, p):
    """The peak (CA scale) a club expects from him: the potential it sees, at the speed it sees."""
    import development
    return development.projected_peak(p, pa=seen_pa(lg, team, p), rate=seen_rate(team, p))


# ── Packages: what a deal does to the roster ─────────────────────────────────
# A player is only worth what he adds to the roster he joins: a third quarterback or a
# seventh corner earns a club little, however good he is. Many good players are not one
# star (each extra piece in a package counts for less), and a club trying to win now
# hates a deal that weakens this season's lineup with nobody to step in.

STARTERS = {"WR": 3, "OT": 2, "IOL": 3, "DT": 2, "EDGE": 2, "LB": 3, "CB": 3, "S": 2}
ROTATION = {"QB": 0, "RB": 1, "FB": 0, "WR": 1, "TE": 1, "OT": 1, "IOL": 1, "DT": 1, "EDGE": 1,
            "LB": 0, "CB": 1, "S": 1, "K": 0, "P": 0}
ROLE_SHARE = {"starter": 1.0, "rotation": 0.65, "depth": 0.30, "prospect": 0.55}
EXTRA_PIECE = 0.20        # each extra piece in a package is worth this much less than the one before
WIN_NOW = {"All-In": 1.0, "Contend": 0.85, "Last Dance": 1.0, "Playoff Push": 0.6, "Stay the Course": 0.4,
           "Retool": 0.2, "Youth Movement": 0.1, "Rebuild": 0.0, "Tank": 0.0, "Cap Reset": 0.1}
LINEUP_WEIGHT = 0.5       # share of this season's lost lineup value a full contender adds to the price


def _after(team, pos, incoming, outgoing):
    """The club's players at a position after the deal, best first."""
    out = {id(p) for p in outgoing}
    group = [p for p in team.players_at(pos) if id(p) not in out]
    group += [p for p in incoming if not isinstance(p, tuple) and p.position == pos]
    return sorted(group, key=lambda p: -p.ca)


def role(lg, team, p, incoming=(), outgoing=()):
    """What a player would be on this club after the deal: starter, rotation, depth or prospect."""
    group = _after(team, p.position, incoming, outgoing)
    i = group.index(p) if p in group else len(group)
    n = STARTERS.get(p.position, 1)
    if i < n:
        return "starter"
    if i < n + ROTATION.get(p.position, 0):
        return "rotation"
    if p.age <= 24 and seen_pa(lg, team, p) - p.ca >= 12:
        return "prospect"
    return "depth"


BONUS_DRAG = 0.15         # value a club loses per 1% of the cap in bonus it must charge early to trade a player...
BONUS_TIGHT = 2.0         # ...and up to this many times more when the charge leaves it no cap room


def bonus_drag(lg, team, outgoing):
    """
    What it costs a club to be charged now for bonus it had spread over later seasons. The bonus is already paid, so only
    the timing hurts: most for a club trying to win now or short of room, least for one clearing the books.
    """
    import negotiation as nego
    import trades
    now = trades.bonus_dead(lg, outgoing)[0] / lg.salary_cap * 100
    due = sum(p.salary - nego.salary_elsewhere(p.contract) for p in trades._players(outgoing) if p.contract)
    early = now - due / lg.salary_cap * 100
    if early <= 0:
        return 0.0
    left = (team.cap_limit(lg.salary_cap) - trades.payroll_after(lg, team, [], outgoing)) / lg.salary_cap * 100
    tight = max(0.0, min(1.0, 1.0 - left / 5.0))
    return early * BONUS_DRAG * (0.5 + WIN_NOW.get(plan_of(team), 0.4)) * (1.0 + (BONUS_TIGHT - 1.0) * tight)


def package_in(lg, team, incoming, outgoing, value):
    """
    What a package is worth to the club receiving it: each player by the role he would have,
    the biggest piece first and every extra piece for less. value(asset) is the club's own
    per-asset valuation (trades.trade_value through its eyes).
    """
    k = min(1.0, smarts())
    vals = []
    for a in incoming:
        v = value(a)
        if not isinstance(a, tuple):
            share = ROLE_SHARE[role(lg, team, a, incoming, outgoing)]
            v *= 1.0 - (1.0 - share) * k
        vals.append(v)
    vals.sort(reverse=True)
    step = EXTRA_PIECE * smarts()
    return sum(v * max(0.4, 1.0 - step * i) for i, v in enumerate(vals))


def lineup_loss(lg, team, incoming, outgoing, talent):
    """
    How much weaker this season's starting lineup gets (in value units), weighted by how much
    the club is trying to win now. talent(p) is a player's value as a player today.
    """
    w = WIN_NOW.get(plan_of(team), 0.4) * LINEUP_WEIGHT * smarts()
    if w <= 0:
        return 0.0
    loss = 0.0
    for pos in sorted({p.position for p in outgoing if not isinstance(p, tuple)}):
        n = STARTERS.get(pos, 1)
        before = sorted(team.players_at(pos), key=lambda p: -p.ca)[:n]
        after = _after(team, pos, incoming, outgoing)[:n]
        loss += max(0.0, sum(talent(p) for p in before) - sum(talent(p) for p in after))
    return loss * w


# Scheme fit (scheme_ovr.py): how much a club's valuations follow its coach's system. Every
# staff sees fit; where the coach runs football operations it carries twice the weight.
FIT_WEIGHT = 0.5
FIT_TRADE = 0.025          # trade value per scheme OVR point, at full weight


# An offense built on a running quarterback can't find one by accident: its club weighs a
# quarterback's fit more than other fit, but never above his full scheme OVR edge, so a clearly
# better passer still wins the job.
MOBILE_QB_WEIGHT = 0.75


def wants_mobile_qb(team):
    """Does the head coach's offense run through the quarterback's legs (Spread Option, Pistol, Flexbone, Veer and Shoot)?"""
    scheme = scheme_ovr.scheme_for(team, "QB")
    return "Dual Threat" in scheme_ovr.wanted_roles(scheme, "QB")[0]


def scheme_weight(team, position=None):
    w = FIT_WEIGHT * (2.0 if getattr(team, "power", None) == "Coach-led" else 1.0)
    if position == "QB" and wants_mobile_qb(team):
        w = max(w, MOBILE_QB_WEIGHT)
    return w


def fit_ca(team, p):
    """His scheme fit for this club in CA points, weighted by how much the club cares about fit."""
    from ratings import OVR_ANCHORS, OVR_SPREAD
    d = scheme_ovr.delta(p, team)
    if not d:
        return 0.0
    return d * OVR_ANCHORS[p.position][1] / OVR_SPREAD * scheme_weight(team, p.position)


def player_mult(lg, team, p):
    """Multiplier on a player's trade value for this club (1.0 = neutral)."""
    g = gm_of(team)
    if g is None:
        return 1.0
    plan = PLANS[plan_of(team)]
    m = 1.0
    if p.age <= 25:
        m *= plan["youth"] * (1.0 + (g.t("youth") - 0.5) * 0.30)
    elif p.age >= 29:
        k = min(1.0, (p.age - 28) / 3.0)
        m *= (plan["vet"] * (1.0 - (g.t("youth") - 0.5) * 0.30)) ** k
    from ratings import POSITION_VALUE
    m *= (position_value(lg, team, p.position) / POSITION_VALUE[p.position]) ** 0.6
    if p.grade >= 85:
        m *= 1.0 + (g.t("stars") - 0.5) * 0.40
    elif p.grade < 72:
        m *= 1.0 - (g.t("stars") - 0.5) * 0.30
    if p.team == team.abbr:
        m *= 1.0 + (g.t("loyalty") - 0.5) * 0.40
        if team.power == "Owner-run" or (getattr(team, "owner", None) is not None
                                         and owner_type(team.owner) == "Meddler"):
            import reputation
            if p.reputation >= 75 or reputation.fan_favourite(p):
                m *= 1.30                  # the owner won't let a star or a fan favourite go cheaply
    focus = focus_of(team)
    if p.position == "QB" and "Find a franchise QB" in focus and p.grade >= 76:
        m *= 1.30
    if p.position == "QB" and "Groom the QB's successor" in focus and p.age <= 25 and p.team != team.abbr:
        m *= 1.15
    if p.position == "QB" and "Develop the young QB" in focus and p.age >= 27 and p.team != team.abbr:
        m *= 0.80
    if ("Window is closing" in focus or "On the hot seat" in focus) and p.age >= 27 and p.grade >= 78:
        m *= 1.08
    if "Get younger" in focus:
        m *= 1.08 if p.age <= 25 else 0.90 if p.age >= 29 else 1.0
    if "Land a star" in focus and p.grade >= 85 and p.team != team.abbr:
        m *= 1.12
    if p.team != team.abbr and p.grade >= 70 and p.position != "QB" and p.position in priority_positions(team):
        m *= 1.06                          # on top of the raised need (trades.trade_value)
    if p.is_injured:
        m *= 1.0 + (g.t("risk") - 0.5) * 0.4
    m *= max(0.80, 1.0 + FIT_TRADE * scheme_weight(team, p.position) * scheme_ovr.delta(p, team))
    import locker_room
    m *= locker_room.trade_mult(lg, team, p)         # character: leaders, disruptors, asked out
    if team.power == "Coach-led":
        rec = lg.standings.get(team.abbr)
        if team.coach.team_seasons >= 2 and rec is not None and rec.games >= 4 and rec.pct < 0.5:
            m *= 1.10 if p.age >= 28 else 0.94    # a coach on the hot seat wants proven players
    m *= _noise(g, p.id, lg.year)
    return max(0.25, min(2.5, m))


def pick_mult(lg, team, year):
    g = gm_of(team)
    if g is None:
        return 1.0
    m = PLANS[plan_of(team)]["pick"] * (1.0 + (g.t("patience") - 0.5) * 0.40)
    focus = focus_of(team)
    if "Window is closing" in focus:
        m *= 0.90
    if "On the hot seat" in focus:
        m *= 0.85
    if "Stockpile draft picks" in focus:
        m *= 1.12
    # A GM values his own far-off picks more: nobody knows where he'll be in two years
    if year >= lg.year + 2:
        m *= 1.0 + (g.t("patience") - 0.5) * 0.15
    return max(0.35, min(2.0, m))


def demand(team):
    """Extra value a GM wants before saying yes to a trade (1.0 = even)."""
    g = gm_of(team)
    if g is None:
        return 1.0
    return 1.0 + (g.t("hardness") - 0.5) * 0.18


def activity(team):
    g = gm_of(team)
    return 0.5 if g is None else g.t("activity")


def spend_factor(team):
    """Free-agency budget multiplier: plan x owner wallet x GM appetite."""
    g = gm_of(team)
    o = owner_traits(team.owner)
    f = PLANS[plan_of(team)]["fa"] * (0.72 + o.spending / 20.0 * 0.56)
    if g is not None:
        f *= 1.0 + (g.t("stars") - 0.5) * 0.30 - (g.t("cap_disc") - 0.5) * 0.30
    if team.power == "Owner-run":
        f *= 1.10
    if "Cap is tight" in focus_of(team):
        f *= 0.85
    return max(0.25, min(2.0, f))


def wealth(lg, team):
    """A rich club's owner opens his wallet a little wider, a poor one's a little less."""
    import revenue
    return 1.0 + max(-0.06, min(0.06, (revenue.richness(lg, team) - 1.0) * 0.4))


def cap_reserve(lg, team):
    """Cap space a GM keeps in reserve (dollars)."""
    g = gm_of(team)
    if g is None:
        return 0
    return int(lg.salary_cap * max(0.0, (g.t("cap_disc") - 0.35) * 0.05))


# ── Contracts: re-signing, extensions and the cap plan ───────────────────────
# At the end of the re-signing window each CPU club works out what it can spend: next
# season's commitments (the deals that are ending don't count), a reserve for its draft
# picks and the minimum bodies it must still sign, and a share of the cap its plan is
# willing to fill. It then keeps its expiring players in order of how much they matter to it,
# not in roster order, while the money lasts; a star it badly wants can stretch the budget up
# to the hard cap. Players can say no too: an ambitious player on an unattractive club may
# test the market. Young core players entering the last year of a deal get extended early,
# before a big season raises their price (more often when the plan says "Lock up the young
# core", and more often for sharper GMs).

CAP_USE = {"All-In": 1.00, "Last Dance": 1.00, "Contend": 0.97, "Playoff Push": 0.95,
           "Stay the Course": 0.93, "Retool": 0.90, "Youth Movement": 0.87, "Rebuild": 0.85,
           "Tank": 0.80, "Cap Reset": 0.80}
RESIGN_AGE = 3            # years past his position's usual prime a club will still re-sign a player
RESIGN_FLOOR = 48         # below this grade a club lets him go and signs a cheaper body
CORE_OVR = 84             # a core player a club will stretch its budget for
EXTEND_AGE = 27           # extensions go to players this age or younger...
EXTEND_OVR = 80           # ...rated this high (quarterbacks EXTEND_QB)
EXTEND_QB = 76


def rookie_pool(lg, team):
    """What this club's picks in the next draft will cost."""
    from contracts import rookie_salary
    import roster_rules as rr
    y = rr.next_draft_year(lg)
    return sum(rookie_salary(rr.projected_pick(lg, yr, r, o), lg.salary_cap)
               for yr, r, o in rr.tradable_picks(lg, team.abbr) if yr == y)


def cap_plan(lg, team, leaving=()):
    """
    The club's money for next season: (soft budget for new deals, hard room under the cap).
    leaving: players whose deals are ending (their salaries don't count).
    """
    from contracts import min_salary
    from ratings import ROSTER_MINIMUM
    cap = team.cap_limit(lg.salary_cap)          # with what it rolled over
    gone = {p.id for p in leaving}
    committed = sum(p.salary for p in team.roster if p.id not in gone) + team.dead_cap
    counts = {}
    for p in team.roster:
        if p.id not in gone:
            counts[p.position] = counts.get(p.position, 0) + 1
    bodies = sum(max(0, n - counts.get(pos, 0)) for pos, n in ROSTER_MINIMUM.items())
    reserve = rookie_pool(lg, team) + bodies * min_salary(lg.salary_cap) + cap_reserve(lg, team)
    hard = cap - committed - rookie_pool(lg, team)
    soft = cap * CAP_USE.get(plan_of(team), 0.93) - committed - reserve
    if "Cap is tight" in focus_of(team):
        soft -= cap * 0.03
    import revenue
    if revenue.floor_gap(lg, team):
        soft = max(soft, min(hard, cap * CAP_USE["Contend"] - committed - reserve))
    return soft, hard


# ── The open market ──────────────────────────────────────────────────────────

BIDS = (8, 7, 6, 5, 5)       # most offers a club puts in, by round
DEALS = (4, 3, 3, 3, 3)      # ...and most players it signs
OPENING_BID = 0.92           # first offer against the most it would pay
TASTE = 6.0                  # how much clubs' views of the same free agent differ (CA points)
CUT_ROUND, CUT_EDGE = 2, 8   # from this round on a starter this much (CA) worse than a free agent can be cut for him
LEFT_OVER = (78, 12, 0.3)    # a player this good (grade) who beats a starter by this much (CA) counts as this big a need
STAR = 84                    # a star (grade) who would be that much better than a starter is a need from day one, and clubs...
STAR_NEED = 50               # ...want him more the bigger the step up (CA points above LEFT_OVER for a full point of need)
STAR_PUSH = 2                # ...restructure up to this many deals, or cut the man he replaces, to fit him in
STAR_RAISE = 1.12            # ...pay this much more than planned if his agent asks for it
STAR_LATE = 0.8              # ...and bid each other up to this share of his full value, however low his price has fallen
REBUILDING = ("Rebuild", "Tank", "Youth Movement", "Cap Reset")
BACKUP_ROUND = 3             # from this round on clubs also shop for the first man off the bench...
BACKUP_PAY = 0.028           # ...at no more than this share of the cap


def spoken_for(lg, team):
    """Cap room a club won't spend on free agents: its draft class, if still to come, and a few cheap bodies."""
    from contracts import min_salary
    from settings import settings
    pool = rookie_pool(lg, team) if lg.phase == "free_agency" and lg.draft_class else 0
    return pool + min_salary(lg.salary_cap) * 4 + cap_reserve(lg, team) / max(1.0, settings["ai_fa_aggression"])


# A big season raises a player's price more than it should. NFL 2015-25, 1,025 veteran deals: pay follows last season about
# four times as much as the one before, while the next season follows it only twice as much. That is 15-25% too much money
# for a man whose last season was far above his usual level, and the ones who move go to worse clubs than they left.
BIG_YEAR = (0.10, 0.30, 0.70)     # production rank over ability rank: where it starts, how much more is the full effect; and
#                                   the lowest production rank that counts as a good season
BIG_YEAR_PAY = 0.35               # most a club overpays for it
BIG_YEAR_ASK = 0.15               # ...and what his agent adds when his own club calls
BIG_YEAR_NEWS = 1.12              # paid this much over his usual price: it makes the news
BIG_YEAR_OUT = ("K", "P", "FB", "OT", "IOL")      # nobody reads a career year off their numbers


def big_year(lg, p):
    """0-1: how far his last season was above his usual level."""
    ev = getattr(p, "season_eval", None) or {}
    if ev.get("year") != lg.year or p.position in BIG_YEAR_OUT or ev["prod_pct"] < BIG_YEAR[2] or p.grade < 68:
        return 0.0
    return max(0.0, min(1.0, (ev["prod_pct"] - ev["ca_pct"] - BIG_YEAR[0]) / BIG_YEAR[1]))


def big_year_pull(lg, team, p, room):
    """0-1: how much this club falls for it: clubs that missed the playoffs and have money do, analytics GMs hardly."""
    b = big_year(lg, p)
    if not b:
        return 0.0
    g = gm_of(team)
    hungry = 1.0 if lg.playoff_exit.get(team.abbr, -1) < 0 else 0.35
    money = max(0.0, min(1.0, room / lg.salary_cap / 0.12))
    return min(1.0, b * hungry * money * (1.25 - g.t("analytics") if g is not None else 0.75))


def _make_way(lg, team, p, price, room, old):
    """
    How a club fits a star it has no room for: cutting the starter he replaces (old, or None), then restructuring
    deals. Returns (player to cut or None, [ids of players to restructure]), or None if that isn't enough.
    """
    import free_agency as fa
    cut = None
    if old is not None and not (old.tender or old.on_rookie_deal):
        saves = old.salary - fa.release_cost(lg, team, old, june1=True)[0]
        if saves > 0:
            cut, room = old, room + saves
    if price <= room:
        return cut, []
    if plan_of(team) in REBUILDING and p.age > 28:
        return None                                 # no borrowing from later years for a short-term fix
    push = []
    for freed, x, _amount in _restructures(lg, team):
        if x is cut or len(push) >= STAR_PUSH:
            continue
        push.append(x.id)
        room += freed
        if price <= room:
            return cut, push
    return None


def market_offers(lg, team, rng=random, only=None):
    """
    A CPU club's offers for this round of free agency, [(player, offer)], according to its front office: how much
    the plan and owner let it spend, whether the GM chases stars or bargains, whether a rebuilding club looks at
    anyone over 28, and whether an analytics GM passes on mid-priced veterans to protect compensatory picks.
    only: the free agents to consider (default: all of them).
    """
    import bidding
    import free_agency as fa
    import revenue
    from contracts import deal_length, market_value
    from settings import settings
    g = gm_of(team)
    mode = plan_of(team)
    rnd = min(lg.fa_wave, len(BIDS) - 1)
    aggr = settings["ai_fa_aggression"]
    eager = max(1.0, aggr)           # above 1 clubs also pay more, save less room and settle for smaller upgrades
    spend = spend_factor(team) * wealth(lg, team)
    if revenue.floor_gap(lg, team):
        spend = max(spend, 1.0)      # it has to spend: the league's floor is a four-year count
    hungry = min(1.4, 0.55 + spend * 0.45) * eager
    most, deals = max(1, round(BIDS[rnd] * hungry)), max(1, round(DEALS[rnd] * hungry))
    room = team.cap_space(lg.salary_cap) - spoken_for(lg, team) - bidding.held(lg, team.abbr)
    street = fa.pool(lg) if only is None else only
    wants = dict(needs(team))
    stars = set()
    for p in street:                     # a big upgrade on your starter is a need: a star at once, others if still there
        if p.grade < (LEFT_OVER[0] if rnd >= 1 else STAR):
            continue
        have = sorted((x.ca for x in team.players_at(p.position)), reverse=True)
        jobs = STARTERS.get(p.position, 1)
        gain = p.ca - have[jobs - 1] if len(have) >= jobs else 99
        if gain >= LEFT_OVER[1]:
            want = LEFT_OVER[2]
            if p.grade >= STAR:
                stars.add(p.id)
                want += min(1.0, (gain - LEFT_OVER[1]) / STAR_NEED)
            wants[p.position] = max(wants.get(p.position, 0), want)
    ranked = sorted(wants.items(), key=lambda kv: -kv[1])
    # Star-chasers (and clubs out to land a star) look at the best names first, whatever the depth chart says
    if g is not None and (g.t("stars") >= 0.72 or "Land a star" in focus_of(team)) and rnd <= 1 and spend >= 0.9:
        top = sorted({p.position for p in street if p.grade >= 82}, key=lambda pos: -wants.get(pos, 0))[:2]
        ranked = [(pos, max(wants.get(pos, 0), 0.12)) for pos in top] + [kv for kv in ranked if kv[0] not in top]
    out, cut = [], False
    for pos, need in ranked:
        if len(out) >= most:
            break
        have = sorted(team.players_at(pos), key=lambda x: -x.ca)
        jobs = STARTERS.get(pos, 1)
        backup = need < 0.10 / aggr or (rnd >= BACKUP_ROUND and rng.random() < 0.5)
        if backup and rnd < BACKUP_ROUND and lg.phase == "free_agency":
            continue
        place = jobs - 1 + (1 if backup else 0)
        bar = have[place].ca if len(have) > place else 0
        pool = [p for p in street if p.position == pos and p.ca > bar + 3 / eager]
        if mode in REBUILDING:
            pool = [p for p in pool if p.age <= (33 if pos in ("QB", "K", "P") else 28) or p.grade < 72]
        if pos == "QB" and "Develop the young QB" in focus_of(team):
            pool = [p for p in pool if p.age < 27 or p.grade < 70]            # nobody to block the kid
        if g is not None and g.t("analytics") >= 0.7 and rnd <= 1:
            # protect compensatory picks: skip mid-priced veterans who left another club
            pool = [p for p in pool if not (p.fa_origin and p.fa_origin[0] != team.abbr
                                            and 72 <= p.grade < 82 and rng.random() < 0.6)]
        if not pool or (rng.random() > (0.80 + (activity(team) - 0.5) * 0.4) * aggr
                        and not any(p.id in stars for p in pool)):
            continue
        thrifty = g is not None and g.t("cap_disc") >= 0.75 and g.t("stars") < 0.45

        def liking(p):
            v = fa.player_value(p) + fit_ca(team, p) + rng.gauss(0, TASTE) + 6.0 * big_year_pull(lg, team, p, room)
            return v - fa.asking(lg, p) / lg.salary_cap * 400 if thrifty else v
        tried = 0
        for p in sorted(sorted(pool, key=lambda p: -p.ca)[:14], key=liking, reverse=True):
            if tried >= 2 or len(out) >= most:
                break
            price = fa.asking(lg, p) * rng.uniform(0.95, 1.12) * (1.0 + min(need, 0.5) * 0.05) * (1 + 0.2 * (eager - 1))
            if g is not None:
                price *= 1.0 + (g.t("stars") - 0.5) * 0.12 - (g.t("cap_disc") - 0.5) * 0.10
            price *= 1.0 + BIG_YEAR_PAY * big_year_pull(lg, team, p, room)
            starts = len(have) < jobs or p.ca > have[jobs - 1].ca
            if not starts:
                price = min(price, lg.salary_cap * BACKUP_PAY)
            star = starts and p.id in stars
            years = deal_length(p, lg.salary_cap)
            top = price
            if star:                                # his agent says what it takes, and nobody lets a star go cheap
                seen = bidding.standing(lg, p, bidding.offer(team.abbr, p, price, years))
                price = max(price, min(price * STAR_RAISE, price / max(0.5, seen) * 1.01))
                top = max(price, market_value(p, lg.salary_cap) * STAR_LATE)
            old, push = None, []
            share = spend * eager
            if starts and p.grade >= LEFT_OVER[0]:
                share = max(share, 1.0 if star else 0.8)         # careful clubs still find the money for a star
            if star and price > room:
                way = None if cut else _make_way(lg, team, p, price, room, have[jobs - 1] if len(have) >= jobs else None)
                if way is None:
                    continue
                cut = True
                old, push = way
                top = price
            elif price > room * min(1.0, share):
                # no room as things stand, but a clearly better player can take an expensive starter's place, and
                # late in the market a deal can be restructured for him
                if cut or not starts or rnd < CUT_ROUND:
                    continue
                cut = True                          # one such move at a time
                if len(have) >= jobs and p.ca >= have[jobs - 1].ca + CUT_EDGE:
                    old = have[jobs - 1]
                    saves = old.salary - fa.release_cost(lg, team, old, june1=True)[0]
                    if old.tender or old.on_rookie_deal or price > max(0, room) + saves:
                        old = None
                if old is None:
                    if lg.phase != "draft" or p.grade < LEFT_OVER[0] - 3 or mode in REBUILDING:
                        continue
                    push = next(([x.id] for freed, x, _amount in _restructures(lg, team) if freed + room >= price), None)
                    if push is None:
                        continue
            else:
                top = max(price, min(top, room))
            # sold on his big season, a club opens with its best offer instead of waiting to see what it takes
            first = OPENING_BID + (1.0 - OPENING_BID) * big_year_pull(lg, team, p, room)
            b = bidding.offer(team.abbr, p, price * first, years, top=top)
            b["most"] = deals
            if old is not None:
                b["cut"] = old.id
            if push:
                b["push"] = push
            out.append((p, b))
            tried += 1
    return out


# ── Cap moves: restructures and cap cuts ─────────────────────────────────────

ROOM_WANTED = 0.10        # share of the cap a club trying to win now wants free before it re-signs its own
ROOM_MOVES = 2            # deals it will restructure for that in one offseason
CASUALTY_OVER = (1.25, 0.20)   # a veteran is cut when he costs this many times what his play is worth (less this for a cap-disciplined GM)...
CASUALTY_SAVES = 0.002    # ...and what he is still to be paid this season is this much (share of the cap) more than a man as good would cost
CASUALTY_MOST = 5         # cap cuts a club makes before free agency


def _restructures(lg, team):
    """[(room it frees, player, amount)] for deals this club could push into later years, best first."""
    import negotiation as nego
    from ratings import AGE_CURVES
    out = []
    for p in team.roster:
        if p.on_rookie_deal or p.holdout or p.age > AGE_CURVES[p.position][1] + 1 or p.grade < 72:
            continue                                # nobody it may want to be rid of next year
        x = nego.convertible(p.contract, lg.salary_cap)
        if x:
            n = min(nego.RESTRUCTURE_YEARS, p.contract["years"])
            out.append((x * (1.0 - 1.0 / n), p, x))
    return sorted(out, key=lambda o: -o[0])


def push_for(lg, team, pid):
    """(room, player, amount) of the restructure a club has in mind for this player's deal, or None."""
    return next((r for r in _restructures(lg, team) if r[1].id == pid), None)


def restructure(lg, team, p, amount):
    """Turn part of a player's salary into a bonus spread over the rest of his deal."""
    import negotiation as nego
    from contracts import fmt_money
    freed = nego.restructure(p.contract, amount)
    lg.add_transaction(f"{team.abbr} restructured the contract of {p.position} {p.name} ({fmt_money(freed)} of cap room)")
    return freed


def cap_casualties(lg, team):
    """[(what the cut gains, player)]: veterans paid well beyond what their play would cost to replace, worst deals first."""
    import negotiation as nego
    from contracts import market_value
    from ratings import ROSTER_MINIMUM
    g = gm_of(team)
    cap = lg.salary_cap
    over = CASUALTY_OVER[0] - CASUALTY_OVER[1] * (g.t("cap_disc") if g is not None else 0.5)
    counts = team.position_counts()
    out = []
    for p in team.roster:
        c = p.contract
        if not c or c["years"] <= 0 or p.on_rookie_deal or p.tender or p.ps or counts[p.position] <= ROSTER_MINIMUM[p.position]:
            continue
        worth = market_value(p, cap)
        gain = p.salary - nego.dead_split(c, False)[0] - worth      # the rest of his bonus is charged whether he stays or goes
        if p.salary > worth * over and gain >= cap * CASUALTY_SAVES:
            out.append((gain, p))
    return sorted(out, key=lambda o: (-o[0], o[1].id))[:CASUALTY_MOST]


def cut_casualties(lg, team):
    """Before free agency a club releases the veterans whose play no longer fits their pay, and takes the dead money."""
    import free_agency as fa
    from ratings import ROSTER_MINIMUM
    for _gain, p in cap_casualties(lg, team):
        if team.position_counts()[p.position] > ROSTER_MINIMUM[p.position]:
            fa.release(lg, team, p)


def make_room(lg, team, rng=random):
    """Clubs trying to win now push money into later years before they re-sign their own players."""
    g = gm_of(team)
    if g is None or plan_of(team) not in ("All-In", "Last Dance", "Contend"):
        return
    keen = 0.75 - 0.6 * g.t("cap_disc") + (0.25 if plan_of(team) != "Contend" else 0.0)
    leaving = [p for p in team.roster if p.contract and p.contract["years"] <= 0]
    for _room, p, x in _restructures(lg, team)[:ROOM_MOVES]:
        if cap_plan(lg, team, leaving=leaving)[1] >= ROOM_WANTED * lg.salary_cap or rng.random() > keen:
            break
        restructure(lg, team, p, x)


def get_under_cap(lg, team):
    """A CPU club over the cap restructures good players' deals, then releases those worth least for their money."""
    import free_agency as fa
    import negotiation as nego
    import trades
    from ratings import ROSTER_MINIMUM
    from settings import settings
    if not settings["hard_cap"]:
        return
    for _room, p, x in _restructures(lg, team):
        short = -team.cap_space(lg.salary_cap)
        if short <= 0:
            return
        n = min(nego.RESTRUCTURE_YEARS, p.contract["years"])
        restructure(lg, team, p, min(x, int(short / (1.0 - 1.0 / n)) + 1000))
    for _ in range(6):
        if team.cap_space(lg.salary_cap) >= 0:
            return
        counts = team.position_counts()
        best = None
        for p in team.roster:
            if not p.contract or counts[p.position] <= ROSTER_MINIMUM[p.position] or p.ps or p.ir:
                continue
            saves = p.salary - fa.release_cost(lg, team, p, june1=True)[0]
            if saves <= lg.salary_cap * 0.002:
                continue
            score = trades.trade_value(p, lg, team) / (saves / lg.salary_cap * 100)
            if best is None or score < best[0]:
                best = (score, p)
        if best is None:
            return
        fa.release(lg, team, best[1], june1=True)


def resign_wanted(lg, team, p, rank):
    """Does the club want this expiring player back? rank: his place at his position (0 = best)."""
    from ratings import AGE_CURVES, ROSTER_TEMPLATE
    prime_end = AGE_CURVES[p.position][1]
    g = gm_of(team)
    mode = plan_of(team)
    loyal = g.t("loyalty") if g else 0.5
    max_age = prime_end + RESIGN_AGE + (1 if loyal >= 0.75 else 0)
    if mode in ("Rebuild", "Tank") and p.grade < CORE_OVR:
        max_age = min(max_age, prime_end)
    if p.age > max_age and not (p.grade >= 82 and p.age <= prime_end + 5 and mode not in SELLERS):
        return False
    if rank >= max(1, ROSTER_TEMPLATE[p.position] - 1) or p.grade < RESIGN_FLOOR:
        return False
    if mode == "Cap Reset" and p.grade < 80:
        return False
    return True


def tests_market(lg, team, p, rng=random):
    """Does the player turn the club down and test free agency?"""
    from free_agency import team_appeal
    amb = p.hidden.get("ambition", 50) / 100.0
    chance = 0.04 + max(0.0, 1.1 - team_appeal(lg, team, p)) * 0.5 * amb
    if p.morale >= 75:
        chance *= 0.6
    chance += 0.10 * big_year(lg, p)               # he can cash in on his big season
    g = gm_of(team)
    if g is not None:
        chance *= 1.3 - g.t("loyalty") * 0.6       # loyal GMs find the extra dollar to keep him
    return rng.random() < min(0.30, chance)


def resign_choices(lg, team, rng=random):
    """
    Which expiring players this club keeps: [(player, salary, years)], the ones it wanted who
    turned it down, in the order it made its calls, and whom it tags instead: (player, kind) or None.
    """
    from contracts import asking_salary, contract_length
    from free_agency import player_value
    expiring = [p for p in team.roster if p.contract and p.contract["years"] <= 0]
    if not expiring:
        return [], [], None
    soft, hard = cap_plan(lg, team, leaving=expiring)
    wanted = []
    for p in expiring:
        group = sorted(team.players_at(p.position, include_inactive=True), key=lambda x: -player_value(x))
        if resign_wanted(lg, team, p, group.index(p)):
            wanted.append(p)
    import trades
    wanted.sort(key=lambda p: -trades.trade_value(p, lg, team))
    keep, walked, tag = [], [], None
    for p in wanted:
        ask = int(asking_salary(p, lg.salary_cap, 1.0) * rng.uniform(0.92, 1.03) * (1.0 + BIG_YEAR_ASK * big_year(lg, p)))
        # A star, or a cheap starter, is worth stretching the budget for (up to the hard cap)
        starter = sorted(team.players_at(p.position, include_inactive=True),
                         key=lambda x: -x.ca).index(p) < STARTERS.get(p.position, 1)
        core = p.grade >= CORE_OVR or (p.position == "QB" and p.grade >= 78) or \
            (starter and ask <= lg.salary_cap * 0.04)
        room = hard if core else soft
        if ask > room:
            continue
        leaves = tests_market(lg, team, p, rng)
        if leaves or (p.grade >= TAG_OVR and rng.random() < TALKS_STALL):
            kind = None if tag else tag_choice(lg, team, p, hard, rng)
            if kind:
                import tenders
                tag = (p, kind)
                amt = tenders.tag_amount(lg, p, kind)
                soft -= amt
                hard -= amt
                continue
            if leaves:
                walked.append(p)
                continue
        keep.append((p, ask, contract_length(p)))
        soft -= ask
        hard -= ask
    return keep, walked, tag


def rising(lg, team, p):
    """Already a starter and on course to be a core player: cheaper to pay now than after he gets there."""
    from ratings import grade_from_ca
    bar = EXTEND_QB if p.position == "QB" else EXTEND_OVR
    return p.grade >= bar - 5 and grade_from_ca(seen_peak(lg, team, p), p.position) >= bar + 4


def extension_targets(lg, team, rng=random):
    """Young core players in the last year of their deals this club extends now: [(player, apy, years)]."""
    from contracts import asking_salary, contract_length
    g = gm_of(team)
    if g is None or plan_of(team) == "Tank":
        return []
    base = 0.30 + (0.30 if "Lock up the young core" in focus_of(team) else 0.0) + (judgement(g) - 10) / 40.0
    out = []
    soft, _ = cap_plan(lg, team)
    cands = [p for p in team.roster if p.contract and p.contract["years"] == 1 and not p.holdout
             and p.contract.get("signed") != lg.year
             and p.age <= EXTEND_AGE and (p.grade >= (EXTEND_QB if p.position == "QB" else EXTEND_OVR)
                                          or rising(lg, team, p))]
    if plan_of(team) in ("Rebuild", "Youth Movement"):
        cands = [p for p in cands if p.age <= 25]
    import trades
    for p in sorted(cands, key=lambda p: -trades.trade_value(p, lg, team)):
        if rng.random() > base:
            continue
        # his agent's price for a re-signing now (a happy player gives a hometown discount)
        apy = int(asking_salary(p, lg.salary_cap) * (1.0 - (p.morale - 60) / 400.0) * rng.uniform(0.97, 1.05))
        years = max(3, min(5, contract_length(p) + 1))
        raise_ = apy - p.salary
        if raise_ > soft:
            continue
        out.append((p, apy, years))
        soft -= raise_
    return out


# ── Tags, tenders, offer sheets and options (the rules are in tenders.py) ────

TAG_OVR = 80              # a club tags a player at least this good (quarterbacks EXTEND_QB)...
TAG_PREMIUM = 1.55        # ...while the tag costs no more than this times his market price
TAG_WILL = 0.90           # how often a club that could tag such a player does
TALKS_STALL = 0.32        # how often a player this good and his club can't agree in time, and it tags him instead
TAG_DEAL = 0.50           # how often a tagged player and his club agree a long deal before camp
OPTION_BAR = 0.95         # a fifth year is worth it from this share of its price in market value
SHEET_WILL = 0.002        # how often the keenest rival bids for a restricted player worth his price, per wave
SHEET_WILL_FREE = 0.10    # ...for one on the transition tag, who costs no pick
SHEET_OVERPAY = (1.04, 1.18)     # a bid has to be rich enough that his club may not match


def worth_on(lg, team, p, apy, years):
    """What the player is worth to this club (trade value) on these terms."""
    import trades
    old = p.contract
    p.contract = {"salary": int(apy), "years": int(years)}
    try:
        return trades.trade_value(p, lg, team)
    finally:
        p.contract = old


def tag_choice(lg, team, p, room, rng=random):
    """Does a CPU club tag a player it could not agree a deal with? 'franchise', 'transition' or None."""
    import tenders
    from contracts import market_value
    from ratings import AGE_CURVES
    if p.grade < (EXTEND_QB if p.position == "QB" else TAG_OVR) or p.age > AGE_CURVES[p.position][1] + 2:
        return None
    if rng.random() > TAG_WILL * (0.5 if plan_of(team) in SELLERS else 1.0):
        return None
    most = min(room, market_value(p, lg.salary_cap) * TAG_PREMIUM)
    for kind in tenders.TAG_TOP:               # the transition tag only when the franchise tag costs too much
        if tenders.tag_amount(lg, p, kind) <= most and tenders.can_tag(lg, team, p, kind)[0]:
            return kind
    return None


def tender_choice(lg, team, p):
    """The tender a CPU club puts on a restricted or exclusive rights player, or None."""
    import tenders
    from contracts import market_value
    from free_agency import player_value
    group = sorted(team.players_at(p.position, include_inactive=True), key=lambda x: -player_value(x))
    if not resign_wanted(lg, team, p, group.index(p)):
        return None
    if tenders.status(lg, p) == "exclusive":
        return "exclusive"
    value = market_value(p, lg.salary_cap)
    expiring = [x for x in team.roster if x.contract and x.contract["years"] <= 0]
    soft, _ = cap_plan(lg, team, leaving=expiring)
    for level in ("first", "second", "match"):
        amt = tenders.tender_amount(lg, p, level)
        if amt <= value * 1.05 and amt <= soft:
            return level
    return None


def sheet_bid(lg, p, rng=random):
    """The CPU club that signs a restricted player to an offer sheet: (club, apy, years) or None."""
    import roster_rules as rr
    import tenders
    import trades
    from contracts import asking_salary, contract_length, min_salary
    ask = asking_salary(p, lg.salary_cap, 1.0)
    years = max(2, contract_length(p))
    best = None
    for club in lg.teams.values():
        if club.abbr in (lg.user_abbr, p.team) or plan_of(club) == "Cap Reset":
            continue
        ahead = sum(1 for x in club.players_at(p.position) if x.grade >= p.grade - 1)
        if ahead >= STARTERS.get(p.position, 1) or not tenders.can_sheet(lg, club, p)[0]:
            continue
        apy = int(ask * rng.uniform(*SHEET_OVERPAY))
        if apy > club.cap_space(lg.salary_cap) - cap_reserve(lg, club) - 4 * min_salary(lg.salary_cap):
            continue
        pick = tenders.sheet_pick(lg, club, p)
        cost = trades.trade_value(("pick",) + pick, lg, club) if pick else 0.0
        gain = worth_on(lg, club, p, apy, years) - cost
        if gain > 0 and (best is None or gain > best[0]):
            best = (gain, club, apy, years)
    if best is None:
        return None
    will = SHEET_WILL if tenders.compensation(p) else SHEET_WILL_FREE
    return best[1:] if rng.random() < will else None


def match_sheet(lg, team, p, sheet):
    """Does his club match the offer sheet? The player on those terms against the pick it would get."""
    import tenders
    import trades
    if not tenders.can_match(lg, team, p, sheet):
        return False
    pick = tenders.sheet_pick(lg, lg.teams[sheet["from"]], p)
    price = trades.trade_value(("pick",) + pick, lg, team) if pick else 0.0
    return worth_on(lg, team, p, sheet["apy"], sheet["years"]) > price


def tag_deal(lg, team, p, rng=random):
    """The long deal a CPU club and its tagged player agree before camp: (salary, years) or None."""
    from contracts import asking_salary, contract_length
    if plan_of(team) in ("Tank", "Rebuild") or rng.random() > TAG_DEAL:
        return None
    apy = int(asking_salary(p, lg.salary_cap) * rng.uniform(0.98, 1.08))
    if apy > team.cap_space(lg.salary_cap) + p.salary:
        return None
    return apy, max(3, min(5, contract_length(p) + 1))


def wants_option(lg, team, p, amount):
    """Is a first-round pick's fifth year worth its guaranteed price, given where he is heading?"""
    from contracts import market_value
    from ratings import grade_from_ca
    value = market_value(p, lg.salary_cap)
    heading = grade_from_ca(seen_peak(lg, team, p), p.position)
    hope = 1.0 + max(0.0, min(0.35, (heading - p.grade) * 0.05))      # still growing: it is two seasons away
    if p.position == "QB":
        hope += 0.15
    return value * hope >= amount * OPTION_BAR


# ── Development choices ──────────────────────────────────────────────────────
# Before camp every CPU staff sets a training focus for each player, as the user can for his
# own: a young player works on the most important part of his game where he is weakest; a
# veteran past his prime works on his body to slow the loss of speed. A good teaching staff
# gets the call right more often; a poor one guesses. Playing time
# for young players goes to the ones with real upside (team.depth_score).

def training_choice(lg, team, p, rng=random):
    """The staff's training focus for one player (None = Balanced)."""
    from ratings import POSITION_DISPLAY_GROUPS, POSITION_WEIGHTS, ATTRIBUTES, AGE_CURVES
    import gameday
    import staff
    groups = list(POSITION_DISPLAY_GROUPS[p.position])
    quality = gameday.sharpen(staff.dev_rating(team, p.position), fx()) / 20.0
    if rng.random() > 0.35 + 0.6 * quality:
        return rng.choice([None] + groups)                 # the staff's guess
    if p.age > AGE_CURVES[p.position][1]:
        return "Physical"                                  # keep the legs
    w = POSITION_WEIGHTS[p.position]
    best, best_score = None, 0.0
    for g in groups:
        attrs = [a for a in p.attrs if ATTRIBUTES[a][2] == g and w.get(a, 0) > 0]
        if not attrs:
            continue
        weight = sum(w[a] for a in attrs)
        avg = sum(p.attrs[a] * w[a] for a in attrs) / weight
        score = weight * (100 - avg)
        if score > best_score:
            best, best_score = g, score
    return best


def offseason_training(lg):
    """Every CPU staff sets its players' training focus for the coming season."""
    for t in lg.teams.values():
        if t.abbr == lg.user_abbr:
            continue
        r = random.Random(zlib.crc32(f"train:{t.abbr}:{lg.year}".encode()))
        for p in t.roster:
            p.training_focus = training_choice(lg, t, p, r)


# ── Plan-aware draft board ───────────────────────────────────────────────────

def board_value(lg, team, p, needs, est_ca, est_pa):
    g = gm_of(team)
    risk = g.t("risk") if g else 0.5
    mode = plan_of(team)
    w_pa = 0.42 + 0.26 * risk + (0.06 if mode in ("Rebuild", "Tank", "Youth Movement") else 0.0) \
        - (0.06 if mode in ("All-In", "Last Dance") else 0.0)
    # half his ceiling, half the peak this club expects at the development speed it sees in him
    import development
    ceil = (est_pa + development.projected_peak(p, pa=est_pa, rate=seen_rate(team, p), ca=est_ca)) / 2.0
    v = est_ca * (1 - w_pa) + ceil * w_pa + position_value(lg, team, p.position) * 22
    v -= (p.age - 21) * (1.2 + (g.t("youth") if g else 0.5) * 1.6)
    bpa = g.t("bpa") if g else 0.5
    v += needs.get(p.position, 0) * 9 * (1.6 - 1.2 * bpa)
    import draft_classes
    v += draft_classes.run_value(lg, p, needs.get(p.position, 0))   # before his position runs dry
    v += fit_ca(team, p) * (1 - w_pa)     # how his game suits the system (his ceiling is still open)
    focus = focus_of(team)
    if p.position == "QB" and "Find a franchise QB" in focus:
        v += 6
    elif p.position == "QB" and "Groom the QB's successor" in focus:
        v += 4
    elif p.position == "QB" and "Develop the young QB" in focus:
        v -= 6
    elif p.position != "QB" and p.position in priority_positions(team):
        v += 3                             # even a best-player-available GM leans toward his priority
    if p.position in ("K", "P"):
        v -= 22
    if p.position == "FB":
        v -= 12
    import reputation
    v += reputation.board_hype(team, p)    # an owner who sells tickets wants the famous college star
    if g is not None:
        v *= _noise(g, p.id, lg.year) ** 0.35
    return v


def record_pick(lg, team, player, rnd, pick):
    g = gm_of(team)
    if g is not None:
        g.picks.append((lg.year, player.id, rnd, pick, player.position))
        g.picks = g.picks[-80:]


# ── Trade-deal flavour text ───────────────────────────────────────────────────

def describe(team):
    mode = plan_of(team)
    return {"All-In": "all-in", "Contend": "contending", "Last Dance": "last-dance",
            "Playoff Push": "playoff-chasing", "Stay the Course": "steady", "Retool": "retooling",
            "Youth Movement": "youth-movement", "Rebuild": "rebuilding", "Tank": "tanking",
            "Cap Reset": "cap-strapped"}[mode]


# ── Who a GM deals with: division rivals and old quarrels ────────────────────
# NFL trades, 2002-2026 (nflverse, 1,662 two-club deals): 3.5% were between division opponents, when 9.7% of all
# pairs of clubs share a division. CPU clubs pick their trading partners accordingly, and a GM asks the user for
# more when they share a division or can't stand each other (rivalry.py).
#
# GMs also remember (GM.memory): the player who became a star after they let him go, the one who was never the same
# after they paid for him, the pick that turned into somebody, the restricted player a rival took. The quarrel is
# with the man in the other chair: it follows him to a new club and mostly ends when he is replaced. It fades every
# year, and hard bargainers make more of it.

DIVISION_TRADE = 0.34           # how often a CPU club deals with a division opponent, against any other club
RIVAL_ASK = (0.04, 0.08)        # more value asked of a division opponent, and on top of it at full heat
OUTSIDE_ASK = 0.05              # ...and of a rival from another division, at full heat
GRUDGE_ASK = 0.20               # ...and of a man he holds a full (100) grudge against
MAX_ASK = 0.25
GRUDGE_FADE = 0.70
GRUDGE_MIN = 6.0
STAR_LEFT = (80, 4)             # a player he gave up: at least this good now, and this much better than he was then
FLOP = (76, 6, 30)              # a player he got: at least this good then, this much worse now, no older than this then
PICK_STAR = 82                  # a pick he gave up became a player this good
NO_STARS = ("FB", "K", "P")     # nobody loses sleep over these
REVIEW_SEASONS = 2              # how long after a trade it can still sting


def manager(lg, team):
    """Whoever runs the club: the GM's name, or "YOU"."""
    g = gm_of(team)
    return "YOU" if g is None else g.name


def remember(lg, team, other, weight, why):
    """This club's GM adds a grudge against the other club's GM. The user does his own remembering."""
    g = gm_of(team)
    if g is None or team is other:
        return False
    g.memory = [m for m in g.memory or [] if m["why"] != why]
    g.memory.append({"club": other.abbr, "who": manager(lg, other), "year": lg.year, "w": float(weight), "why": why})
    return True


def grudges(lg, team, other):
    """What this club's GM holds against the other club's: [(weight, why, year)], the worst first."""
    g = gm_of(team)
    if g is None or not g.memory or team is other:
        return []
    who = manager(lg, other)
    out = []
    for m in g.memory:
        if m["who"] == who:
            out.append((m["w"], m["why"], m["year"]))
        elif m["club"] == other.abbr:                 # the man he blamed is gone; the badge still stings a little
            out.append((m["w"] * 0.3, m["why"], m["year"]))
    return sorted(out, reverse=True)


def grudge(lg, team, other):
    return min(100.0, sum(w for w, _why, _y in grudges(lg, team, other)))


def rival_ask(lg, team, other):
    """Extra value asked because the two clubs are rivals."""
    import rivalry
    h = rivalry.heat(lg, team.abbr, other.abbr) / 100.0
    if rivalry.same_division(lg, team.abbr, other.abbr):
        return RIVAL_ASK[0] + RIVAL_ASK[1] * h
    return OUTSIDE_ASK * h if h * 100 >= rivalry.HEATED else 0.0


def deal_ask(lg, team, other):
    """Extra share of value this club's GM wants from this particular club (0.0 = nothing special)."""
    g = gm_of(team)
    if g is None or other is None or team is other:
        return 0.0
    return min(MAX_ASK, rival_ask(lg, team, other)
               + GRUDGE_ASK * grudge(lg, team, other) / 100.0 * (0.6 + 0.8 * g.t("hardness")))


def deal_odds(lg, a, b):
    """How readily two clubs pick up the phone to each other, against any other pair (CPU trade partners)."""
    import rivalry
    w = DIVISION_TRADE if rivalry.same_division(lg, a.abbr, b.abbr) else 1.0
    return w * (1.0 - 0.7 * max(grudge(lg, a, b), grudge(lg, b, a)) / 100.0)


def stance(lg, team, other):
    """What this GM thinks about dealing with the other club, as short lines for the trade screen and club page."""
    import rivalry
    if gm_of(team) is None or team is other:
        return []
    out = []
    if rival_ask(lg, team, other) > 0:
        feel = (rivalry.level(rivalry.heat(lg, team.abbr, other.abbr)) or "Division opponents").lower()
        out.append(f"{feel[0].upper()}{feel[1:]}, so they want about {round(rival_ask(lg, team, other) * 100)}% more from you")
    held = grudges(lg, team, other)
    if held and held[0][0] >= GRUDGE_MIN:
        out.append(f"GM {gm_of(team).name} hasn't forgotten: {held[0][1]}")
    return out


def log_trade(lg, a, b, a_gives, b_gives):
    """Keep what both sides gave, to look back on (review_trades)."""
    def side(assets):
        return [["pick", x[1], x[2], x[3]] if isinstance(x, tuple) else ["man", x.id, round(x.grade, 1), x.age]
                for x in assets]
    lg.trade_log.append({"year": lg.year, "clubs": (a.abbr, b.abbr), "who": (manager(lg, a), manager(lg, b)),
                         "gave": (side(a_gives), side(b_gives))})


def review_trades(lg):
    """After the season: GMs look back on their deals of the last years, and some of them sting."""
    for t in lg.teams.values():
        g = gm_of(t)
        if g is not None and g.memory:
            for m in g.memory:
                m["w"] *= GRUDGE_FADE
            g.memory = [m for m in g.memory if m["w"] >= GRUDGE_MIN]
    men = {p.id: p for p in lg.all_players()}        # a man cut since then counts too
    drafted = {(p.draft["year"], p.draft["round"], p.draft["orig"]): p for p in men.values()
               if p.draft and p.draft.get("orig")}
    keep = []
    for d in lg.trade_log:
        age = lg.year - d["year"]
        for i in (0, 1):
            me, other = lg.teams.get(d["clubs"][i]), lg.teams.get(d["clubs"][1 - i])
            if age < 1 or me is None or other is None or gm_of(me) is None or manager(lg, me) != d["who"][i] \
                    or manager(lg, other) != d["who"][1 - i]:
                continue
            for x in list(d["gave"][i]):
                why, w = _stung(x, men, drafted, me, other)
                if why:
                    d["gave"][i].remove(x)            # once is enough
                    _hold(lg, me, other, w, why)
            for x in list(d["gave"][1 - i]):
                if x[0] == "man" and age == 1 and x[2] >= FLOP[0] and x[3] <= FLOP[2]:
                    p = men.get(x[1])
                    drop = x[2] - (p.grade if p is not None else 60.0)
                    if drop >= FLOP[1]:
                        name = f"{p.position} {p.name}" if p is not None else None
                        if name:
                            _hold(lg, me, other, min(30.0, 12.0 + 1.5 * (drop - FLOP[1])),
                                  f"{name} was never the same after they sent him over in {d['year']}")
        if age < REVIEW_SEASONS:
            keep.append(d)
    lg.trade_log = keep


def _stung(x, men, drafted, me, other):
    if x[0] == "man":
        p = men.get(x[1])
        if p is not None and p.team not in (None, me.abbr) and p.position not in NO_STARS and p.grade >= STAR_LEFT[0] and p.grade - x[2] >= STAR_LEFT[1]:
            return f"{p.position} {p.name} became a star after they let him go to the {other.name}", \
                min(45.0, 18.0 + 3.0 * (p.grade - x[2] - STAR_LEFT[1]))
        return None, 0.0
    p = drafted.get((x[1], x[2], x[3]))
    if p is not None and p.team not in (None, me.abbr) and p.position not in NO_STARS and p.grade >= PICK_STAR:
        return f"the round {x[2]} pick they gave the {other.name} became {p.position} {p.name}", \
            min(40.0, 20.0 + 2.5 * (p.grade - PICK_STAR))
    return None, 0.0


def _hold(lg, me, other, w, why):
    if remember(lg, me, other, w, why) and (other.abbr == lg.user_abbr or w >= 30.0):
        lg.add_news("Front Office", f"{me.full_name} general manager {gm_of(me).name} won't forget a deal with the "
                                    f"{other.name}: {why}.", other.abbr if other.abbr == lg.user_abbr else me.abbr)


def trade_note(seller, buyer):
    return (f"The {describe(seller)} {seller.name} cash in; the {describe(buyer)} {buyer.name} "
            f"load up.")


# ── Seasonal review: records, learning, hiring and firing ────────────────────

def _recent_pct(team, n=3):
    h = team.history[-n:]
    g = sum(x["w"] + x["l"] + x["t"] for x in h)
    return sum(x["w"] + 0.5 * x["t"] for x in h) / g if g else 0.5


def _judged_pct(team, n=3):
    """The last three seasons as an owner weighs them: in a new league the ones nobody has seen count as even,
    so one bad year doesn't stand for three."""
    k = min(n, len(team.history))
    return (_recent_pct(team, n) * k + 0.5 * (n - k)) / n


# ── Depth charts: starting a player out of position ───────────────────────────
# CPU staffs fill their depth charts by position, and cover injuries from other
# positions on game day (team.lineup). Once a week they also look for a player
# who would be overwhelmingly better somewhere else than the man starting there
# (OOP_MARGIN CA points, about ten rating points) and start him there. Stars get
# the benefit of the doubt (reputation), and adaptable head coaches try it sooner;
# a player still learning the slot is judged on what he can do there today.

OOP_MARGIN = 17.0
OOP_SLOTS = ("RB", "FB", "WR", "TE", "OT", "IOL", "DT", "EDGE", "LB", "CB", "S")


def oop_margin(team, p):
    """CA points better than the starter a player must be before this staff moves him."""
    m = OOP_MARGIN
    rep = getattr(p, "reputation", 10)
    if rep > 50:
        m -= (rep - 50) / 50.0 * 6.0          # a big name gets the benefit of the doubt
    m -= (team.coach.r("adaptability") - 10) * 0.4
    return max(7.0, m)


def staff_runs(lg, team):
    """A CPU club, or the user's club while he is away (vacation.py): its staff makes the weekly calls."""
    return team.abbr != lg.user_abbr or bool(team.vacation)


def weekly_depth(lg, team, news=True):
    """A CPU staff's out-of-position starters for this week (team.cpu_oop), with news when it changes."""
    if not staff_runs(lg, team):
        team.cpu_oop = None
        team.cpu_starters = None
        return
    old = team.cpu_oop or {}
    team.cpu_oop = {}
    from position_fit import STARTERS
    busy = team.starter_ids()
    pool = [p for p in team.roster if p.id not in busy and not p.ps and not p.ir and not p.holdout
            and not p.is_injured]
    picks = []
    for slot in OOP_SLOTS:
        start = team.depth(slot)[:STARTERS[slot]]
        if len(start) < STARTERS[slot]:
            continue                            # short-handed: game-day cover handles it
        weakest = min(start, key=lambda q: q.rating_at(slot))
        bar = weakest.rating_at(slot)
        for p in pool:
            if p.position == slot:
                continue
            gain = p.rating_at(slot) - bar
            m = oop_margin(team, p)
            if gain >= m:
                picks.append((gain - m, p, slot, weakest))
    picks.sort(key=lambda x: -x[0])
    taken, filled = set(), set()
    for _, p, slot, weakest in picks:
        if p.id in taken or slot in filled:
            continue
        taken.add(p.id)
        filled.add(slot)
        team.cpu_oop[slot] = [p.id]
        if news and p.id not in old.get(slot, []):
            lg.add_news("Depth Chart", f"The {team.name} are starting {p.position} {p.name} at {slot}: "
                                       f"he rates {p.ovr_at(slot)} there, ahead of {weakest.name} "
                                       f"({weakest.ovr_at(slot)}).", team.abbr)
    # A multi-role star also gets a part-time role at a second slot
    old_role = team.cpu_role or {}
    team.cpu_role = {}
    pick = _two_way(team, taken, old_role)
    if pick is not None:
        p, slot, idx, backup = pick
        team.cpu_role[slot] = [p.id, idx]
        if news and (old_role.get(slot) or [None])[0] != p.id:
            behind = f", ahead of {backup.name} ({backup.ovr_at(slot)})" if backup is not None else ""
            lg.add_news("Depth Chart", f"The {team.name} will also use {p.position} {p.name} at {slot}: "
                                       f"he rates {p.ovr_at(slot)} there{behind}.", team.abbr)
    tape_jobs(lg, team, news)


TAPE_NEWS_GAMES = 2.5      # full games of tape before a benching is reported as a run of poor games
TAPE_NEWS_OVR = 76          # job changes on tape make the news at QB, or when either man rates this high


def tape_jobs(lg, team, news=True):
    """
    The CPU staff's weekly look at the tape (benching.py): a healthy starter whose recent games
    cost him his job makes the news, and this week's starters become the ones to beat.
    """
    import benching
    from position_fit import STARTERS
    from ratings import POSITIONS
    slots = [s for s in POSITIONS if s not in ("K", "P")]
    old = team.cpu_starters
    if old and news and lg.phase == "regular":
        for slot, p, new in benching.changes(team, old, slots, STARTERS):
            if p.tape_w < TAPE_NEWS_GAMES:
                continue                         # one game is not a run of them
            if slot == "QB" or max(p.ovr_at(slot), new.ovr_at(slot)) >= TAPE_NEWS_OVR:
                tail = f"{new.name} has earned the start" if benching.tape(new) > 1.0 \
                    else f"{new.name} starts this week"
                lg.add_news("Depth Chart", f"The {team.name} have benched {slot} {p.name} after a run of "
                                           f"poor games; {tail}.", team.abbr)
    team.cpu_starters = benching.snapshot(team, slots, STARTERS)


def weekly_depth_all(lg, news=True):
    for t in lg.teams.values():
        weekly_depth(lg, t, news)


# ── Game week: questionable players, lost seasons ─────────────────────────────
# Before each week's games every staff decides on its questionable players (one game
# left on the injury clock): a starter who is clearly better than the man behind him
# may play through it, less often for a protective coach, a strain that comes back
# worse or a lost season, more often in the playoffs. Concussions always sit. The
# user's club follows its injury policy on the Depth Chart, or its head coach.
# A CPU club that is out of the playoff race gives its young players more snaps.

ELIMINATED_KIDS = 3.5          # youth credit once a season is lost (a Youth Movement's)


def eliminated(lg):
    """Clubs that can no longer reach the playoffs (wins only, so a close call waits a week)."""
    if lg.phase != "regular" or not lg.schedule:
        return set()
    left = {a: 0 for a in lg.teams}
    for wk in lg.schedule[lg.week:]:
        for h, a in wk:
            left[h] += 1
            left[a] += 1

    def wins(a):
        r = lg.standings[a]
        return r.w + 0.5 * r.t

    out = set()
    for conf, divs in lg.structure.items():
        seeds = lg.conference_seeds(conf)
        if not seeds:
            continue
        last = wins(seeds[-1])
        for div, teams in divs.items():
            lead = max(wins(a) for a in teams)
            for a in teams:
                best = wins(a) + left[a]
                if best < lead and best < last:
                    out.add(a)
    return out


def game_week_prep(lg, playing, playoff=False):
    import substitutions as sub
    gone = set() if playoff else eliminated(lg)
    late = not playoff and lg.week >= max(0, len(lg.schedule) - 6)
    for abbr in dict.fromkeys(playing):
        t = lg.teams[abbr]
        user = abbr == lg.user_abbr
        if abbr in gone and not user and t.youth_boost < ELIMINATED_KIDS:
            t.youth_boost = ELIMINATED_KIDS
            lg.add_news("Depth Chart", f"Out of the playoff race, the {t.name} will give their young "
                                       f"players more snaps.", abbr)
        policy = t.injury_policy if user else None
        protect = sub.coach_protect(t.coach)
        stakes = 1.0 if playoff else -1.0 if abbr in gone else 0.3 if late else 0.0
        for p in t.roster:
            inj = p.injury
            if not inj or inj.get("weeks") != 1 or inj.get("play") or p.ir or p.ps or p.holdout:
                continue
            pos = p.position
            n = STARTERS.get(pos, 1)
            ready = [q for q in t.full_depth(pos) if q is p or (not q.sidelined and not q.ir and not q.holdout)]
            if p not in ready[:n]:
                continue                     # a backup: no reason to risk him
            nxt = ready[n] if len(ready) > n else None
            gap = p.rating_at(pos) - (nxt.rating_at(pos) if nxt is not None else 0.0)
            if random.random() >= sub.play_hurt_chance(inj["name"], gap, protect, stakes, policy):
                continue
            inj["play"] = True
            if user or p.ca >= 140:
                lg.add_news("Injury", f"{p.name} ({pos}, {abbr}) is playing through his "
                                      f"{inj['name'].lower()}.", abbr)
        gameday_inactives(lg, t, stakes)
        import locker_room
        was = t.room_quit
        locker_room.set_form(lg, t, gone=abbr in gone)
        if t.room_quit and not was:
            lg.add_news("Locker Room", f"Out of the race and divided, the {t.name} look like a team playing out "
                                       f"the string.", abbr)


# ── Game-day inactives ────────────────────────────────────────────────────────
# Before every game a staff sits five of its 53 (roster_rules has the rules). Hurt and
# holdout players fill those spots first; the rest are healthy scratches, chosen by
# what each player gives the club today: starters, the kicker, punter and returners,
# rotation backups and package players dress; a staff keeps enough at every spot to
# survive injuries, values special-teams ability (more with a good special-teams
# coach), dresses more of a group it rotates heavily, and a staff that trusts young
# players, or a rebuilding club, dresses its prospects over a veteran backup. A third
# quarterback is named the emergency quarterback, who doesn't count against the 48.
# The user's own list is followed once the user has set one; the head coach fills any gap.

ST_POSITIONS = ("LB", "S", "CB", "TE", "RB", "FB", "WR")
SCRATCH_ROTATION = {"DT": "DL", "EDGE": "DL", "LB": "LB", "CB": "DB", "S": "DB", "WR": "WR", "TE": "TE",
                    "RB": "RB"}


def st_value(p):
    """A player's special-teams coverage value (the engine's special-teams unit formula)."""
    return (p.a("speed") * 0.30 + p.a("tackling") * 0.20 + p.a("pursuit") * 0.15
            + p.a("strength") * 0.15 + p.a("awareness") * 0.20)


def _dress_roles(team):
    """{player id: why he must dress}: starters, specialists, returners and package starters."""
    import packages
    from position_fit import STARTERS as SLOT_STARTERS, RETURN_SLOTS
    roles = {}
    for slot, n in SLOT_STARTERS.items():
        if slot in RETURN_SLOTS:
            continue
        for p in team.depth(slot)[:n]:
            roles.setdefault(p.id, f"starts at {slot}")
    for slot in packages.PACKAGE_ORDER:
        for p in team.depth(slot)[:packages.starters(slot)]:
            roles.setdefault(p.id, f"plays in the {packages.label(slot).lower()} package")
    for kind in ("KR", "PR"):
        p = team.returner(kind)
        if p is not None:
            roles.setdefault(p.id, "returns kicks" if kind == "KR" else "returns punts")
    return roles


def scratch_value(team, p, depth_index, stakes=0.0, pk_next=frozenset()):
    """
    How much a healthy player who isn't a starter is worth dressing today (higher dresses).
    His rating, his place on the depth chart, special teams and the head coach's habits.
    pk_next: ids of the first backups on the package lists.
    """
    import position_fit as fit
    import substitutions as sub
    pos = p.position
    v = float(p.grade)
    i = depth_index.get(p.id, 99)
    if i < fit.GAME_DEPTH.get(pos, 1):
        v += 12.0                                   # he is in the game-day rotation at his spot
    elif i == fit.GAME_DEPTH.get(pos, 1):
        v += 4.0                                    # next man up
    if p.id in pk_next:
        v += 6.0                                    # first man in when a package player is hurt
    if pos in ST_POSITIONS:
        stc = st_calling_of(team)
        v += (st_value(p) - 60.0) * 0.30 * (0.6 + stc / 25.0)
    grp = SCRATCH_ROTATION.get(pos)
    if grp:
        v += (sub.group_rotation(sub.coach_rotation(team.coach), grp) - 1.0) * 10.0
    if p.age <= 24 and p.pa > p.ca:
        credit = max(0.0, team.youth_boost) + (coach_youth_trust(team.coach) - 0.5) * 4.0 \
            + param(team, "kids") * 0.5 - max(0.0, stakes) * 1.5
        if credit > 0:
            v += credit * 1.6 * min(1.5, (p.pa - p.ca) / 15.0)
    if p.injury and p.injury.get("play"):
        v -= 8.0                                    # a hurt backup is no use to anyone
    return v


def st_calling_of(team):
    import staff as staff_mod
    return staff_mod.st_calling(team)


def choose_inactives(lg, team, picks=None, eqb="auto", stakes=0.0):
    """
    The game-day inactive list for a club: {"ids": [...], "eqb": id or None, "reasons": {id: why},
    "dressed": n, "limit": n, "added": [ids the staff added to the user's picks]}.
    picks: players the user wants inactive (None: the head coach decides everything).
    eqb: the emergency third quarterback ("auto": the staff picks, None: nobody, or an id).
    Pure: reads the roster and depth chart and changes nothing (the Game Day tab previews it).
    """
    import roster_rules as rr
    roster = rr.gameday_roster(team)
    reasons = {}
    out = []
    for p in roster:
        if p.holdout:
            out.append(p.id)
            reasons[p.id] = "Holding out"
        elif p.sidelined:
            out.append(p.id)
            weeks = p.injury.get("weeks", 0)
            reasons[p.id] = (f"Questionable, ruled out: {p.injury['name'].lower()}" if weeks == 1
                             else f"Injured: {p.injury['name'].lower()} ({max(0, weeks)}w)")
    healthy = [p for p in roster if p.id not in reasons]
    byid = {p.id: p for p in roster}
    for pid in picks or ():
        p = byid.get(pid)
        if p is not None and pid not in reasons:
            out.append(pid)
            reasons[pid] = "Your choice"
    roles = _dress_roles(team)
    # Emergency third quarterback: the best healthy quarterback after the two who dress
    qbs = [p for p in team.depth("QB") if p.position == "QB" and p.id not in reasons]
    if eqb == "auto":
        eqb = qbs[2].id if len(qbs) >= 3 else None
    elif eqb is not None:
        q = byid.get(eqb)
        if q is None or q.position != "QB" or eqb in reasons or len([x for x in qbs if x.id != eqb]) < 2:
            eqb = None
    if eqb is not None:
        reasons[eqb] = "Emergency third quarterback (doesn't count against the limit)"
    dressed = [p for p in healthy if p.id not in reasons]
    counts = rr.dressed_counts(dressed)
    added = []
    # Healthy scratches, least valuable first, keeping enough at every spot
    depth_index = {}
    for pos in sorted({p.position for p in dressed}):
        for i, p in enumerate(q for q in team.depth(pos) if q.position == pos):
            depth_index.setdefault(p.id, i)
    import packages
    pk_next = set()
    for slot in packages.PACKAGE_ORDER:
        n = packages.starters(slot)
        pk_next.update(p.id for p in team.depth(slot)[n:n + 1])
    order = sorted((p for p in dressed if p.id not in roles),
                   key=lambda p: scratch_value(team, p, depth_index, stakes, pk_next))
    for strict in (True, False):
        for p in order:
            if len(dressed) <= rr.gameday_limit(counts.get("OL", 0)):
                break
            if p not in dressed:
                continue
            grp = "OL" if p.position in rr.OL_POSITIONS else None
            if strict and (counts.get(p.position, 0) <= rr.GAMEDAY_MIN.get(p.position, 0)
                           or (grp and counts.get("OL", 0) <= rr.GAMEDAY_MIN["OL"])):
                continue
            dressed.remove(p)
            counts = rr.dressed_counts(dressed)
            out.append(p.id)
            added.append(p.id)
            i = depth_index.get(p.id, 0)
            reasons[p.id] = f"Healthy scratch: {_place(i + 1)} {p.position} on the depth chart"
    # Last resort (a very thin roster): the least valuable of the rest
    while len(dressed) > rr.gameday_limit(counts.get("OL", 0)):
        p = min(dressed, key=lambda q: (q.id in roles, q.grade))
        dressed.remove(p)
        counts = rr.dressed_counts(dressed)
        out.append(p.id)
        added.append(p.id)
        reasons[p.id] = "Healthy scratch"
    return {"ids": out, "eqb": eqb, "reasons": reasons, "dressed": len(dressed),
            "limit": rr.gameday_limit(counts.get("OL", 0)), "added": added if picks is not None else []}


def _place(n):
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def gameday_inactives(lg, team, stakes=0.0):
    """Put this week's inactive list in force for a club (game_week_prep, after the play-hurt calls)."""
    import roster_rules as rr
    rr.clear_inactives(team)
    user = team.abbr == lg.user_abbr
    plan = team.inactive_plan if user else None
    if plan is not None:
        got = choose_inactives(lg, team, picks=plan.get("ids", []), eqb=plan.get("eqb"), stakes=stakes)
    else:
        got = choose_inactives(lg, team, stakes=stakes)
    rr.set_inactives(lg, team, got["ids"], got["eqb"])
    byid = {p.id: p for p in team.roster}
    same = set(got["ids"]) == set(team.inactive_last or ()) and got["eqb"] == team.eqb_last
    team.inactive_last, team.eqb_last = list(got["ids"]), got["eqb"]
    if user and not same:
        names_ = [f"{byid[i].position} {byid[i].name}" for i in got["ids"]]
        text = f"Game-day inactives: {', '.join(names_) if names_ else 'none'}"
        if got["eqb"] is not None:
            q = byid[got["eqb"]]
            text += f". Emergency third quarterback: {q.name}"
        text += f" ({got['dressed']} dressed)."
        if got["added"]:
            text += (f" The head coach also sat {', '.join(byid[i].name for i in got['added'])} to get "
                     f"down to {got['limit']}.")
        lg.add_news("Depth Chart", text, team.abbr)
    elif not user and not same:
        stars = [byid[i] for i in got["ids"] if i in byid and byid[i].grade >= 80
                 and got["reasons"].get(i, "").startswith("Healthy scratch")]
        for p in stars:
            lg.add_news("Depth Chart", f"The {team.name} made {p.position} {p.name} a healthy scratch.",
                        team.abbr)


def end_gameday(lg, abbrs):
    """After the games: everyone is available again for the week ahead."""
    import roster_rules as rr
    for abbr in abbrs:
        rr.clear_inactives(lg.teams[abbr])


def ir_shutdown(lg, team, p, gone):
    """
    Whether a club keeps a healthy player on injured reserve for the rest of the season: a CPU
    club out of the race shuts down its veterans (28 and older) rather than risk them.
    """
    if team.abbr == lg.user_abbr or team.abbr not in gone or p.age < 28:
        return False
    if not (p.ir or {}).get("shut"):
        p.ir["shut"] = True
        if p.ca >= 130:
            lg.add_news("Injury", f"The {team.name} have shut down {p.name} ({p.position}) for the rest "
                                  f"of the season.", team.abbr)
    return True


# ── Injuries: does the club need cover? ───────────────────────────────────────
# When a starter goes down for INJ_EVAL_WEEKS or more, a CPU front office looks once at
# what it has: the next man up against the best healthy free agent at the position. It
# signs someone only when the street has a clearly better player than the backup, and the
# bar moves with the club's plan (buyers sign sooner, sellers rarely), the GM (an active,
# veteran-minded GM sooner; a youth-focused one gives the kid his chance), how long the
# starter will be out, and the cap. Often the backup is good enough, or the young player
# behind him deserves the snaps. The depth chart promotes the next man on its own, and when
# the starter is back the staff eases him in (team.depth_score, injuries.ease_points).

INJ_EVAL_WEEKS = 3
COVER_MARGIN = 5.0          # OVR points a free agent must beat the next man up by


def cover_margin(team, inj, kid):
    m = COVER_MARGIN
    mode = plan_of(team)
    if mode in BUYERS:
        m -= 2.0
    elif mode in SELLERS:
        m += 3.0
    g = gm_of(team)
    if g is not None:
        m -= (g.t("activity") - 0.5) * 3.0
        m += (g.t("youth") - 0.5) * 2.0
    if inj.get("season_ending") or inj.get("weeks", 0) >= 8:
        m -= 1.5
    elif inj.get("weeks", 0) <= 4:
        m += 1.5                               # he will be back soon
    if kid:
        m += 3.0 + param(team, "kids") * 0.8   # a young player who deserves an opportunity
    return m


# ── Waivers and other clubs' practice squads (rules in waivers.py) ────────────

CLAIM_GAIN = 17.0        # CA points over the man he would push out before a club claims a waived player on cut day...
SEASON_GAIN = 21.5       # ...and during the season, when its roster is settled and he must learn on the run...
RAID_GAIN = 20.0         # ...or signs one off another club's practice squad (it must keep him three weeks)
RAID_LOOK = 0.12         # chance a week that an average club goes through the other practice squads
KEEP_GAIN = 9.0          # a club promotes a wanted practice-squad player worth this much more than its last man


def waiver_value(lg, team, p):
    """What he is worth to this club as depth: ability, and the growth its scouts see in a young player."""
    upside = max(0.0, seen_pa(lg, team, p) - p.ca) * min(5.0, p.years_to_peak()) * 0.09
    young = plan_of(team) in SELLERS
    return p.ca + upside * (1.3 if young else 0.9) - max(0, p.age - (27 if young else 30)) * 2


def waiver_gain(lg, team, p):
    """How much better he is than the last man this club carries at his position."""
    from ratings import ROSTER_TEMPLATE
    mates = sorted((waiver_value(lg, team, q) for q in team.roster
                    if q.position == p.position and q is not p and not q.ps and not q.ir), reverse=True)
    n = ROSTER_TEMPLATE[p.position]
    bar = mates[n - 1] if len(mates) >= n else (mates[-1] - 6.0 if mates else 40.0)
    return waiver_value(lg, team, p) + fit_ca(team, p) - bar


def _reach(team):
    """How readily this GM works the wire: wheeler-dealers and gamblers more, loyal and cautious ones less (CA points)."""
    g = gm_of(team)
    if g is None:
        return 0.0
    return (g.t("activity") - 0.5) * 10.0 + (g.t("risk") - 0.5) * 3.0 - (g.t("loyalty") - 0.5) * 4.0


def waiver_claims(lg, team, wire):
    """Ids of the players on the wire this club claims, best fit first (one a week, up to three on cut day)."""
    bar = (CLAIM_GAIN if lg.ps_build else SEASON_GAIN) - _reach(team)
    good = []
    for p in wire:
        if p.is_injured or p.waived["from"] == team.abbr:
            continue
        gain = waiver_gain(lg, team, p)
        if gain >= bar:
            good.append((gain, p.id))
    good.sort(reverse=True)
    return [pid for _, pid in good[:3 if lg.ps_build else 1]]


def ps_raids(lg, team):
    """Now and then a club finds a better man than its last one on somebody else's practice squad."""
    import waivers
    if random.random() > RAID_LOOK * (1.0 + _reach(team) / 7.0):
        return None
    best = None
    for other in lg.teams.values():
        if other is team:
            continue
        for p in other.roster:
            if p.ps and not p.is_injured and not p.waived:
                gain = waiver_gain(lg, team, p)
                if gain >= RAID_GAIN - _reach(team) and (best is None or gain > best[0]):
                    best = (gain, p)
    return waivers.raid(lg, team, best[1]) if best else None


def keeps_ps(lg, team, p):
    """Would this club promote its practice-squad player rather than lose him?"""
    return p is not None and waiver_gain(lg, team, p) >= KEEP_GAIN


def injury_cover(lg, team):
    """A CPU club's response to its starters' new long injuries (once per injury)."""
    import free_agency as fa
    from contracts import min_salary
    from position_fit import STARTERS
    if not staff_runs(lg, team):
        return
    for p in list(team.roster):
        inj = p.injury
        if not inj or inj.get("eval") or inj.get("weeks", 0) < INJ_EVAL_WEEKS or p.ps:
            continue
        inj["eval"] = True
        slot = p.position
        n = STARTERS.get(slot, 1)
        listed = [q for q in team.full_depth(slot) if not q.ir or q is p]
        if p not in listed[:n]:
            continue                             # a backup: nothing changes
        ready = [q for q in team.depth(slot) if q.position == slot]
        nxt = ready[n - 1] if len(ready) >= n else None
        bar = nxt.grade_at(slot) if nxt is not None else 40
        kid = nxt is not None and nxt.age <= 24 and seen_pa(lg, team, nxt) - nxt.ca >= 12
        cands = [q for q in fa.pool(lg) if q.position == slot and not q.is_injured]
        best = max(cands, key=lambda q: q.grade) if cands else None
        gain = (best.grade - bar) if best is not None else 0
        m = cover_margin(team, inj, kid)
        star = p.ca >= 140
        if best is not None and gain >= m:
            salary = max(min_salary(lg.salary_cap), int(fa.asking(lg, best) * 0.9))
            if team.cap_space(lg.salary_cap) < salary:
                continue
            if fa.active_count(team) >= settings["roster_size"]:
                fa.ai_cutdown(lg, team, settings["roster_size"] - 1)
            fa.sign(lg, team, best, salary, 1, quiet=True)
            lg.add_transaction(f"{team.abbr} signed {best.position} {best.name} (injury replacement "
                               f"for {p.name})")
            if star or best.grade >= 70:
                over = f"{nxt.name} ({nxt.ovr_at(slot)})" if nxt is not None else "a backup"
                lg.add_news("Transactions", f"With {p.name} out, the {team.name} signed {best.position} "
                                            f"{best.name} ({best.ovr} OVR) rather than start "
                                            f"{over}.", team.abbr)
        elif star and nxt is not None:
            why = (f"young {nxt.name} gets his chance" if kid else
                   f"the staff trust {nxt.name} ({nxt.ovr_at(slot)} OVR) to fill in")
            lg.add_news("Depth Chart", f"With {p.name} ({slot}) out, the {team.name} are not adding "
                                       f"anyone: {why}.", team.abbr)


# ── Two-way and multi-role players ────────────────────────────────────────────
# A star who starts at his own position, is about as good as the starters at a
# second slot and clearly better than its first backup gets that backup role too
# (a receiver who takes handoffs, a corner who plays some receiver, a linebacker
# at tight end on short yardage). He plays one slot per snap and his fatigue
# counts both. Only stars with the stamina for it qualify; adaptable coaches try
# it sooner. Closely related moves (corner and safety, edge and linebacker) are
# left to game-day injury cover.

TWO_WAY_MARGIN = 12.0         # CA points better than the slot's first backup
TWO_WAY_NEAR = 2.0            # ...and no more than this below its weakest starter
TWO_WAY_SLOTS = ("RB", "WR", "TE", "LB", "CB", "S")
TWO_WAY_STAMINA = 70
TWO_WAY_OVR = 85              # a Pro Bowl level player...
TWO_WAY_REP = 70              # ...or a big name
TWO_WAY_SLOT_OVR = 78         # who would be a good starter at the second slot
TWO_WAY_RELATED = 50          # starting familiarity at which a move counts as closely related


def two_way_margin(team, p):
    m = TWO_WAY_MARGIN
    if p.reputation > 50:
        m -= (p.reputation - 50) / 50.0 * 4.0
    m -= (team.coach.r("adaptability") - 10) * 0.4
    return max(3.0, m)


def _two_way(team, taken, old_role):
    from position_fit import STARTERS, start_familiarity
    from ratings import grade_from_ca
    starters = team.starter_ids()
    keep = {v[0]: s for s, v in old_role.items()}
    best = None
    for p in team.roster:
        if p.id not in starters or p.id in taken or p.ps or p.ir or p.holdout or p.is_injured:
            continue
        if p.position in ("QB", "K", "P", "OT", "IOL", "DT") or p.attrs.get("stamina", 60) < TWO_WAY_STAMINA:
            continue
        if p.grade < TWO_WAY_OVR and p.reputation < TWO_WAY_REP:
            continue
        for slot in TWO_WAY_SLOTS:
            if slot == p.position or start_familiarity(p.position, slot) >= TWO_WAY_RELATED:
                continue
            n = STARTERS[slot]
            order = [q for q in team.depth(slot) if q.id != p.id]
            v = p.rating_at(slot)
            if grade_from_ca(v, slot) < TWO_WAY_SLOT_OVR or len(order) < n:
                continue
            if v < min(q.rating_at(slot) for q in order[:n]) - TWO_WAY_NEAR:
                continue
            backup = order[n] if len(order) > n else None
            gain = v - (backup.rating_at(slot) if backup is not None else 0)
            m = two_way_margin(team, p)
            if keep.get(p.id) == slot:
                m -= 3.0                        # the staff stick with a role that is working
            if gain >= m and (best is None or gain - m > best[0]):
                best = (gain - m, p, slot, n, backup)
    return None if best is None else best[1:]


# ── Permanent position changes ────────────────────────────────────────────────
# Each offseason a staff may move a player to a new position for good: a corner
# who has lost a step to safety, a tackle inside to guard, a big receiver to
# tight end, a depth player to where he is better. They judge him on what he
# should be there once he has learned it (and built up or slimmed down for it),
# against what the team loses where he was. Adaptable coaches and teachers, and
# risk-taking GMs, do it more readily. The player's reaction depends on his
# personality (position_fit.move_mood).

CONVERT_MARGIN = 15.0
CONVERT_SLOTS = OOP_SLOTS
MAX_CONVERSIONS = 2
CONVERT_COOLDOWN = 2          # seasons before a staff will move the same player again
# Moves to a position that asks less of his legs: the usual way to extend a veteran's career
AGE_MOVES = {("CB", "S"), ("CB", "LB"), ("S", "LB"), ("EDGE", "LB"), ("EDGE", "DT"), ("LB", "DT"),
             ("WR", "TE"), ("RB", "FB"), ("RB", "TE"), ("TE", "FB"), ("OT", "IOL")}


def convert_margin(team):
    """CA points a conversion must add where he goes before this staff makes it."""
    m = CONVERT_MARGIN
    m -= (team.coach.r("adaptability") - 10) * 0.4
    m -= (team.coach.r("development") - 10) * 0.2
    g = gm_of(team)
    if g is not None:
        m -= (g.t("risk") - 0.5) * 6.0
    return max(5.0, m)


def conversion_options(lg, team):
    """[(score, player, slot, why, projected CA, the man he passes or None)] best first."""
    from position_fit import STARTERS, learned_ca, start_familiarity
    from ratings import ROSTER_MINIMUM
    counts = team.position_counts()
    depth = {s: team.depth(s) for s in CONVERT_SLOTS}
    m = convert_margin(team)
    out = []
    for p in team.roster:
        if p.ps or p.ir or p.holdout or p.position not in CONVERT_SLOTS or p.converted_from:
            continue
        hist = p.position_history or []
        if hist and hist[-1][0] is not None and lg.year - hist[-1][0] < CONVERT_COOLDOWN:
            continue
        if counts[p.position] - 1 < ROSTER_MINIMUM[p.position]:
            continue
        own = depth[p.position]
        n_own = STARTERS[p.position]
        rank = own.index(p) if p in own else len(own)
        cost = 0.0
        if rank < n_own:
            nxt = own[n_own] if len(own) > n_own else None
            cost = p.ca - (nxt.ca if nxt is not None else 40)
            if cost >= oop_margin(team, p):
                continue                        # he would only be started back there out of position
        pv_own = position_value(lg, team, p.position)
        for slot in CONVERT_SLOTS:
            if slot == p.position or (start_familiarity(p.position, slot) < 15 and p.age > 24):
                continue
            fut = learned_ca(p, slot, conditioned=True)
            dest = depth[slot]
            n = STARTERS[slot]
            starters = dest[:n]
            weakest = min(starters, key=lambda q: q.rating_at(slot)) if len(starters) >= n else None
            gain = fut - (weakest.rating_at(slot) if weakest is not None else 0)
            pv = position_value(lg, team, slot)
            if gain >= m and gain * pv > cost * pv_own:
                out.append((gain * pv - cost * pv_own, p, slot, "start", fut, weakest))
            elif rank >= n_own and fut >= p.ca + m * 0.6:
                first_backup = dest[n].rating_at(slot) if len(dest) > n else 0
                if fut >= first_backup:
                    out.append(((fut - p.ca) * pv * 0.5, p, slot, "depth", fut, None))
    out.sort(key=lambda x: -x[0])
    return out


def offseason_conversions(lg):
    """CPU staffs' permanent position changes for the coming season, with news."""
    from position_fit import change_position
    from ratings import POSITION_NAMES, ovr_from_ca
    for team in lg.teams.values():
        if team.abbr == lg.user_abbr:
            continue
        rng = random.Random(zlib.crc32(f"convert:{team.abbr}:{lg.year}".encode()))
        chance = max(0.10, min(0.7, 0.25 + (team.coach.r("adaptability") - 10) * 0.03))
        done, slots = set(), set()
        for _, p, slot, why, fut, weakest in conversion_options(lg, team):
            if len(done) >= MAX_CONVERSIONS:
                break
            if p.id in done or slot in slots or rng.random() > chance:
                continue
            old = p.position
            age = p.age
            d, word = change_position(lg, team, p, slot)
            if not word:
                continue
            done.add(p.id)
            slots.add(slot)
            proj = ovr_from_ca(fut, slot)
            new_name = POSITION_NAMES[slot].lower()
            if why == "start":
                text = (f"The {team.name} are moving {old} {p.name} to {new_name}. The staff expect him "
                        f"to rate about {proj} there once he has learned it")
                if weakest is not None:
                    text += f", ahead of {weakest.name} ({weakest.ovr_at(slot)})"
                text += "."
                if age >= 29 and (old, slot) in AGE_MOVES:
                    text += f" At {age} he has lost a step at {POSITION_NAMES[old].lower()}."
            else:
                text = (f"The {team.name} are moving {old} {p.name} to {new_name}: stuck on the bench at "
                        f"{POSITION_NAMES[old].lower()}, he projects to about {proj} there.")
            lg.add_news("Position Change", f"{text} He is {word}.", team.abbr)


def season_end(lg):
    """After the season: GM records, learning, copycat drift, owner and GM turnover."""
    ensure(lg)
    for t in lg.teams.values():
        g = gm_of(t)
        if g is None:
            continue
        rec = lg.standings[t.abbr]
        g.wins += rec.w
        g.losses += rec.l
        g.ties += rec.t
        g.club_wins += rec.w
        g.club_losses += rec.l
        g.club_ties += rec.t
        g.seasons += 1
        g.career_seasons += 1
        g.age += 1
        ex = lg.playoff_exit.get(t.abbr, -1)
        if ex >= 0:
            g.playoffs += 1
        if ex == 9:
            g.titles += 1
        g.reputation = int(_clamp(g.reputation + (rec.pct - 0.5) * 10 + (5 if ex >= 2 else 0)
                                  + (10 if ex == 9 else 0), 1, 100))
        g.history.append((lg.year, t.abbr, rec.wlt(), plan_of(t),
                          t.history[-1]["result"] if t.history else ""))
        g.history = g.history[-40:]
    _learn_from_drafts(lg)
    _copycat(lg)
    _owner_turnover(lg)
    _gm_carousel(lg)


def _learn_from_drafts(lg):
    """Grade each GM's picks from four drafts ago against everyone else's picks in that round."""
    target = lg.year - 4
    by_id = {p.id: p for p in lg.all_players(include_fa=True)}
    for p in lg.retired[-600:]:
        by_id.setdefault(p.id, p)
    picks = []
    for t in lg.teams.values():
        g = gm_of(t)
        if g is None:
            continue
        for (y, pid, rnd, pk, pos) in g.picks:
            if y == target:
                p = by_id.get(pid)
                picks.append((g, rnd, pos, p.grade if p is not None and not p.retired else 45))
    if not picks:
        return
    by_round = {}
    for _, rnd, _, ovr in picks:
        by_round.setdefault(rnd, []).append(ovr)
    for g, rnd, pos, ovr in picks:
        vals = by_round[rnd]
        diff = ovr - sum(vals) / len(vals)
        g.draft_graded += 1
        if diff >= 5:
            g.draft_hits += 1
        elif diff <= -6:
            g.draft_misses += 1
        b = g.pos_belief.get(pos, 1.0)
        b *= 1.0 + max(-0.04, min(0.04, diff / 200.0))
        g.pos_belief[pos] = round(_clamp(b, 0.85, 1.15), 3)
    for t in lg.teams.values():
        g = gm_of(t)
        if g is None:
            continue
        for pos in list(g.pos_belief):
            g.pos_belief[pos] = round(1.0 + (g.pos_belief[pos] - 1.0) * 0.96, 3)   # memories fade


def _copycat(lg):
    """The league copies its champions: every GM drifts a little toward the title winner's ideas."""
    if not lg.history:
        return
    champ = lg.teams.get(lg.history[-1].get("champion"))
    model = gm_of(champ) if champ else None
    if model is None:
        return
    for t in lg.teams.values():
        g = gm_of(t)
        if g is None or g is model:
            continue
        k = 0.02 + (0.02 if g.t("analytics") >= 0.6 else 0.0)
        for key in ("analytics", "trenches", "defense", "stars", "youth", "risk"):
            g.traits[key] = round(g.t(key) + (model.t(key) - g.t(key)) * k, 3)


def _owner_turnover(lg):
    from staff import Owner
    for t in lg.teams.values():
        if random.random() < 0.02:
            old = t.owner
            t.owner = owner_traits(Owner())
            t.power = _roll_power(t.owner)
            lg.add_news("Front Office", f"{t.full_name} have a new owner: {t.owner.name} "
                                        f"({owner_type(t.owner)}) buys the club from {old.name}.", t.abbr)


def _gm_carousel(lg):
    """Owners judge their GMs; the fired go to the pool, and replacements come with new ideas."""
    hot = settings["gm_hot_seat"]
    order = lg.strength_order()
    for t in lg.teams.values():
        g = gm_of(t)
        if g is None:
            continue
        o = owner_traits(t.owner)
        recent = _judged_pct(t)
        rec = lg.standings[t.abbr]
        apps = sum(1 for h in t.history[-4:] if h["exit"] >= 0)
        titles_recent = sum(1 for h in t.history[-3:] if h["exit"] == 9)
        bar = 0.50 + (o.ambition - 10) * 0.012
        p = 0.0
        if g.seasons >= 3 and not titles_recent:
            p = max(0.0, (bar - recent) * 3.0)
            if apps == 0 and g.seasons >= 5 and len(t.history) >= 3:
                p += 0.15
            if plan_of(t) in ("Rebuild", "Tank", "Youth Movement") and g.seasons <= 4:
                p *= 0.5                    # the owner signed off on the rebuild
            # a talented roster that keeps losing is the GM's fault too
            rank = order.index(t.abbr) if t.abbr in order else 16
            if rank < 10 and rec.pct < 0.45:
                p += 0.10
        p *= (1.45 - o.patience * 0.045) * hot
        if getattr(t, "force_gm_out", False):
            p = 1.0                         # the owner sided with his coach in a power struggle
            t.force_gm_out = False
        retiring = g.age >= 70 or (g.age >= 64 and random.random() < 0.15)
        if not retiring and random.random() >= min(0.85, p):
            continue
        if retiring:
            lg.add_news("Front Office", f"{t.full_name} general manager {g.name} retires "
                                        f"({g.record_str} as a GM, {g.titles} titles).", t.abbr)
        else:
            lg.add_news("Front Office", f"{t.full_name} fire general manager {g.name} after "
                                        f"{g.seasons} seasons ({g.club_record}).", t.abbr)
            if g.age < 66:
                g.team = None
                g.reputation = max(1, g.reputation - 10)
                lg.gm_pool.append(g)
        t.gm = hire_gm(lg, t, predecessor=g)
        t.plan = choose_plan(lg, t, initial=True)
        t.youth_boost = PLANS[t.plan["mode"]]["kids"]
    lg.gm_pool = sorted(lg.gm_pool, key=lambda x: -x.reputation)[:16]


def _archetype_weights(lg, team, predecessor):
    arch = list(GM_ARCHETYPES)
    w = {a: GM_ARCHETYPES[a][2] for a in arch}
    # Copy the front offices that have been winning titles
    for h in lg.history[-6:]:
        champ = lg.teams.get(h.get("champion"))
        cg = gm_of(champ) if champ else None
        if cg is not None and cg.archetype in w:
            w[cg.archetype] *= 1.30
    o = owner_traits(team.owner)
    if o.ambition >= 14 or o.patience <= 6:
        for a in ("Win-Now Aggressor", "Star Chaser", "Wheeler-Dealer", "Boom-or-Bust Gambler"):
            w[a] *= 1.5
    if o.patience >= 14:
        for a in ("Draft-and-Develop Builder", "Loyalist", "Analytics Disruptor"):
            w[a] *= 1.5
    if o.spending <= 6:
        for a in ("Moneyball Value Hunter", "Draft-and-Develop Builder", "Analytics Disruptor"):
            w[a] *= 1.6
    # Scarcity: a style nobody else is using looks like an edge
    count = {}
    for t in lg.teams.values():
        g = gm_of(t)
        if g is not None:
            count[g.archetype] = count.get(g.archetype, 0) + 1
    for a in arch:
        w[a] /= 1.0 + count.get(a, 0) * 0.25
    if predecessor is not None:
        w[predecessor.archetype] *= 0.35          # owners rarely hire the same man twice
        # ...and lean the opposite way from what just failed
        pv = predecessor.traits
        for a in arch:
            base = GM_ARCHETYPES[a][1]
            dist = sum(abs(base[k] - pv.get(k, 0.5)) for k in ("patience", "risk", "stars", "analytics"))
            w[a] *= 0.7 + dist * 0.5
    return w


def hire_gm(lg, team, predecessor=None):
    roll = random.random()
    new = None
    how = ""
    pool = [g for g in lg.gm_pool if g is not predecessor]
    if pool and roll < 0.30:
        new = max(pool, key=lambda x: x.reputation + x.judgement * 2 + random.uniform(0, 15))
        lg.gm_pool.remove(new)
        how = f"(previously {new.record_str} as a GM)"
    elif roll < 0.62:
        # A lieutenant from a successful front office brings its philosophy with him
        good = sorted((t for t in lg.teams.values() if gm_of(t) is not None and t is not team),
                      key=lambda t: -(_recent_pct(t, 3) + t.titles * 0.01))[:8]
        if good:
            src = random.choice(good)
            sg = gm_of(src)
            if predecessor is not None and sg.archetype == predecessor.archetype:
                good = [t for t in good if gm_of(t).archetype != predecessor.archetype] or [src]
                src = random.choice(good)
                sg = gm_of(src)
            new = GM(archetype=sg.archetype, base=sg.traits)
            new.age = random.randint(34, 48)
            new.judgement = int(_clamp(round(random.gauss(sg.judgement - 1, 3)), 3, 20))
            new.mentor = f"{sg.name} ({src.abbr})"
            how = f"from the {src.full_name} front office under {sg.name}"
    if new is None:
        w = _archetype_weights(lg, team, predecessor)
        arch = random.choices(list(w), weights=list(w.values()))[0]
        new = GM(archetype=arch)
        new.age = random.randint(34, 52)
        how = "a first-time general manager"
    new.team = team.abbr
    new.hired = lg.year
    new.seasons = 0
    new.club_wins = new.club_losses = new.club_ties = 0
    lg.add_news("Front Office", f"{team.full_name} hire {new.name} as general manager — {how}. "
                                f"Style: {new.archetype}.", team.abbr)
    return new


# ── Coach hiring preferences ─────────────────────────────────────────────────

def coach_fit(lg, team, coach):
    """How well a head-coach candidate fits this club's GM and plan (higher = better)."""
    g = gm_of(team)
    mode = plan_of(team)
    v = coach.overall + coach.reputation / 12.0
    if mode in ("Rebuild", "Tank", "Youth Movement", "Retool"):
        v += (coach.r("development") - 10) * 0.35 + (coach_youth_trust(coach) - 0.5) * 3
    elif mode in BUYERS:
        v += (coach.r("game_management") - 10) * 0.25 + coach.reputation / 25.0
    if g is not None:
        aggr = coach.tendencies.get("aggression", 0.45)
        v += (g.t("analytics") - 0.5) * (aggr - 0.45) * 8
        if g.t("defense") >= 0.7:
            v += (coach.r("defense") - coach.r("offense")) * 0.2
        elif g.t("defense") <= 0.3:
            v += (coach.r("offense") - coach.r("defense")) * 0.2
    return v


def owner_coach_patience(team, year=None):
    """Multiplier on the chance a struggling coach is fired."""
    o = owner_traits(team.owner)
    f = 1.75 - o.patience * 0.05
    since = (team.plan or {}).get("since", 0) if getattr(team, "plan", None) else 0
    if plan_of(team) in ("Rebuild", "Tank", "Youth Movement") and (year is None or year - since <= 3):
        f *= 0.6                         # the first seasons of a rebuild are given time
    g = gm_of(team)
    if g is not None and g.seasons == 0:
        f += 0.35                    # a new GM often wants his own coach
    return f


# ── Summaries for the UI ──────────────────────────────────────────────────────

def plan_summary(lg):
    """Count of CPU clubs on each plan."""
    out = {}
    for t in lg.teams.values():
        if t.abbr == lg.user_abbr:
            continue
        m = plan_of(t)
        out[m] = out.get(m, 0) + 1
    return out


def draft_record(g):
    if not g.draft_graded:
        return "No graded drafts yet"
    return (f"{g.draft_hits} hits, {g.draft_misses} misses in {g.draft_graded} graded picks "
            f"({(g.draft_hits - g.draft_misses) / g.draft_graded * 100:+.0f} net)")
