"""
coordinators.py — coordinators with systems of their own, and who really runs each side of the ball.

Every offensive and defensive coordinator has a system he teaches and his own habits in it
(StaffMember.scheme / habits). Every head coach either runs a side of the ball himself or hands it
to his coordinator (Coach.hands): most run the side they grew up on and leave the other to a
coordinator, a few hand over both or neither.

What a club plays is always read from its head coach (Coach.off_scheme, def_scheme, tendencies), as
before. On a side he has handed over, those hold his coordinator's system; what the head coach would
run himself waits in Coach.own and comes back when he leaves the club (release). So:

  * a new coordinator on a side he runs brings a new system, from the next offseason on (sync);
  * a new head coach may keep a coordinator and his system, or bring his own man (new_head_coach);
  * a coordinator who gets a head coaching job elsewhere takes his system with him (season.hire_coach).

Plain tables and small functions, for the port.
"""
import random
import zlib

from coach import (DEFENSIVE_SCHEMES, OFFENSIVE_SCHEMES, SCHEME_COMMITTEE, SCHEME_CONCEPTS, SCHEME_SITUATIONAL,
                   SIT_KEYS)

ROLE = {"off": "OC", "def": "DC"}
SIDE = {"OC": "off", "DC": "def"}
UNIT = {"off": "offense", "def": "defense"}

# Chance a head coach hands a side over: about even when he is as good on both, by how much better he is on
# the other side. (In the NFL about half of head coaches call their own offense; few run the defense as well.)
HAND_BASE = 0.45
HAND_GAP = 0.09
HAND_MIN, HAND_MAX = 0.05, 0.95

SAME_SYSTEM = 0.45       # a coordinator already in place shares his head coach's own taste this often
BRING_OWN = 0.55         # chance a new head coach replaces a coordinator he hands a side to
KEEP_SYSTEM = 2.0        # what running the club's present system is worth in a coordinator search (staff points)
WANTED_SYSTEM = 4.0      # ... and running the system the head coach is looking for
POOL_EACH = 5            # coordinators of each kind looking for work, so a search has a choice of systems
NOISE = 0.08             # how far a coordinator's habits vary around his system (as for head coaches)


def _rng(*key):
    """Its own dice, so filling in an old save or a new league does not move the league's random numbers."""
    return random.Random(zlib.crc32(":".join(str(k) for k in key).encode()))


def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


# ── Systems and habits ───────────────────────────────────────────────────────

def _base(side, scheme):
    if side == "def":
        d = DEFENSIVE_SCHEMES[scheme]
        return {k: d[k] for k in ("blitz", "zone", "two_high", "front")}
    out = dict(OFFENSIVE_SCHEMES[scheme])
    out.update(SCHEME_CONCEPTS[scheme])
    out.update(SCHEME_SITUATIONAL[scheme])
    out["committee"] = SCHEME_COMMITTEE[scheme]
    return out


def _keys(side):
    return ("blitz", "zone", "two_high", "front") if side == "def" else \
        tuple(OFFENSIVE_SCHEMES["Pro Style"]) + ("play_action", "rpo", "trick", "committee") + SIT_KEYS


def make_habits(side, scheme, rng):
    """A coordinator's own habits around his system."""
    out = {}
    for k, v in _base(side, scheme).items():
        if isinstance(v, str):
            out[k] = v
            continue
        lo, hi, sd = (-1.0, 1.0, NOISE) if k in ("pass_lean", "deep") else \
            (-0.25, 0.25, NOISE * 0.5) if k in ("sit_early", "sit_short", "sit_rz") else (0.0, 1.0, NOISE)
        out[k] = _clip(v + rng.gauss(0, sd), lo, hi)
    return out


def _any_scheme(lg, side, rng):
    """A system as common as it is in this league: half copied from a club, half from the usual mix."""
    import eras
    if lg is not None and lg.teams and rng.random() < 0.5:
        c = rng.choice(list(lg.teams.values())).coach
        return c.off_scheme if side == "off" else c.def_scheme
    table = eras.BASE_SCHEMES if side == "off" else eras.BASE_DEFENSES
    return rng.choices(list(table), weights=list(table.values()))[0]


def running(coach, side):
    """The system played on a side."""
    return coach.off_scheme if side == "off" else coach.def_scheme


def _set(coach, side, scheme, habits):
    if side == "off":
        coach.off_scheme = scheme
    else:
        coach.def_scheme = scheme
    coach.tendencies.update(habits)


