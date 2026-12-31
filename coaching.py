"""
coaching.py — coaches and executives as people: job security, the room's trust in its coach, the coach and the
general manager's working relationship, who holds the power, and how coaches grow and age.

No UI code; plain tables and small functions for the port. The ratings, schemes, styles and hiring of coaches
live in coach.py, season.py (the carousel) and front_office.py (owners, GMs, plans); this module is what goes on
between those people during and between seasons.

Four numbers, each 0-100, kept on the club:

  * Job security (`Team.coach_heat`, the owner's view of his head coach). The owner measures this season
    against what the roster should do (its strength rank before the season, raised by an ambitious owner),
    adds the seasons without a playoff trip, a coach whose players have stopped listening, and a club playing
    out the string, and takes away recent success. A first-year coach is given time. Impatient owners feel it
    more. A CPU coach on the hot seat plays veterans over young players (coaching for his job), and one deep in
    it can be fired in the middle of the season: a coordinator takes over as interim head coach for the rest of
    it, and the club decides afterwards whether to keep him. The NFL fires one or two coaches in a season and
    makes about seven changes a year in all; tools/coach_probe.py compares.

  * Buy-in (`Team.buy_in`, the players' trust in the head coach). Every week it moves part of the way toward a
    target made of results, the coach's motivation, his credibility (reputation, titles), the mood of the
    club's biggest voices, a new coach's fresh start, and a message gone stale after years without the
    playoffs. Stars with a short fuse who are unhappy can clash with him in public; a room that stands behind a
    coach on the hot seat says so. Buy-in feeds the locker room's "Head coach" part (locker_room.factors), how
    well young players take to coaching (development), free agents' view of the club, and the owner's patience.
    When it falls low enough a coach "loses the locker room", and a club out of the race stops playing for him.

  * Working relationship (`Team.working`). At a CPU club, the head coach and the general manager: how alike
    their football beliefs are (young players or veterans, the numbers or the gut, stars or depth), whether the
    plan suits the coach's situation (a coach on the hot seat handed a rebuild), results, whether the GM hired
    him, who has the final say, and moves that hurt the coach (his starters traded away in the season). A
    coach at odds with his GM plays his own way: a rebuild's young players get fewer snaps. A relationship that
    breaks down ends in a power struggle that the owner settles after the season: he backs the coach, the GM,
    or neither. At the user's club the same number is the coach's trust in you (results, his players traded
    away during the season, whether you hired him); a respected coach who has lost all faith in you can leave.

  * Who holds the power (`Team.power`, already in front_office.py): a proven head coach can be given the final
    say over the roster, a losing one can have it taken away, and a club whose coach leaves goes back to its GM.

Coaches also grow and age: a young coach learns game management and adaptability on the job, an old one slowly
loses touch, and a coach who was fired learns from it (season.start_new_season calls `offseason`).
"""
import random
import zlib

import coordinators
from settings import settings

# ── Buy-in ────────────────────────────────────────────────────────────────────

BUY_BASE = 55.0              # the usual buy-in: no effect either way
BUY_START = 49.0             # where the parts are added up from, so that the league averages BUY_BASE
BUY_RECENT_W = 14.0          # last four games, per unit of win share over .500
BUY_SEASON_W = 12.0
BUY_STREAK = 2.0             # per straight defeat beyond two
BUY_STREAK_MAX = 10.0
BUY_LAST_W = 6.0             # last season's record, in the summer
BUY_MOTIV_MID, BUY_MOTIV_W = 11.0, 0.9
BUY_REP_MID, BUY_REP_W = 45.0, 0.10
BUY_TITLE = 2.5              # per title he has won (at most three count)
BUY_FRESH = 7.0              # a new coach's fresh start, fading over FRESH_GAMES
FRESH_GAMES = 12
BUY_STALE = 1.2              # per season past the fourth without a playoff trip in the last three
BUY_STALE_MAX = 6.0
BUY_STARS_MID, BUY_STARS_W = 60.0, 0.30    # morale of the six loudest voices
BUY_ODDS = -4.0              # players notice when the coach and the front office are at odds...
ODDS_WORK = 40               # ...with a working relationship under this
BUY_PULL = 0.25
BUY_SUMMER_KEEP = 0.55
SHOCK_FADE = 0.75
LOST_ROOM = 30               # buy-in under which a coach has lost the locker room
BUY_LABELS = [(75, "Fully behind him"), (62, "Bought in"), (48, "Listening"), (38, "Doubting"),
              (LOST_ROOM, "Losing faith"), (0, "Lost the room")]

CLASH_TEMPER = 50            # temperament under which an unhappy star may clash with his coach
CLASH_MORALE = 45
CLASH_REP = 45
CLASH_CHANCE = 0.15          # a week, per player who qualifies (more under a strict coach)
BACK_HEAT = 64               # job security under which a room that believes in him says so
BACK_BUY = 55

