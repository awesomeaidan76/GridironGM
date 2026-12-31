"""
locker_room.py — the dressing room: how well a club's players pull together, who leads it, who
disturbs it, and what happens when things go wrong.

No UI code; plain tables and small functions for the port.

Team chemistry (`Team.chemistry`, 0-100) is the room's mood as a whole. Every week it moves part of
the way (WEEKLY_PULL) toward the level its parts deserve (`target`), made of:

  * Mood: the players' morale, weighted by how much each one's voice carries in the room (`voice`:
    leadership, years in the league, fame, starting, the captain's patch). A practice-squad rookie's
    sulk is noticed by nobody; an unhappy captain is felt by everyone.
  * Leaders: the leadership of the three loudest voices.
  * Continuity: the share of this week's starters who were with the club last season. Rooms take time
    to form (team chemistry studies: shared experience predicts winning beyond talent; offensive line
    continuity a little, Sports Info Solutions).
  * Winning: the last four games and the season so far. Winning cures most things; a long slide tests
    a room.
  * The head coach's motivation (coach dynamics will build on this).
  * Friction (`friction`): players with a short fuse, more so when they are unhappy and when their ego
    (ambition, fame) is big. The head coach's discipline and strong leaders soften it.
  * Recent events (`Team.room_shock`, fading by SHOCK_FADE a week): an incident off the field, a captain
    traded away, a star who speaks out, a players-only meeting.

What it changes:

  * Game-day form for everyone (`Team.room_form`, read by the engine): a tight-knit room plays about a
    point better a game than an average one, a toxic one about a point worse. A divided club that is out
    of the race can stop playing for its coach (QUIT_*).
  * Composure after bad plays (the engine's momentum swings), and penalties (Team.discipline).
  * Individual morale drifts toward the room's mood; a respected leader lifts his position group, a
    loud unhappy player drags his down.
  * Development: young players grow a little faster in a good room (development's "culture").
  * Free agents prefer a club with a good room (free_agency.team_appeal).
  * CPU front offices (front_office.player_mult) pay a little less for disruptive players, a little more
    for leaders, and shop a star who has asked out.

Player dynamics: `Player.rapport` counts games a player has played alongside a teammate in the two
partnerships that rely on timing: the quarterback with each of his receivers, and the offensive
linemen with each other. A quarterback and a receiver in their first games together complete a
little less (RAPPORT_COMP); a line that has played together for two seasons blocks a little better
(OL_COHESION). New leagues start pairs from their years together (`seed_rapport`).

Captains (`Team.captains`): the head coach names five each summer (two on offense, two on defense,
one on special teams) from leadership, experience, fame and a starting job. The user may name his own.
"""
import legs
import random
import zlib

# ── Voice and character ───────────────────────────────────────────────────────

CAPTAINS = {"offense": 2, "defense": 2, "special": 1}
MAX_CAPTAINS = 6
OFF = {"QB", "RB", "FB", "WR", "TE", "OT", "IOL"}
DEF = {"DT", "EDGE", "LB", "CB", "S"}
GROUPS = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE", "OT": "OL", "IOL": "OL",
          "DT": "DL", "EDGE": "DL", "LB": "LB", "CB": "DB", "S": "DB", "K": "ST", "P": "ST"}

FUSE = 42.0               # temperament under which a player brings friction
UNHAPPY = 35              # morale of an unhappy player
CONTENT = 55

# ── Chemistry target (points around BASE) ────────────────────────────────────

BASE = 55.0
MOOD_MID, MOOD_W = 66.0, 0.45           # voice-weighted morale
LEAD_MID, LEAD_W = 63.5, 0.55           # top three voices' leadership
CONT_MID, CONT_W = 0.835, 30.0           # share of starters back from last season, against the league's usual
RECENT_W = 7.0                          # last four games, per unit of win share over .500
SEASON_W = 5.0
MOTIV_MID, MOTIV_W = 11.0, 0.45          # per point of head coach motivation (1-20)
FRICTION_W = 4.5
FRICTION_MID = 2.6                       # a usual room's friction (voice-weighted)
SHOCK_FADE = 0.75
WEEKLY_PULL = 0.30
SUMMER_KEEP = 0.45                      # share of last season's chemistry kept through the summer