def _habits_of(coach, side):
    return {k: coach.tendencies[k] for k in _keys(side) if k in coach.tendencies}


# ── Who runs what ─────────────────────────────────────────────────────────────

def hands(coach):
    """{side: True if he leaves it to his coordinator}. An interim coach keeps everything as it was."""
    if coach.interim:
        return {"off": False, "def": False}
    if coach.hands is None:
        out = {}
        for side, mine, other in (("off", "offense", "defense"), ("def", "defense", "offense")):
            p = _clip(HAND_BASE + HAND_GAP * (coach.r(other) - coach.r(mine)), HAND_MIN, HAND_MAX)
            out[side] = _rng("hands", side, coach.name).random() < p
        coach.hands = out
    return coach.hands


def runner(team, side):
    """The coordinator who runs a side, or None when the head coach does it himself."""
    st = getattr(team, "staff", None) or {}
    return st.get(ROLE[side]) if hands(team.coach)[side] else None


def own_system(coach, side):
    """The system a head coach would run himself."""
    return coach.own[side][0] if coach.own and side in coach.own else running(coach, side)


def ensure_member(lg, m, scheme=None):
    """Give a coordinator without a system (old saves, new hires) one of his own."""
    side = SIDE.get(m.role)
    if side is None or m.scheme:
        return m
    rng = _rng("system", m.name, m.role)
    m.scheme = scheme or _any_scheme(lg, side, rng)
    m.habits = make_habits(side, m.scheme, rng)
    return m


def ensure(lg):
    """
    Fill in new leagues and old saves. What each club plays does not change: a coordinator who runs a side
    gets the system already in place, and his head coach may have a different one of his own.
    """
    for team in lg.teams.values():
        c = team.coach
        if not getattr(team, "staff", None):
            continue
        for side, role in ROLE.items():
            m = team.staff.get(role)
            if m is None or m.scheme:
                continue
            rng = _rng("staff", team.abbr, m.name, side)
            if hands(c)[side]:
                m.scheme, m.habits = running(c, side), _habits_of(c, side)
                if rng.random() >= SAME_SYSTEM and not (c.own and side in c.own):
                    own = _any_scheme(lg, side, rng)
                    c.own = {**(c.own or {}), side: (own, make_habits(side, own, rng))}
                team.installed = {**(team.installed or {}), side: m.name}
            else:
                ensure_member(lg, m, running(c, side) if rng.random() < SAME_SYSTEM else None)
    fill_pool(lg)


def fill_pool(lg):
    """Enough coordinators out of work for a search to have a choice of systems."""
    import staff
    for role in SIDE:
        while sum(1 for m in lg.staff_pool if m.role == role) < POOL_EACH:
            lg.staff_pool.append(staff.StaffMember(role))
    for m in lg.staff_pool:
        ensure_member(lg, m)


# ── Changes ─────────────────────────────────────────────────────────────────

def _install(lg, team, side, m):
    """Put a coordinator's system in place on the side he runs. Returns the old system."""
    c = team.coach
    old = running(c, side)
    if not (c.own and side in c.own):
        c.own = {**(c.own or {}), side: (old, _habits_of(c, side))}
    _set(c, side, m.scheme, m.habits)
    team.installed = {**(team.installed or {}), side: m.name}
    return old


def sync(lg, news=True):
    """
    Offseason: every coordinator who runs a side and is new in the job puts his system in; those who stay keep
    what the league's trends have done to their habits. Returns [(team, side, old, new)] for changed systems.
    """
    changes = []
    for team in lg.teams.values():
        for side in ROLE:
            m = runner(team, side)
            if m is None:
                continue
            ensure_member(lg, m)
            c = team.coach
            if (team.installed or {}).get(side) == m.name and running(c, side) == m.scheme:
                m.habits = _habits_of(c, side)
                continue
            old = _install(lg, team, side, m)
            if old == m.scheme:
                continue
            changes.append((team, side, old, m.scheme))
            c.system_log = (c.system_log or []) + [(lg.year, team.abbr, side, old, m.scheme,
                                                    f"with new coordinator {m.name}")]
            if news:
                lg.add_news("Coaching", f"New {m.title.lower()} {m.name} moves the {team.full_name} {UNIT[side]} "
                                        f"from {old} to {m.scheme}.", team.abbr)
    return changes