# ── Job security ──────────────────────────────────────────────────────────────

HEAT_BASE = 25.0
EXP_TOP, EXP_BOTTOM = 0.70, 0.30          # expected win share for the strongest and weakest roster
HEAT_SHORT = 165.0           # heat per unit of win share short of the bar, at a full season's weight
HEAT_FULL_GAMES = 8          # games before this season counts in full
HEAT_STREAK = 3.0            # per straight defeat beyond two
HEAT_DRY = 5.0               # per season beyond two at the club without the playoffs (last four)
HEAT_DRY_MAX = 15.0
HEAT_LAST_PLAYOFF = -8.0     # won a playoff game last season
HEAT_TITLE = -25.0           # a title in the last three seasons
HEAT_ROOM_W = 0.6            # per point of buy-in under 40
HEAT_QUIT = 10.0
HEAT_FIRST = 0.4             # share of the heat a first-year coach feels...
HEAT_SECOND = 0.75           # ...and a second-year one
HEAT_LABELS = [(85, "On the brink"), (70, "Hot seat"), (52, "Under pressure"), (35, "Comfortable"),
               (0, "Secure")]

MID_HEAT = 80                # job security over which a CPU coach can be fired in the season
MID_CHANCE = 0.25            # a week, at MID_HEAT + 20, for a neutral owner
MID_FIRST_GAME = 5           # games played before an owner acts...
MID_LAST_GAME = 14           # ...and the last game after which he waits for the season to end
INTERIM_KEEP = 0.35          # chance the club keeps an interim coach who won half his games (more if he won more)
HOT_KIDS = 2.0               # depth chart credit a young player loses under a coach on the brink

# ── Working relationship ──────────────────────────────────────────────────────

WORK_BASE = 60.0
WORK_FIT_MID, WORK_FIT_W = 0.42, 24.0      # philosophy gap (0 = alike) against the usual pair
WORK_RESULT_W = 16.0
WORK_BLAME = -7.0            # both men's jobs in danger: the blame game
WORK_PERSONAL = 7.0          # spread of how two particular men get on, whatever they believe
WORK_LAST_W = 8.0
WORK_HIRED = 5.0             # the GM (or you) hired him
WORK_POWER = {"Coach-led": 5.0, "Owner-run": -3.0}
WORK_PLAN_CLASH = -9.0       # a coach on the hot seat handed a rebuild
WORK_PULL = 0.20
WORK_SUMMER_KEEP = 0.60
TRADE_STARTER = -3.0         # one of his starters traded away in the season
TRADE_CAPTAIN = -5.0
SIGN_STARTER = 1.5           # a starter-level player added in the season
WORK_LABELS = [(75, "Close partners"), (60, "On the same page"), (45, "Professional"), (32, "Strained"),
               (0, "At war")]
STRUGGLE = 38                # working relationship under which a power struggle reaches the owner
STRUGGLE_CHANCE = 0.65
USER_MOVES = 2.0             # at your club there is no philosophy gap: what you do to his team weighs more...
USER_FADE = 0.95             # ...and is remembered longer
USER_LEAVE = 35              # the coach's trust in you under which a respected coach may leave
USER_LEAVE_REP = 45
USER_LEAVE_CHANCE = 0.5

# ── Power ─────────────────────────────────────────────────────────────────────

POWER_GAIN_REP = 72          # a coach this respected...
POWER_GAIN_SEASONS = 3       # ...this long at the club, winning, may be given the final say
POWER_GAIN_CHANCE = 0.12
POWER_LOSE_HEAT = 70
POWER_LOSE_CHANCE = 0.30
POWER_BIG_NAME = 78          # a coach this respected may demand the final say when he is hired
POWER_BIG_NAME_CHANCE = 0.30

# ── Coaches grow and age ──────────────────────────────────────────────────────

LEARN_AGE = 50
LEARN_ON_JOB = {"game_management": 0.16, "adaptability": 0.14}
LEARN_OTHER = 0.05
LEARN_NEW = 6                # seasons as a head coach in which learning on the job is fastest
DECLINE_AGE = 61
DECLINE = {"adaptability": 0.20, "motivation": 0.12}
DECLINE_OTHER = 0.05
FIRED_LESSON = 0.35          # chance a fired coach comes back more adaptable


def _clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def _label(v, labels):
    for lo, name in labels:
        if v >= lo:
            return name
    return labels[-1][1]


def buy_label(v):
    return _label(v, BUY_LABELS)


def heat_label(v):
    return _label(v, HEAT_LABELS)


def work_label(v):
    return _label(v, WORK_LABELS)


def _user(lg, team):
    return team.abbr == lg.user_abbr