LABELS = [(76, "Tight-knit"), (64, "Together"), (48, "Steady"), (38, "Restless"), (26, "Divided"), (0, "Toxic")]

# ── Effects ───────────────────────────────────────────────────────────────────

FORM = 0.55               # game-day form (attribute points) per CHEM_SPAN of chemistry from BASE
CHEM_SPAN = 45.0
QUIT_CHEM = 38            # a club out of the race with a room under this can stop playing for the coach
QUIT_FORM = 0.9
MORALE_PULL = 0.02       # weekly morale points per chemistry point from BASE
LEADER_LIFT = 0.6         # weekly morale for a position group with a respected leader
SULK_DRAG = 0.8           # ... with a loud unhappy player
DISCIPLINE_W = 0.12       # Team.discipline points per chemistry point from BASE
DEV_W = 0.025             # development "culture" per CHEM_SPAN

# Player dynamics: games together, counted to a ceiling
RAPPORT_FULL = 34         # two seasons
RAPPORT_CAP = 60
RAPPORT_COMP = 0.032      # completion rate from no games together to RAPPORT_FULL
RAPPORT_MID = 0.55        # the league's usual familiarity (keeps league completion rates where they were)
OL_COHESION = 1.4         # line form (attribute points) from no games together to RAPPORT_FULL
OL_MID = 0.55
SEED_GAMES = 14           # games a season credited to teammates in a new league


def _r(p, key, default=50):
    return p.hidden.get(key, default)


def is_captain(team, p):
    return p.id in (team.captains or ())


def voice(team, p, starters=None):
    """How much a player's mood and words carry in the room (about 0.3 to 3.5)."""
    v = 0.3 + p.attrs.get("leadership", 40) / 100.0 * 0.9 + min(p.years_pro, 10) * 0.05 \
        + p.reputation / 100.0 * 0.9
    if starters is not None and p.id in starters:
        v += 0.5
    if is_captain(team, p):
        v += 0.6
    if p.ps:
        v *= 0.3
    return v


def friction(p):
    """0 (no trouble) to about 1.5: a short fuse, worse when he is unhappy and when his ego is big."""
    t = _r(p, "temperament")
    if t >= FUSE:
        return 0.0
    base = (FUSE - t) / FUSE
    mood = 1.25 if p.morale < UNHAPPY else 1.0 if p.morale < CONTENT else 0.7
    ego = 0.6 + _r(p, "ambition") / 100.0 * 0.6 + p.reputation / 100.0 * 0.5
    return base * mood * ego


def role(team, p):
    """His part in the room in a few words (shown on his profile and the Locker Room screen)."""
    lead = p.attrs.get("leadership", 40)
    f = friction(p)
    if is_captain(team, p):
        out = "Captain"
    elif lead >= 80 and p.years_pro >= 3:
        out = "Leader"
    elif f >= 0.45:
        out = "Disruptive"
    elif lead >= 70 and _r(p, "work_rate") >= 65 and p.years_pro >= 4:
        out = "Mentor"
    elif _r(p, "work_rate") >= 72 and _r(p, "temperament") >= 65:
        out = "Professional"
    elif f > 0:
        out = "Short fuse"
    elif p.years_pro <= 1:
        out = "Newcomer"
    else:
        out = "Team player"
    if p.morale < UNHAPPY and out != "Disruptive":
        out += " (unhappy)"
    return out


def label(chem):
    for lo, name in LABELS:
        if chem >= lo:
            return name
    return LABELS[-1][1]


# ── Chemistry ─────────────────────────────────────────────────────────────────