def pick(lg, team, role, prefer=None, rng=random):
    """
    The best coordinator out of work for a club (taken out of the pool), or a new one. Clubs lean toward
    a man who runs what they already play, or the system being looked for (prefer).
    """
    import staff
    side = SIDE[role]
    now = running(team.coach, side)
    cands = [ensure_member(lg, m) for m in lg.staff_pool if m.role == role]
    if prefer:
        cands = [m for m in cands if m.scheme == prefer]
    if not cands:
        m = staff.StaffMember(role)
        return ensure_member(lg, m, prefer or (now if rng.random() < 0.5 else None))
    m = max(cands, key=lambda x: x.overall + rng.gauss(0, 1.5) + (KEEP_SYSTEM if x.scheme == now else 0.0))
    lg.staff_pool.remove(m)
    m.seasons = 0
    return m


def change_for(lg, team, side, new):
    """The head coach replaces the coordinator who runs a side with one who runs another system. Returns (old, new) men."""
    role = ROLE[side]
    old = team.staff[role]
    man = pick(lg, team, role, prefer=new)
    old.seasons = 0
    lg.staff_pool.append(old)
    team.staff[role] = man
    _install(lg, team, side, man)
    return old, man


def release(c):
    """A head coach leaves his club: he takes his own systems with him, not his coordinators'."""
    for side, (scheme, habits) in (c.own or {}).items():
        _set(c, side, scheme, habits)
    c.own = None


def promoted(c, m):
    """A coordinator becomes a head coach: he runs his old side himself, his way."""
    side = SIDE[m.role]
    ensure_member(None, m)
    _set(c, side, m.scheme, m.habits)
    c.hands = {**hands(c), side: False}


def new_head_coach(lg, team):
    """
    A new head coach settles who runs each side. A CPU coach may bring his own coordinator for a side he hands
    over (one who runs what he believes in, if there is one); at the user's club the staff stays the user's choice.
    """
    c = team.coach
    team.installed = None
    for side, role in ROLE.items():
        m = runner(team, side)
        if m is None:
            continue
        ensure_member(lg, m)
        want = own_system(c, side)
        if team.abbr != lg.user_abbr and m.scheme != want and random.random() < BRING_OWN:
            best = [x for x in lg.staff_pool if x.role == role and ensure_member(lg, x).scheme == want]
            man = max(best, key=lambda x: x.overall + random.gauss(0, 1.5)) if best else pick(lg, team, role)
            if man in lg.staff_pool:
                lg.staff_pool.remove(man)
            man.seasons = 0
            m.seasons = 0
            lg.staff_pool.append(m)
            team.staff[role] = m = man
            how = f"brings in {m.title.lower()} {m.name}, who will run the {UNIT[side]}"
        else:
            how = f"leaves the {UNIT[side]} to {m.title.lower()} {m.name}"
        _install(lg, team, side, m)
        lg.add_news("Coaching", f"{c.name} {how} ({m.scheme}).", team.abbr)


def hired(lg, team, m):
    """The user has hired a coordinator. Out of season his system goes straight in; during one it waits."""
    if m.role not in SIDE:
        return
    ensure_member(lg, m)
    if lg.phase not in ("regular", "playoffs"):
        sync(lg)


def effect_text(lg, team, m):
    """What hiring a coordinator would do to the club's systems, in one sentence ("" for other coaches)."""
    side = SIDE.get(m.role)
    if side is None:
        return ""
    ensure_member(lg, m)
    c, now = team.coach, running(team.coach, side)
    if not hands(c)[side]:
        return f"{c.name} runs the {UNIT[side]} himself, so you keep {now}."
    if m.scheme == now:
        return f"He runs {now} too, so your {UNIT[side]} keeps its system."
    when = "from next season" if lg.phase in ("regular", "playoffs") else "this season"
    return f"He would run the {UNIT[side]}: it moves from {now} to {m.scheme} {when}."


def who_text(team, side):
    """'Air Raid, run by coordinator Sam Hill (Theo Taylor's own: Pro Style)'."""
    c, m = team.coach, runner(team, side)
    now = running(c, side)
    if m is None:
        return f"{now}, run by {'interim coach ' if c.interim else ''}{c.name} himself"
    own = own_system(c, side)
    return f"{now}, run by coordinator {m.name}" + (f" ({c.name} would run {own})" if own != now else "")


def hands_text(coach):
    """What a head coach leaves to his coordinators."""
    h = hands(coach)
    if h["off"] and h["def"]:
        return "Leaves both sides to his coordinators."
    if h["off"]:
        return "Runs the defense, leaves the offense to his coordinator."
    if h["def"]:
        return "Runs the offense, leaves the defense to his coordinator."
    return "Runs both sides himself."