def _season_rec(lg, team):
    """(win share, games) of this season under the current head coach, or None: a new man isn't blamed for the last."""
    rec = lg.standings.get(team.abbr) if lg.standings else None
    if lg.phase not in ("regular", "playoffs") or rec is None or not club_games(team):
        return None
    w, l, t = credit_season(team, rec)
    g = w + l + t
    return ((w + 0.5 * t) / g, g) if g > 0 else None


def _streak(lg, team):
    """Straight defeats under the current head coach."""
    import locker_room
    return min(locker_room._losing_streak(lg, team.abbr), club_games(team))


def _last_pct(team):
    if not team.history:
        return None
    h = team.history[-1]
    g = max(1, h["w"] + h["l"] + h["t"])
    return (h["w"] + 0.5 * h["t"]) / g


def club_games(team):
    """Games the head coach has coached at this club (counted from this module's first look)."""
    c = team.coach
    n = getattr(c, "club_games", None)
    if n is None:
        n = c.team_seasons * 17
        c.club_games = n
    return n


def _log(lg, team, kind, text, news=True, category="Coaching"):
    log = list(team.staff_log or [])
    log.append((lg.year, lg.week_label, kind, text))
    team.staff_log = log[-30:]
    if news:
        lg.add_news(category, text, team.abbr)


# ── Buy-in ────────────────────────────────────────────────────────────────────

def _loud(team, n=6):
    import locker_room
    members = [p for p in team.roster if not p.ir and not p.ps]
    starters = team.starter_ids()
    members.sort(key=lambda p: -locker_room.voice(team, p, starters))
    return members[:n]


def buy_factors(lg, team):
    """[(key, label, points)] that make up the players' trust in the coach, in the order shown."""
    c = team.coach
    out = []
    rec = _season_rec(lg, team)
    if rec is not None:
        import locker_room
        pct, games = rec
        recent = locker_room.recent_results(lg, team.abbr, min(4, games))
        win = (recent - 0.5) * BUY_RECENT_W if recent is not None else 0.0
        win += (pct - 0.5) * BUY_SEASON_W
        streak = _streak(lg, team)
        if streak > 2:
            win -= min(BUY_STREAK_MAX, (streak - 2) * BUY_STREAK)
    else:
        last = _last_pct(team) if c.team_seasons else None
        win = (last - 0.5) * BUY_LAST_W if last is not None else 0.0
    out.append(("results", "Results", win))
    out.append(("motivation", "Motivation", (c.r("motivation") - BUY_MOTIV_MID) * BUY_MOTIV_W))
    cred = (c.reputation - BUY_REP_MID) * BUY_REP_W + min(3, c.titles) * BUY_TITLE
    out.append(("credibility", "Credibility", cred))
    loud = _loud(team)
    if loud:
        mood = sum(p.morale for p in loud) / len(loud)
        out.append(("stars", "Leaders' mood", (mood - BUY_STARS_MID) * BUY_STARS_W))
    g = club_games(team)
    if c.team_seasons == 0 and g < FRESH_GAMES:
        out.append(("fresh", "A fresh start", BUY_FRESH * (1.0 - g / FRESH_GAMES)))
    dry = sum(1 for h in team.history[-3:] if h["exit"] < 0)
    if c.team_seasons >= 5 and dry >= 3:
        out.append(("stale", "Message gone stale", -min(BUY_STALE_MAX, (c.team_seasons - 4) * BUY_STALE)))
    if working(team) < ODDS_WORK:
        out.append(("odds", "At odds with the front office", BUY_ODDS))
    shock = team.staff_shock or 0.0
    if abs(shock) >= 0.5:
        out.append(("events", "Recent events", shock))
    return out


def buy_target(lg, team):
    return _clamp(BUY_START + sum(v for _k, _l, v in buy_factors(lg, team)), 5.0, 97.0)


def buy_in(team):
    v = getattr(team, "buy_in", None)
    return BUY_BASE if v is None else v


def room_points(team):
    """The coach's part in the locker room's chemistry target (locker_room.factors)."""
    return (buy_in(team) - BUY_BASE) * 0.18


def development(player, team):
    """How well young players take to coaching: 1.0 at the usual buy-in, about +-1.5% at the ends."""
    if team is None or getattr(team, "buy_in", None) is None:
        return 1.0
    w = 1.0 if player.age <= 25 else 0.4
    return 1.0 + (buy_in(team) - BUY_BASE) / 45.0 * 0.015 * w


def fa_appeal(team):
    """Free agents hear whether players believe in a coach."""
    return (buy_in(team) - BUY_BASE) / 900.0