def _members(team):
    return [p for p in team.roster if not p.ir]


def recent_results(lg, abbr, n=4):
    """Win share of the club's last n games this season (None before the first game)."""
    out = []
    for wk in sorted(lg.results or {}, reverse=True):
        for g in lg.results[wk]:
            if abbr in (g.home, g.away):
                out.append(1.0 if g.winner == abbr else 0.5 if g.winner is None else 0.0)
        if len(out) >= n:
            break
    return sum(out[:n]) / len(out[:n]) if out else None


def continuity(team, starters=None):
    """Share of the club's starters who were with it last season (None without starters)."""
    import reputation
    starters = team.starter_ids() if starters is None else starters
    st = [p for p in team.roster if p.id in starters and not p.ir]
    if not st:
        return None
    return sum(1 for p in st if reputation.tenure(p) >= 2) / len(st)


_CONT = {}


def league_continuity(lg):
    """The league's usual continuity this week (a new league's first season has less of it than later ones)."""
    key = (id(lg), lg.year, lg.week, lg.phase)
    if key not in _CONT:
        vals = [v for v in (continuity(t) for t in lg.teams.values()) if v is not None]
        _CONT.clear()
        _CONT[key] = sum(vals) / len(vals) if vals else CONT_MID
    return _CONT[key]


def factors(lg, team):
    """[(key, label, points)] that make up the room's target, in the order shown to the user."""
    members = _members(team)
    if not members:
        return []
    starters = team.starter_ids()
    voices = {p.id: voice(team, p, starters) for p in members}
    tot = sum(voices.values()) or 1.0
    mood = sum(p.morale * voices[p.id] for p in members) / tot
    loud = sorted(members, key=lambda p: -voices[p.id])[:3]
    lead = sum(p.attrs.get("leadership", 40) for p in loud) / max(1, len(loud))
    out = [("mood", "Players' mood", (mood - MOOD_MID) * MOOD_W),
           ("leaders", "Leadership", (lead - LEAD_MID) * LEAD_W)]
    back = continuity(team, starters)
    if back is not None:
        out.append(("continuity", "Continuity", (back - league_continuity(lg)) * CONT_W))
    rec = lg.standings.get(team.abbr) if lg.standings else None
    if lg.phase in ("regular", "playoffs") and rec is not None and rec.games:
        recent = recent_results(lg, team.abbr)
        win = (recent - 0.5) * RECENT_W if recent is not None else 0.0
        win += (rec.pct - 0.5) * SEASON_W
    elif team.history:
        h = team.history[-1]
        g = max(1, h["w"] + h["l"] + h["t"])
        win = ((h["w"] + 0.5 * h["t"]) / g - 0.5) * SEASON_W * 0.8
    else:
        win = 0.0
    out.append(("winning", "Results", win))
    import coaching
    out.append(("coach", "Head coach", (team.coach.r("motivation") - MOTIV_MID) * MOTIV_W
                + coaching.room_points(team)))
    f = sum(friction(p) * voices[p.id] for p in members)
    soft = 1.0 - (team.coach.r("discipline") - 10) * 0.035 - max(0.0, lead - 70) * 0.012
    out.append(("friction", "Friction", -(f * max(0.45, min(1.3, soft)) - FRICTION_MID) * FRICTION_W))
    shock = getattr(team, "room_shock", 0.0) or 0.0
    if abs(shock) >= 0.5:
        out.append(("events", "Recent events", shock))
    return out


def target(lg, team):
    return max(5.0, min(97.0, BASE + sum(v for _k, _l, v in factors(lg, team))))


def chemistry(team):
    c = getattr(team, "chemistry", None)
    return BASE if c is None else c


def ensure(lg):
    """Give every club a room (old saves and new leagues): chemistry, captains and partnerships."""
    for team in lg.teams.values():
        if not getattr(team, "rapport_seeded", False):
            seed_rapport(team)
        if team.captains is None:
            name_captains(lg, team)
        if team.chemistry is None:
            team.chemistry = round(target(lg, team), 1)
            set_form(lg, team)