def _clashes(lg, team, rng):
    """An unhappy star with a short fuse takes on his coach in public."""
    if lg.phase != "regular":
        return
    c = team.coach
    strict = 1.0 + max(0, c.r("discipline") - 12) * 0.15
    for p in team.roster:
        if p.ps or p.ir or p.reputation < CLASH_REP or p.morale >= CLASH_MORALE:
            continue
        if p.hidden.get("temperament", 50) >= CLASH_TEMPER or getattr(p, "coach_clash", None) == lg.year:
            continue
        if rng.random() >= CLASH_CHANCE * strict:
            continue
        p.coach_clash = lg.year
        p.morale = int(max(1, p.morale - 3))
        team.staff_shock = (team.staff_shock or 0.0) - (2.0 + p.reputation / 25.0)
        _log(lg, team, "clash", f"{p.position} {p.name} ({team.abbr}) has clashed with head coach {c.name} "
                                f"in front of his teammates.",
             news=p.reputation >= 60 or _user(lg, team), category="Locker Room")


def _room_events(lg, team, old, rng):
    """The coach loses the room, or the room stands up for him."""
    if lg.phase != "regular":
        return
    c = team.coach
    year = lg.year
    now = buy_in(team)
    if now < LOST_ROOM <= old and getattr(team, "lost_room_year", None) != year:
        team.lost_room_year = year
        _log(lg, team, "lost", f"{c.name} has lost the {team.name} locker room: players have stopped "
                               f"listening to their head coach.")
    heat = team.coach_heat or 0.0
    if (heat >= BACK_HEAT and now >= BACK_BUY and getattr(team, "backed_year", None) != year
            and rng.random() < 0.35):
        loud = [p for p in _loud(team, 3) if p.attrs.get("leadership", 40) >= 70]
        if loud:
            team.backed_year = year
            team.coach_heat = max(0.0, heat - 6.0)
            _log(lg, team, "backed", f"{loud[0].name} and the {team.name} veterans have publicly backed "
                                     f"head coach {c.name}, whose job is said to be in danger.")


# ── Job security ──────────────────────────────────────────────────────────────

def expected_pct(lg, team):
    """The win share the owner expects from this roster (rank before the season, his ambition)."""
    order = getattr(lg, "preseason_order", None) or lg.strength_order()
    n = max(2, len(order))
    rank = order.index(team.abbr) if team.abbr in order else n // 2
    o = team.owner
    amb = getattr(o, "ambition", 10) if o is not None else 10
    return EXP_TOP - (EXP_TOP - EXP_BOTTOM) * rank / (n - 1) + (amb - 10) * 0.01


def owner_impatience(team):
    o = team.owner
    pat = getattr(o, "patience", 10) if o is not None else 10
    return 1.45 - pat * 0.045


def heat_factors(lg, team):
    """[(key, label, points)] behind the owner's view of his head coach (job security, higher = worse)."""
    c = team.coach
    out = []
    rec = _season_rec(lg, team)
    if rec is not None:
        pct, games = rec
        short = (expected_pct(lg, team) - pct) * HEAT_SHORT * min(1.0, games / HEAT_FULL_GAMES)
        out.append(("season", "This season against the bar", short))
        streak = _streak(lg, team)
        if streak > 2:
            out.append(("streak", "Losing streak", (streak - 2) * HEAT_STREAK))
    elif team.history and c.team_seasons:
        last = _last_pct(team)
        out.append(("season", "Last season against the bar", (expected_pct(lg, team) - last) * HEAT_SHORT * 0.6))
    dry = 0
    for h in reversed(team.history[-4:]):
        if h["exit"] >= 0:
            break
        dry += 1
    dry = min(dry, c.team_seasons)
    if dry > 2:
        out.append(("dry", "Seasons without the playoffs", min(HEAT_DRY_MAX, (dry - 2) * HEAT_DRY)))
    if team.history and c.team_seasons and team.history[-1]["exit"] >= 2:
        out.append(("playoffs", "Playoff wins last season", HEAT_LAST_PLAYOFF))
    if c.team_seasons and any(h["exit"] == 9 for h in team.history[-min(3, c.team_seasons):]):
        out.append(("title", "A recent title", HEAT_TITLE))
    b = buy_in(team)
    if b < 40:
        out.append(("room", "Players not behind him", (40 - b) * HEAT_ROOM_W))
    if team.room_quit:
        out.append(("quit", "Playing out the string", HEAT_QUIT))
    return out


def heat_value(lg, team):
    c = team.coach
    raw = sum(v for _k, _l, v in heat_factors(lg, team)) * owner_impatience(team)
    if raw > 0:
        raw *= HEAT_FIRST if c.team_seasons == 0 else HEAT_SECOND if c.team_seasons == 1 else 1.0
    return _clamp(HEAT_BASE + raw, 0.0, 100.0)


def heat(team):
    v = getattr(team, "coach_heat", None)
    return HEAT_BASE if v is None else v


def youth_pressure(team):
    """Depth chart credit young players lose under a CPU coach coaching for his job (Team.depth_score)."""
    h = heat(team)
    if h <= 60:
        return 0.0
    return HOT_KIDS * min(1.0, (h - 60) / 30.0)


def _interim(lg, team):
    """The best coordinator takes over for the rest of the season."""
    import staff as staff_mod
    from coach import Coach
    st = team.staff or {}
    cands = [st[r] for r in ("OC", "DC") if r in st]
    old = team.coach
    m = max(cands, key=lambda x: x.overall) if cands else None
    c = Coach(name=m.name if m else None, age=m.age if m else None)
    q = m.overall if m else 10
    for k in c.ratings:
        c.ratings[k] = int(_clamp(round(random.gauss(q - 1, 2.0)), 1, 20))
    if m is not None:
        side = "offense" if m.role == "OC" else "defense"
        c.ratings[side] = max(c.ratings[side], m.r("tactics"))
        c.ratings["development"] = m.r("teaching")
        c.ratings["motivation"] = m.r("motivation")
    run = team.last_coach                                        # the system stays for the rest of the season
    c.off_scheme, c.def_scheme, c.tendencies = run["off_scheme"], run["def_scheme"], run.pop("habits")
    c.mentor = old.name
    c.tree_origin = team.abbr
    c.reputation = int(_clamp(25 + q * 1.5, 10, 60))
    c.team_seasons = 0
    c.club_games = 0
    c.interim = True
    c.hired_year = lg.year
    if m is not None:
        team.staff[m.role] = staff_mod._best_from_pool(lg, m.role, team) or staff_mod.StaffMember(m.role)
    return c


def leave_in_season(lg, team):
    """Close the books on a head coach who is fired: during a season he is credited with his own games, and
    whoever follows him with the rest."""
    c = team.coach
    rec = lg.standings.get(team.abbr) if lg.standings else None
    if lg.phase in ("regular", "playoffs") and rec is not None:
        w, l, t = credit_season(team, rec)
        if w + l + t:
            c.career_wins += w
            c.career_losses += l
            c.career_ties += t
            c.seasons += 1
            c.history.append((lg.year, team.abbr, w, l, t, "Fired in season"))
        team.interim_base = (rec.w, rec.l, rec.t)
    c.reputation = int(_clamp(c.reputation - 8, 1, 100))
    c.team_seasons = 0
    c.interim = False
    c.fired_year = lg.year


def fire_midseason(lg, team):
    """The owner fires his head coach during the season; a coordinator takes over."""
    rec = lg.standings[team.abbr]
    old = team.coach
    note_departure(lg, team, old)
    leave_in_season(lg, team)
    if old.age < 64:
        lg.coach_pool.append(old)
    new = _interim(lg, team)
    team.coach = new
    team.staff_shock = (team.staff_shock or 0.0) + 4.0          # a new voice
    if team.power == "Coach-led":
        team.power = "GM-led"
    _log(lg, team, "fired", f"{team.full_name} fire head coach {old.name} in the middle of the season "
                            f"({rec.wlt()}). {new.name} takes over as interim head coach.")
    new_coach(lg, team, interim=True)


def _midseason_firings(lg, rng):
    rec_games = {a: r.games for a, r in lg.standings.items()}
    hot = settings["coach_hot_seat"]
    for team in lg.teams.values():
        if _user(lg, team) or getattr(team.coach, "interim", False):
            continue
        g = rec_games.get(team.abbr, 0)
        if g < MID_FIRST_GAME or g > MID_LAST_GAME:
            continue
        h = heat(team)
        if h < MID_HEAT:
            continue
        p = MID_CHANCE * (h - MID_HEAT) / 20.0 * owner_impatience(team) * hot
        if team.coach.team_seasons == 0:
            p *= 0.25
        if rng.random() < p:
            fire_midseason(lg, team)


# ── Working relationship ──────────────────────────────────────────────────────

def philosophy_gap(g, c):
    """0 (alike) to about 1.5: how far apart a GM's and a head coach's football beliefs are."""
    import benching
    import front_office as fo
    gap = abs(g.t("youth") - fo.coach_youth_trust(c))
    gap += abs(g.t("analytics") - c.tendencies.get("aggression", 0.45) - 0.05) * 0.7
    gap += abs(g.t("stars") - benching.coach_star_lean(c)) * 0.7
    return gap


def personal(a, b):
    """How two particular men get on (fixed for the pair, about +-WORK_PERSONAL)."""
    r = random.Random(zlib.crc32(f"pair:{a}:{b}".encode()))
    return max(-2.5 * WORK_PERSONAL, min(2.5 * WORK_PERSONAL, r.gauss(0, WORK_PERSONAL)))