def form(lg, team, gone=False):
    """Game-day form from the room (attribute points for every player)."""
    chem = chemistry(team)
    f = (chem - BASE) / CHEM_SPAN * FORM
    if gone and quits(team):
        f -= (QUIT_CHEM - min(chem, QUIT_CHEM - 4)) / QUIT_CHEM * QUIT_FORM     # playing out the string
    return f


def quits(team):
    """A club out of the race that has stopped playing for its coach: a divided room, or one that has lost faith
    in him (coaching.py)."""
    import coaching
    chem = chemistry(team)
    return chem < QUIT_CHEM or (coaching.buy_in(team) < coaching.LOST_ROOM and chem < QUIT_CHEM + 8)


POINTS_PER_FORM = 3.1     # points a game per attribute point of whole-club form (tools/room_probe.py --experiment)


def form_points(team):
    """What the room is worth on game day, in points a game against an average room."""
    return (getattr(team, "room_form", 0.0) or 0.0) * POINTS_PER_FORM


def set_form(lg, team, gone=False):
    team.room_form = round(form(lg, team, gone), 3)
    team.room_quit = bool(gone and quits(team))


def _event(lg, team, kind, text, shock, pid=None, news=True):
    team.room_shock = (getattr(team, "room_shock", 0.0) or 0.0) + shock
    log = list(team.room_log or [])
    log.append((lg.year, lg.week, kind, text, round(shock, 1), pid))
    team.room_log = log[-30:]
    if news:
        lg.add_news("Locker Room", text, team.abbr)


def cushion(team):
    """How much of a blow the room absorbs: a disciplined coach and strong captains (0.5-1.2)."""
    caps = [p for p in team.roster if is_captain(team, p)]
    lead = max((p.attrs.get("leadership", 40) for p in caps), default=50)
    return max(0.5, min(1.2, 1.0 - (team.coach.r("discipline") - 10) * 0.03 - max(0, lead - 70) * 0.01))


# ── Weekly ────────────────────────────────────────────────────────────────────

def weekly(lg, results):
    """After a week's games: partnerships, reactions to lost jobs, the room's mood and events."""
    ensure(lg)
    played = {}
    for res in results:
        for abbr in (res.home, res.away):
            played[abbr] = res
    rng = random.Random(zlib.crc32(f"room:{lg.year}:{lg.week}".encode()))
    for abbr, team in lg.teams.items():
        res = played.get(abbr)
        if res is not None:
            _rapport_game(team, res)
            _lost_jobs(lg, team, res)
        team.room_shock = (getattr(team, "room_shock", 0.0) or 0.0) * SHOCK_FADE
        old = chemistry(team)
        team.chemistry = round(old + (target(lg, team) - old) * WEEKLY_PULL, 1)
        _morale_drift(team)
        _events(lg, team, rng)
        if abbr == lg.user_abbr and label(old) != label(team.chemistry):
            better = team.chemistry > old
            lg.add_news("Locker Room", f"The locker room is {'coming together' if better else 'slipping'}: "
                                       f"the mood is now {label(team.chemistry).lower()} "
                                       f"({team.chemistry:.0f}).", abbr)


def _morale_drift(team):
    chem = chemistry(team)
    members = _members(team)
    starters = team.starter_ids()
    lift, drag = {}, {}
    for p in members:
        g = GROUPS.get(p.position)
        if p.attrs.get("leadership", 40) >= 80 and p.morale >= CONTENT and p.years_pro >= 3:
            lift[g] = LEADER_LIFT
        if p.morale < UNHAPPY and friction(p) > 0.3 and voice(team, p, starters) >= 1.4:
            drag[g] = SULK_DRAG
    for p in members:
        g = GROUPS.get(p.position)
        d = (chem - BASE) * MORALE_PULL + lift.get(g, 0.0) - drag.get(g, 0.0)
        x = (getattr(p, "mood_carry", 0.0) or 0.0) + d
        whole = int(x)
        if whole:
            p.morale = int(max(1, min(100, p.morale + whole)))
        p.mood_carry = x - whole