def work_factors(lg, team):
    """[(key, label, points)] behind the working relationship (CPU: coach and GM; yours: his trust in you)."""
    import front_office as fo
    c = team.coach
    out = []
    g = fo.gm_of(team)
    if g is not None:
        out.append(("beliefs", "Shared beliefs", (WORK_FIT_MID - philosophy_gap(g, c)) * WORK_FIT_W))
        out.append(("personal", "How they get on", personal(g.name, c.name)))
    rec = _season_rec(lg, team)
    if rec is not None:
        out.append(("results", "Results", (rec[0] - 0.5) * WORK_RESULT_W))
    elif c.team_seasons and team.history:
        out.append(("results", "Results", (_last_pct(team) - 0.5) * WORK_LAST_W))
    if getattr(c, "hired_by", None) is not None and (
            (g is None and c.hired_by == "user") or (g is not None and c.hired_by == g.name)):
        out.append(("hired", "Hired him", WORK_HIRED))
    pw = WORK_POWER.get(team.power or "GM-led", 0.0)
    if pw and g is not None:
        out.append(("power", "Final say", pw))
    if g is not None and fo.plan_of(team) in fo.SELLERS and c.team_seasons >= 2 and heat(team) >= 55:
        out.append(("plan", "A rebuild with his job at stake", WORK_PLAN_CLASH))
    if g is not None and heat(team) >= 60 and fo.hot_seat(lg, team) >= 0.4:
        out.append(("blame", "Both jobs in danger", WORK_BLAME))
    shock = team.office_shock or 0.0
    if abs(shock) >= 0.5:
        out.append(("events", "Recent moves", shock))
    return out


def work_target(lg, team):
    return _clamp(WORK_BASE + sum(v for _k, _l, v in work_factors(lg, team)), 5.0, 97.0)


def working(team):
    v = getattr(team, "working", None)
    return WORK_BASE if v is None else v


def plan_follow(team):
    """Share of a rebuilding plan's playing time for young players that a CPU coach goes along with."""
    w = working(team)
    if w >= 45:
        return 1.0
    return max(0.35, w / 45.0)


def on_departure(lg, team, p, how):
    """A starter traded away or released during the season: the coach minds (before the player leaves)."""
    if team is None or lg.phase not in ("regular", "playoffs"):
        return
    if p.id not in team.starter_ids():
        return
    import locker_room
    hit = TRADE_CAPTAIN if locker_room.is_captain(team, p) else TRADE_STARTER
    if _user(lg, team):
        hit *= USER_MOVES
    team.office_shock = (team.office_shock or 0.0) + hit
    if _user(lg, team) and team.working is not None and team.working + hit < 40:
        _log(lg, team, "trade", f"Head coach {team.coach.name} is unhappy to lose {p.name} in the middle of "
                                f"the season.", news=True)


def on_arrival(lg, team, p):
    """A starter-level player added during the season (trade or signing) pleases the coach."""
    if team is None or lg.phase != "regular":
        return
    if p.grade >= 74:
        team.office_shock = (team.office_shock or 0.0) + SIGN_STARTER


# ── Weekly ────────────────────────────────────────────────────────────────────

def ensure(lg):
    """Every club's coach gets the numbers this module keeps (old saves and new leagues)."""
    if getattr(lg, "preseason_order", None) is None:
        lg.preseason_order = lg.strength_order()
    for team in lg.teams.values():
        if team.coach.club_games is None:
            club_games(team)
            if lg.phase in ("regular", "playoffs") and lg.standings.get(team.abbr):
                team.coach.club_games += lg.standings[team.abbr].games     # an old save part-way through a season
        if team.buy_in is None:
            team.buy_in = round(buy_target(lg, team), 1)
        if team.working is None:
            team.working = round(work_target(lg, team), 1)
        if team.coach_heat is None:
            team.coach_heat = round(heat_value(lg, team), 1)


def weekly(lg, results):
    """After a week's games: buy-in, the working relationship, job security, clashes and in-season firings."""
    ensure(lg)
    played = {a for r in results for a in (r.home, r.away)}
    rng = random.Random(zlib.crc32(f"coaching:{lg.year}:{lg.week}".encode()))
    for abbr, team in lg.teams.items():
        if abbr in played:
            team.coach.club_games = club_games(team) + 1
        team.staff_shock = (team.staff_shock or 0.0) * SHOCK_FADE
        team.office_shock = (team.office_shock or 0.0) * (USER_FADE if _user(lg, team) else SHOCK_FADE)
        _clashes(lg, team, rng)
        old = buy_in(team)
        team.buy_in = round(old + (buy_target(lg, team) - old) * BUY_PULL, 1)
        w = working(team)
        team.working = round(w + (work_target(lg, team) - w) * WORK_PULL, 1)
        team.coach_heat = round(heat_value(lg, team), 1)
        _room_events(lg, team, old, rng)
        if _user(lg, team) and w >= 35 > team.working:
            lg.add_news("Coaching", f"Head coach {team.coach.name}'s trust in you is wearing thin "
                                    f"({work_label(team.working).lower()}).", abbr)
    if lg.phase == "regular":
        _midseason_firings(lg, rng)