def _lost_jobs(lg, team, res):
    """A healthy starter who lost his job takes it badly or well, depending on who he is."""
    now = {p.id for p in team.roster if p.id in res.starters}
    before = set(team.room_starters or ())
    team.room_starters = sorted(now)
    if not before or lg.phase != "regular":
        return
    for p in team.roster:
        if p.id not in before or p.id in now or p.is_injured or p.ir or p.ps or p.holdout:
            continue
        if p.position in ("K", "P") or legs.sat(lg, team, p):
            continue
        hit = 3 + p.reputation / 25.0 + _r(p, "ambition") / 50.0 - _r(p, "temperament") / 50.0
        p.morale = int(max(1, p.morale - max(1, round(hit))))
        if friction(p) >= 0.3 and p.reputation >= 40 and getattr(p, "room_flag", None) != lg.year:
            p.room_flag = lg.year
            _event(lg, team, "role", f"{p.position} {p.name} ({team.abbr}) is unhappy about losing his starting "
                                     f"job, and the locker room has noticed.",
                   -(1.5 + p.reputation / 30.0) * cushion(team), p.id,
                   news=p.reputation >= 55 or team.abbr == lg.user_abbr)


def _losing_streak(lg, abbr):
    n = 0
    for wk in sorted(lg.results or {}, reverse=True):
        g = next((g for g in lg.results[wk] if abbr in (g.home, g.away)), None)
        if g is None:
            continue
        if g.winner is not None and g.winner != abbr:
            n += 1
        else:
            break
    return n


def _events(lg, team, rng):
    if lg.phase != "regular":
        return
    year = lg.year
    # A star who has had enough says so in public
    for p in team.roster:
        if (p.morale < 30 and p.reputation >= 45 and _r(p, "temperament") < 50 and not p.ps
                and getattr(p, "wants_out", None) != year and rng.random() < 0.25):
            p.wants_out = year
            _event(lg, team, "speaks", f"{p.position} {p.name} ({team.abbr}) has gone public with his "
                                       f"frustration and wants a change of scenery.",
                   -(2.0 + p.reputation / 20.0) * cushion(team), p.id)
    # A players-only meeting after a run of defeats, called by a respected captain
    if getattr(team, "room_meeting", None) != year and _losing_streak(lg, team.abbr) >= 3 \
            and chemistry(team) < 60:
        caps = sorted((p for p in team.roster if is_captain(team, p)),
                      key=lambda p: -p.attrs.get("leadership", 40))
        if caps and caps[0].attrs.get("leadership", 40) >= 75 and rng.random() < 0.35:
            c = caps[0]
            team.room_meeting = year
            for p in team.roster:
                p.morale = int(min(100, p.morale + 3))
            _event(lg, team, "meeting", f"After {_losing_streak(lg, team.abbr)} straight defeats, captain "
                                        f"{c.name} called a players-only meeting in {team.city}.",
                   3.5 + (c.attrs.get("leadership", 40) - 75) * 0.15, c.id)


# ── Hooks from other systems ──────────────────────────────────────────────────

def on_incident(lg, team, p):
    """An off-field incident (reputation.weekly_incidents) unsettles the room."""
    if team is None or team.chemistry is None:
        return
    _event(lg, team, "incident", f"{p.name}'s incident is a distraction in the locker room.",
           -(1.5 + p.reputation * 0.05) * cushion(team), p.id, news=False)