def season_start(lg):
    """Summer: expectations are set from the rosters, and the room and the office carry part of last season."""
    lg.preseason_order = lg.strength_order()
    for team in lg.teams.values():
        club_games(team)
        team.staff_shock = 0.0
        team.office_shock = 0.0
        b = buy_target(lg, team)
        team.buy_in = round(b if team.buy_in is None or team.coach.team_seasons == 0 and club_games(team) == 0
                            else team.buy_in * BUY_SUMMER_KEEP + b * (1 - BUY_SUMMER_KEEP), 1)
        w = work_target(lg, team)
        team.working = round(w if team.working is None else team.working * WORK_SUMMER_KEEP
                             + w * (1 - WORK_SUMMER_KEEP), 1)
        team.coach_heat = round(heat_value(lg, team), 1)


def new_coach(lg, team, interim=False, hired_by=None):
    """A new head coach: a fresh start with the players, a new working relationship, no games yet."""
    import front_office as fo
    c = team.coach
    c.club_games = 0
    c.hired_year = lg.year
    if hired_by is None:
        g = fo.gm_of(team)
        hired_by = "user" if _user(lg, team) else (g.name if g is not None else None)
    c.hired_by = hired_by
    if not interim:
        c.interim = False
        coordinators.new_head_coach(lg, team)
    team.staff_shock = max(0.0, team.staff_shock or 0.0)
    team.buy_in = round(max(buy_in(team), buy_target(lg, team)), 1)
    team.office_shock = 0.0
    team.working = round(work_target(lg, team), 1)
    team.coach_heat = round(heat_value(lg, team), 1)


# ── After the season ──────────────────────────────────────────────────────────

def credit_season(team, rec):
    """(w, l, t) of this season to credit the current head coach with (an interim coach: his games only)."""
    base = getattr(team, "interim_base", None) or (0, 0, 0)
    return rec.w - base[0], rec.l - base[1], rec.t - base[2]


def fire_chance_mult(lg, team):
    """Multiplier on the carousel's chance of firing a coach after the season (job security, buy-in, his GM)."""
    m = 0.65 + heat(team) / 100.0 * 1.0
    if buy_in(team) < LOST_ROOM:
        m *= 1.25
    if fo_gm(team) is not None and working(team) >= 70:
        m *= 0.85                     # a GM who backs his coach
    return m


def fo_gm(team):
    import front_office as fo
    return fo.gm_of(team)


def interim_decision(lg, team):
    """After the season: True if the club keeps its interim coach."""
    c = team.coach
    rec = lg.standings[team.abbr]
    w, l, t = credit_season(team, rec)
    g = w + l + t
    pct = (w + 0.5 * t) / g if g else 0.0
    p = INTERIM_KEEP + (pct - 0.5) * 1.2 + (buy_in(team) - BUY_BASE) / 100.0
    return random.random() < _clamp(p, 0.03, 0.85)


def _standing(c, team):
    return c.reputation + min(3, c.titles) * 8 + (buy_in(team) - BUY_BASE) * 0.4


def power_struggles(lg):
    """A broken coach-GM relationship reaches the owner, who settles it (returns the clubs that fired a coach)."""
    import front_office as fo
    fired = set()
    for team in lg.teams.values():
        if _user(lg, team) or getattr(team.coach, "interim", False):
            continue
        g = fo.gm_of(team)
        if g is None or working(team) >= STRUGGLE or random.random() >= STRUGGLE_CHANCE:
            continue
        c = team.coach
        coach_side = _standing(c, team) - heat(team) * 0.3 + (15 if team.power == "Coach-led" else 0)
        gm_side = g.reputation + g.judgement * 1.5 + g.seasons * 1.5 - fo.hot_seat(lg, team) * 30
        both_bad = heat(team) >= 60 and fo.hot_seat(lg, team) >= 0.5
        lean = random.gauss(0, 12)
        o = fo.owner_traits(team.owner)
        if both_bad and random.random() < 0.4:
            outcome = "both"
        elif coach_side + lean > gm_side:
            outcome = "coach"
        else:
            outcome = "gm"
        text = f"{team.full_name}: a power struggle between head coach {c.name} and general manager {g.name}"
        if outcome == "coach":
            _log(lg, team, "struggle", f"{text} ends with owner {o.name} siding with his coach. {g.name} is out.",
                 category="Front Office")
            team.force_gm_out = True
        elif outcome == "gm":
            _log(lg, team, "struggle", f"{text} ends with owner {o.name} siding with his GM. {c.name} is out.")
            fired.add(team.abbr)
        else:
            _log(lg, team, "struggle", f"{text} ends with owner {o.name} letting both men go.",
                 category="Front Office")
            team.force_gm_out = True
            fired.add(team.abbr)
    return fired