def on_departure(lg, team, p, how):
    """A captain or respected veteran leaving (trade or release) shakes the room, more in season."""
    if team is None or team.chemistry is None:
        return
    lead = p.attrs.get("leadership", 40)
    cap = is_captain(team, p)
    if team.captains and cap:
        team.captains = [i for i in team.captains if i != p.id]
    if not cap and (lead < 72 or p.years_pro < 4):
        return
    in_season = lg.phase in ("regular", "playoffs")
    hit = (1.5 + max(0, lead - 60) / 12.0 + (1.5 if cap else 0.0)) * (1.0 if in_season else 0.35)
    if not in_season and not cap:
        return
    for q in team.roster:
        if q.id != p.id and GROUPS.get(q.position) == GROUPS.get(p.position):
            q.morale = int(max(1, q.morale - (3 if in_season else 1)))
    who = "captain" if cap else "veteran leader"
    _event(lg, team, "departure", f"The {team.name} locker room is stunned after {how} {who} {p.name}.",
           -hit, p.id, news=in_season and (cap or team.abbr == lg.user_abbr))
    if cap and in_season:
        name_captains(lg, team, fill_only=True, leaving=p)


def development(player, team):
    """Development multiplier from the room (1.0 at BASE; young players feel it most)."""
    if team is None or getattr(team, "chemistry", None) is None:
        return 1.0
    w = 1.0 if player.age <= 25 else 0.5
    return 1.0 + (chemistry(team) - BASE) / CHEM_SPAN * DEV_W * w


def fa_appeal(team):
    return (chemistry(team) - BASE) / 700.0


def trade_mult(lg, team, p):
    """A CPU club's view of a player's character (front_office.player_mult)."""
    m = 1.0
    if p.team == team.abbr:
        if getattr(p, "wants_out", None) == lg.year:
            m *= 0.85                         # he has asked out: move him
        elif friction(p) >= 0.45 and chemistry(team) < QUIT_CHEM:
            m *= 0.92
        return m
    m *= 1.0 - 0.10 * min(1.0, friction(p))
    if p.attrs.get("leadership", 40) >= 80 and p.age >= 27:
        m *= 1.03
    return m


# ── Captains ──────────────────────────────────────────────────────────────────

def captain_score(team, p, starters):
    v = p.attrs.get("leadership", 40) * 1.0 + min(p.years_pro, 10) * 2.0 + p.reputation * 0.2
    v += 15 if p.id in starters else 0
    v -= friction(p) * 30
    return v


ST_CORE = ("LB", "S", "CB", "TE", "RB", "FB", "WR")    # backups who play on the coverage and return units


def captain_unit(p, starters):
    if p.position in ("K", "P") or (p.id not in starters and p.position in ST_CORE):
        return "special"
    return "offense" if p.position in OFF else "defense"


def name_captains(lg, team, fill_only=False, leaving=None):
    """The head coach names his captains: two on offense, two on defense, one on special teams."""
    starters = team.starter_ids()
    pool = [p for p in team.roster if not p.ps and not p.ir and not p.holdout and p is not leaving]
    ids = {p.id for p in pool}
    chosen = [i for i in (team.captains or []) if i in ids] if fill_only else []
    have = {}
    for p in pool:
        if p.id in chosen:
            u = captain_unit(p, starters)
            have[u] = have.get(u, 0) + 1
    for unit, n in CAPTAINS.items():
        cands = [p for p in pool if p.id not in chosen and captain_unit(p, starters) == unit]
        cands.sort(key=lambda p: -captain_score(team, p, starters))
        chosen += [p.id for p in cands[:max(0, n - have.get(unit, 0))]]
    team.captains = chosen[:MAX_CAPTAINS]


def set_captains(team, ids):
    """The user's own captains (at most MAX_CAPTAINS)."""
    team.captains = list(dict.fromkeys(ids))[:MAX_CAPTAINS]
    team.user_captains = True


def season_start(lg):
    """Summer: new rooms form. Chemistry keeps part of last season's, captains are named again."""
    for team in lg.teams.values():
        if not getattr(team, "rapport_seeded", False):
            seed_rapport(team)
        _prune_rapport(team)
        if not (team.abbr == lg.user_abbr and getattr(team, "user_captains", False)):
            name_captains(lg, team)
        else:
            name_captains(lg, team, fill_only=True)
        team.room_shock = 0.0
        team.room_starters = None
        t = target(lg, team)
        team.chemistry = round(t if team.chemistry is None else
                               team.chemistry * SUMMER_KEEP + t * (1 - SUMMER_KEEP), 1)
        set_form(lg, team)


# ── Player dynamics: partnerships ─────────────────────────────────────────────

def _pairs(team):
    """(QB, receivers) and the offensive line, the partnerships that run on timing."""
    qbs = [p for p in team.roster if p.position == "QB"]
    recs = [p for p in team.roster if p.position in ("WR", "TE", "RB", "FB")]
    ol = [p for p in team.roster if p.position in ("OT", "IOL")]
    out = [(q, r) for q in qbs for r in recs]
    out += [(a, b) for i, a in enumerate(ol) for b in ol[i + 1:]]
    return out


def _bump(a, b, n=1):
    for x, y in ((a, b), (b, a)):
        d = x.rapport if x.rapport is not None else {}
        d[y.id] = min(RAPPORT_CAP, d.get(y.id, 0) + n)
        x.rapport = d


def seed_rapport(team):
    """A new league (or an old save): teammates have played together for their seasons at the club."""
    import reputation
    for a, b in _pairs(team):
        yrs = min(reputation.tenure(a), reputation.tenure(b)) - 1
        n = yrs * SEED_GAMES if yrs > 0 else 0
        # an old save part-way through a season: games both have played this season
        n += min(a.season_stats.get("gp", 0), b.season_stats.get("gp", 0))
        if n > 0:
            _bump(a, b, n)
    team.rapport_seeded = True


def _prune_rapport(team):
    ids = {p.id for p in team.roster}
    for p in team.roster:
        if p.rapport:
            p.rapport = {k: v for k, v in p.rapport.items() if k in ids}


def _rapport_game(team, res):
    lines = res.player_stats
    qbs = [p for p in team.roster if p.position == "QB" and (lines.get(p.id) or {}).get("pass_att", 0) >= 8]
    for q in qbs:
        for r in team.roster:
            if r is not q and (lines.get(r.id) or {}).get("targets", 0) >= 1:
                _bump(q, r)
    ol = [p for p in team.roster if p.position in ("OT", "IOL") and (lines.get(p.id) or {}).get("off_snaps", 0) >= 25]
    for i, a in enumerate(ol):
        for b in ol[i + 1:]:
            _bump(a, b)


def games_together(a, b):
    return (a.rapport or {}).get(b.id, 0) if a is not None and b is not None else 0


def familiarity(a, b):
    """0 (first game together) to 1 (two seasons or more)."""
    return min(1.0, games_together(a, b) / RAPPORT_FULL)


def comp_edge(qb, rec):
    """Completion-rate change for this quarterback and receiver (engine)."""
    return RAPPORT_COMP * (familiarity(qb, rec) - RAPPORT_MID)


def line_cohesion(ol):
    """0-1: how long these linemen have played together (average over every pair)."""
    pairs = [(a, b) for i, a in enumerate(ol) for b in ol[i + 1:]]
    if not pairs:
        return OL_MID
    return sum(familiarity(a, b) for a, b in pairs) / len(pairs)


def ol_form(ol):
    """Form (attribute points) for the starting line from its cohesion (engine)."""
    return OL_COHESION * (line_cohesion(ol) - OL_MID)


def partners(p, team, n=4):
    """His longest partnerships at the club: [(teammate, games together)]."""
    if not p.rapport or team is None:
        return []
    by_id = {q.id: q for q in team.roster}
    out = [(by_id[k], v) for k, v in p.rapport.items() if k in by_id]
    out.sort(key=lambda x: -x[1])
    return out[:n]