def power_shifts(lg):
    """A proven coach may be given the final say over the roster; a losing one may lose it."""
    import front_office as fo
    for team in lg.teams.values():
        if _user(lg, team):
            continue
        c = team.coach
        if getattr(c, "interim", False):
            continue
        if team.power == "GM-led":
            recent = sum(1 for h in team.history[-3:] if h["exit"] >= 1)
            if (c.reputation >= POWER_GAIN_REP and c.team_seasons >= POWER_GAIN_SEASONS and recent >= 2
                    and working(team) >= 40 and random.random() < POWER_GAIN_CHANCE):
                team.power = "Coach-led"
                _log(lg, team, "power", f"{team.full_name} give head coach {c.name} the final say over the roster.",
                     category="Front Office")
        elif team.power == "Coach-led":
            if heat(team) >= POWER_LOSE_HEAT and random.random() < POWER_LOSE_CHANCE:
                team.power = "GM-led"
                g = fo.gm_of(team)
                _log(lg, team, "power", f"{team.full_name} strip head coach {c.name} of control of the roster"
                                        + (f"; general manager {g.name} takes over personnel." if g else "."),
                     category="Front Office")


def after_hire(lg, team):
    """Power at a club whose head coach has just changed (season.hire_coach)."""
    c = team.coach
    if _user(lg, team):
        return
    if team.power == "Coach-led":
        team.power = "GM-led"            # the final say left with the man who had it
    if (team.power == "GM-led" and c.reputation >= POWER_BIG_NAME
            and random.random() < POWER_BIG_NAME_CHANCE):
        team.power = "Coach-led"
        _log(lg, team, "power", f"{c.name} takes the {team.name} job with the final say over the roster.",
             category="Front Office")


def pendulum(team, cand):
    """Extra appeal of a candidate unlike the coach who just failed (season.hire_coach)."""
    last = getattr(team, "last_coach", None)
    if not last:
        return 0.0
    v = 0.0
    if last.get("lost_room") and last.get("discipline", 10) <= 10:
        v += (cand.r("discipline") - 10) * 0.30          # after a players' coach who lost control
    if last.get("clashes", 0) >= 2 and last.get("discipline", 10) >= 13:
        v += (cand.r("motivation") - 10) * 0.30          # after a strict coach his players fought
    return v


def note_departure(lg, team, c):
    """What the owner remembers about the coach who just left (for the next hire)."""
    rec = lg.standings.get(team.abbr)
    h = (team.history or [])[-1:]
    if rec is not None and rec.w + rec.l + rec.t:
        pct = rec.pct
    else:
        pct = (h[0]["w"] + 0.5 * h[0]["t"]) / max(1, h[0]["w"] + h[0]["l"] + h[0]["t"]) if h else None
    team.last_coach = {"year": lg.year, "lost_room": buy_in(team) < LOST_ROOM + 5,
                       "off_scheme": c.off_scheme, "def_scheme": c.def_scheme, "pct": pct,
                       "discipline": c.r("discipline"), "habits": dict(c.tendencies),
                       "clashes": sum(1 for e in (team.staff_log or []) if e[0] == lg.year and e[2] == "clash")}
    coordinators.release(c)                 # he leaves with his own systems, not his coordinators'


def user_coach_leaves(lg):
    """At the user's club: a respected coach who has lost faith in his GM leaves. Returns his name or None."""
    team = lg.user_team
    if team is None:
        return None
    c = team.coach
    if (working(team) >= USER_LEAVE or c.reputation < USER_LEAVE_REP or c.team_seasons < 1
            or random.random() >= USER_LEAVE_CHANCE):
        return None
    return c.name


# ── Coaches grow and age ──────────────────────────────────────────────────────

def offseason(lg):
    """Every head coach, at a club or out of work, learns or slows down with another year."""
    coaches = [t.coach for t in lg.teams.values()] + list(lg.coach_pool or [])
    for c in coaches:
        changed = []
        for k in list(c.ratings):
            v = c.ratings[k]
            if c.age < LEARN_AGE:
                p = LEARN_ON_JOB.get(k, LEARN_OTHER) if c.seasons < LEARN_NEW else LEARN_OTHER
                if random.random() < p * (1.0 - v / 25.0):
                    v += 1
            elif c.age >= DECLINE_AGE:
                if random.random() < DECLINE.get(k, DECLINE_OTHER):
                    v -= 1
            if k == "adaptability" and getattr(c, "fired_year", None) == lg.year - 1 \
                    and random.random() < FIRED_LESSON:
                v += 1
            v = int(_clamp(v, 1, 20))
            if v != c.ratings[k]:
                changed.append((k, v - c.ratings[k]))
                c.ratings[k] = v
        c.last_change = changed
