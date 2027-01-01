"""
identity.py — what each club is known for, and how that changes.

A club's style lives on its head coach (coach.py), so it already moves when coaches
change. This module adds three things on top:

1. Season identities. At the end of every season (and live, season to date) each club's
   offense and defense get a name for what they actually did on the field, judged against
   the rest of the league that year: "Ground and Pound", "Vertical Shots", "Blitz-Happy",
   "Bend Don't Break". It is read from results and the coach's habits, never set by hand.
2. Traditions. A club that keeps the same identity for several seasons becomes known for
   it ("known for: Ground and Pound, 6 seasons"). Winning seasons build a tradition faster
   than losing ones, and every tradition fades once the club stops playing that way, so no
   franchise is tied to one style forever. Owners and fans like a winning tradition: a coach
   who fits it gets a little extra appeal at the next hire, and after a failed coach they
   lean away from his system.
3. Coaches change their own systems. Every offseason an adaptable coach whose roster no
   longer suits his system, or whose system keeps losing, may move to another one
   (offense or defense, usually to a related system, more readily on a side a coordinator runs, which
   in real football means a new coordinator who brings his own scheme). Stubborn and old
   coaches rarely do.

Plain tables and small functions, for the port.
"""
import math
import random

import coach as coach_mod
import coordinators
from coach import OFFENSIVE_SCHEMES, DEFENSIVE_SCHEMES

# ── Identity tables ───────────────────────────────────────────────────────────
# name: (plain description, {feature: weight}). A club's score for an identity is the
# weighted sum of its features as standard scores against the league that season; the
# best score names the unit when it is clear enough (MIN_SCORE), otherwise "Balanced".
# Features ending in _t are the coach's habits (coach.tendencies); the rest are results.

OFF_IDENTITIES = {
    "Ground and Pound": ("Runs the ball more than almost anyone, often with extra blockers on the field.",
                         {"pass_rate": -1.0, "heavy_t": 0.35}),
    "Air Show": ("Throws more than almost anyone and piles up passing yards.",
                 {"pass_rate": 0.75, "pass_yds": 0.55}),
    "Vertical Shots": ("Throws the ball down the field: long average throws and big plays in the air.",
                       {"adot": 1.0, "nya": 0.30}),
    "Dink and Dunk": ("Short, quick throws and a high completion rate: moves the chains a few yards at a time.",
                      {"adot": -0.85, "comp": 0.55}),
    "Option Attack": ("The quarterback is part of the run game: designed runs, read options and RPOs.",
                      {"qb_run_t": 1.0, "rpo": 0.35}),
    "Hurry-Up": ("Plays fast and runs more snaps than other teams.",
                 {"plays": 0.70, "tempo_t": 0.65}),
    "Misdirection": ("Motion, play-action and trick plays: makes defenses guess.",
                     {"motion": 0.60, "pa": 0.55, "trick_t": 0.30}),
    "Screen Game": ("Lives on screens to the backs and receivers.",
                    {"screen": 1.05}),
    "Ball Control": ("Long drives, few turnovers, keeps the other offense off the field.",
                     {"top": 0.85, "turnovers": -0.45}),
    "Explosive": ("Scores a lot and gains big chunks through the air and on the ground.",
                  {"ppg": 0.60, "nya": 0.50, "ypc": 0.30}),
    "Fourth-Down Gamblers": ("Goes for it on fourth down far more than other teams.",
                             {"fourth": 1.10}),
}
DEF_IDENTITIES = {
    "Blitz-Happy": ("Sends extra rushers more than almost anyone.",
                    {"blitz_t": 0.95, "sacks": 0.35}),
    "Sack Party": ("Gets to the quarterback: one of the league's best pass rushes.",
                   {"sacks": 1.05}),
    "No-Fly Zone": ("Very hard to throw on: few yards allowed per pass.",
                    {"opp_nya": -1.05}),
    "Run Wall": ("Very hard to run on: few yards allowed per carry.",
                 {"opp_ypc": -1.05}),
    "Ball Hawks": ("Takes the ball away: interceptions and forced fumbles.",
                   {"takeaways": 1.05}),
    "Bend Don't Break": ("Gives up yards between the twenties but not points: two deep safeties, tight in the red zone.",
                         {"opp_yds": 0.55, "opp_ppg": -0.55, "two_high_t": 0.30}),
    "Man Island": ("Plays tight man coverage and trusts its corners alone.",
                   {"zone_t": -0.95}),
    "Lockdown": ("One of the league's stingiest defenses in points allowed.",
                 {"opp_ppg": -1.05}),
}
BALANCED = "Balanced"
BALANCED_DESC = "No single trait stands out against the rest of the league."
MIN_SCORE = 1.0          # how clear a trait must be (about one standard score) to name the unit after it
MIN_SCORE_DEF = 0.85     # defenses have fewer traits to stand out in
MIN_GAMES = 4            # games before a season-to-date identity is shown

# How a coach's habits lean toward an identity (for owners hiring to a tradition).
# Results-only identities (Explosive, Lockdown...) carry no lean: any system can earn them.
AFFINITY = {
    "Ground and Pound": {"pass_lean": -1.2, "heavy": 0.8},
    "Air Show": {"pass_lean": 1.2},
    "Vertical Shots": {"deep": 1.0},
    "Dink and Dunk": {"deep": -1.0},
    "Option Attack": {"qb_run": 1.4},
    "Hurry-Up": {"tempo": 1.2},
    "Misdirection": {"motion": 0.8, "play_action": 0.6},
    "Screen Game": {"screen": 1.2},
    "Blitz-Happy": {"blitz": 1.6},
    "Bend Don't Break": {"two_high": 1.2},
    "Man Island": {"zone": -1.4},
}
NEUTRAL_T = {"pass_lean": 0.0, "heavy": 0.4, "deep": 0.1, "qb_run": 0.2, "tempo": 0.5, "motion": 0.55,
             "play_action": 0.5, "screen": 0.35, "blitz": 0.28, "two_high": 0.5, "zone": 0.55}

# Traditions
TRAD_DECAY = 0.72        # a season's weight left after each later season
TRAD_KNOWN = 2.0         # strength at which a club is "known for" an identity (about 3 straight seasons)
TRAD_APPEAL = 1.2        # most a fitting coach gains at the next hire (hire scores spread about 1.6)
PENDULUM_SCHEME = 0.8    # appeal lost by a candidate who runs the system of a coach just fired for losing

# Coaches changing systems (each offseason). Tuned for a few changes a season league-wide.
SWITCH_BASE = 0.016
SWITCH_MISFIT = 0.050    # per OVR point of roster fit a better system would add, beyond MISFIT_FREE
MISFIT_FREE = 1.0
SWITCH_LOSING = 0.10     # after a losing season (twice that after two)
SWITCH_STALE = 0.05      # his system has been losing around the league
SWITCH_MAX = 0.40
WEAK_SIDE = 1.6          # a side his coordinator runs changes more easily: he replaces the man (coordinators.py)
SETTLE = 3               # seasons a coach stays with a new system before he would change again
ASK_YES, ASK_NO = 1.5, -3.0     # what your answer does to your coach's trust in you (coaching.working)
KEEP_HABITS = 0.5        # share of his personal habits (away from the old system) he keeps in the new one

# Systems that are close cousins: a coach usually moves within a family.
OFF_FAMILY = {
    "West Coast": "timing", "Erhardt-Perkins": "timing", "Pro Style": "timing",
    "Air Raid": "spread", "Run and Shoot": "spread", "Air Coryell": "spread", "Veer and Shoot": "spread",
    "Zone Run": "zone", "Wide Zone": "zone", "Pistol": "zone",
    "Power Run": "power", "Wing-T": "power",
    "Spread Option": "option", "Flexbone": "option",
}
DEF_FAMILY = {
    "4-3 Over": "four", "Tampa 2": "four", "Wide 9 Attack": "four", "46 Blitz": "four", "Cover 3": "four",
    "3-4 Two Gap": "three", "Zone Blitz": "three", "Press Man": "three",
    "Two-High Match": "split", "Three-High": "split", "Sim Pressure": "split",
}
FAMILY_PULL = 1.0
# How common each system is as a choice (rare college systems are rarely picked)
OFF_COMMON = {"Wing-T": 0.15, "Flexbone": 0.12}


def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


# ── Season identities ────────────────────────────────────────────────────────

def _raw(lg, team, games):
    """Per-season features for one club (None with too few games)."""
    off, dfn, n = {}, {}, 0
    for g in games:
        if team.abbr not in (g.home, g.away):
            continue
        opp = g.away if g.home == team.abbr else g.home
        for k, v in g.team_stats[team.abbr].items():
            off[k] = off.get(k, 0) + v
        for k, v in g.team_stats[opp].items():
            dfn[k] = dfn.get(k, 0) + v
        n += 1
    if n < 1:
        return None
    t = team.coach.tendencies
    g = lambda d, k: d.get(k, 0)        # noqa: E731
    drop = g(off, "pass_att") + g(off, "sacked")
    plays = drop + g(off, "rush_att")
    odrop = g(dfn, "pass_att") + g(dfn, "sacked")
    return {
        "games": n,
        "pass_rate": drop / max(1, plays),
        "pass_yds": g(off, "pass_yds") / n,
        "adot": g(off, "iay") / max(1, g(off, "pass_att")),
        "comp": g(off, "pass_cmp") / max(1, g(off, "pass_att")),
        "nya": (g(off, "pass_yds") - g(off, "sack_yds")) / max(1, drop),
        "ypc": g(off, "rush_yds") / max(1, g(off, "rush_att")),
        "ppg": g(off, "points") / n,
        "plays": plays / n,
        "rpo": g(off, "rpo_pass") / max(1, plays),
        "motion": g(off, "motion_snaps") / max(1, plays),
        "pa": g(off, "pa_att") / max(1, g(off, "pass_att")),
        "screen": g(off, "screen_att") / max(1, g(off, "pass_att")),
        "top": g(off, "top") / n,
        "turnovers": g(off, "turnovers") / n,
        "fourth": g(off, "fourth_att") / n,
        "sacks": g(dfn, "sacked") / max(1, odrop),
        "opp_nya": (g(dfn, "pass_yds") - g(dfn, "sack_yds")) / max(1, odrop),
        "opp_ypc": g(dfn, "rush_yds") / max(1, g(dfn, "rush_att")),
        "opp_ppg": g(dfn, "points") / n,
        "opp_yds": (g(dfn, "pass_yds") + g(dfn, "rush_yds")) / n,
        "takeaways": g(dfn, "turnovers") / n,
        "heavy_t": t.get("heavy", 0.4), "qb_run_t": t.get("qb_run", 0.2), "tempo_t": t.get("tempo", 0.5),
        "trick_t": t.get("trick", 0.35), "blitz_t": t.get("blitz", 0.28), "two_high_t": t.get("two_high", 0.5),
        "zone_t": t.get("zone", 0.55),
    }


def _standardize(raws):
    """{abbr: {feature: standard score}} against the league that season."""
    keys = [k for k in next(iter(raws.values())) if k != "games"]
    out = {a: {} for a in raws}
    for k in keys:
        vals = [r[k] for r in raws.values()]
        mu = sum(vals) / len(vals)
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / len(vals)) or 1.0
        for a, r in raws.items():
            out[a][k] = (r[k] - mu) / sd
    return out


def _best(z, table, least):
    scores = {name: sum(w * z.get(f, 0.0) for f, w in feats.items()) for name, (_, feats) in table.items()}
    name = max(scores, key=scores.get)
    return name if scores[name] >= least else BALANCED


def league_identities(lg, games=None):
    """{abbr: (offense identity, defense identity)} for a set of games (default: this season so far)."""
    if games is None:
        games = [g for w in sorted(lg.results) for g in lg.results[w]]
    raws = {}
    for team in lg.teams.values():
        r = _raw(lg, team, games)
        if r is not None and r["games"] >= MIN_GAMES:
            raws[team.abbr] = r
    if len(raws) < 4:
        return {}
    zs = _standardize(raws)
    return {a: (_best(z, OFF_IDENTITIES, MIN_SCORE), _best(z, DEF_IDENTITIES, MIN_SCORE_DEF)) for a, z in zs.items()}


def describe(name):
    """Plain description of an identity."""
    if name in OFF_IDENTITIES:
        return OFF_IDENTITIES[name][0]
    if name in DEF_IDENTITIES:
        return DEF_IDENTITIES[name][0]
    return BALANCED_DESC


# ── History and traditions ────────────────────────────────────────────────────

def record_season(lg, games):
    """End of season: name every club's identities, keep them in its history, build traditions."""
    ids = league_identities(lg, games)
    for team in lg.teams.values():
        if team.abbr not in ids:
            continue
        o, d = ids[team.abbr]
        rec = lg.standings.get(team.abbr)
        pct = rec.pct if rec is not None else 0.5
        if team.identity_history is None:
            team.identity_history = []
        c = team.coach
        team.identity_history.append({"year": lg.year, "off": o, "def": d, "off_scheme": c.off_scheme,
                                      "def_scheme": c.def_scheme, "coach": c.name, "pct": round(pct, 3)})
        team.identity_history = team.identity_history[-60:]
        trad = dict(team.tradition or {})
        before = {k for k, v in trad.items() if v >= TRAD_KNOWN}
        for k in list(trad):
            trad[k] *= TRAD_DECAY
        for name in (o, d):
            if name == BALANCED:
                continue
            trad[name] = trad.get(name, 0.0) + 0.5 + pct      # winning seasons build a tradition faster
        team.tradition = {k: v for k, v in trad.items() if v >= 0.15}
        for name in trad:
            now = trad[name] >= TRAD_KNOWN
            if now and name not in before:
                lg.add_news("League", f"The {team.full_name} have made a name for themselves around the league: "
                                      f"{name}. {describe(name)}", team.abbr)
            elif not now and name in before:
                lg.add_news("League", f"The {team.full_name} are no longer the {name} team they were known as.",
                            team.abbr)


def known_for(team):
    """[(identity, seasons running, strength)] the club is known for, strongest first."""
    out = []
    for name, s in (team.tradition or {}).items():
        if s < TRAD_KNOWN:
            continue
        run = 0
        for h in reversed(team.identity_history or []):
            if name not in (h["off"], h["def"]):
                break
            run += 1
        out.append((name, run, s))
    out.sort(key=lambda x: -x[2])
    return out


def known_text(team):
    k = known_for(team)
    if not k:
        return ""
    return "Known for " + " and ".join(f"{n}" + (f" ({r} straight seasons)" if r >= 2 else " (fading)")
                                       for n, r, _ in k[:2])


def affinity(coach, name):
    """How much a coach's habits lean toward an identity (about -1..1)."""
    w = AFFINITY.get(name)
    if not w:
        return 0.0
    t = coach.tendencies
    return _clip(sum(v * (t.get(k, NEUTRAL_T[k]) - NEUTRAL_T[k]) for k, v in w.items()) * 2.0, -1.0, 1.0)


def hire_appeal(team, cand):
    """Extra appeal of a head-coach candidate who fits a winning tradition, less one who runs a failed system."""
    v = 0.0
    for name, s in (team.tradition or {}).items():
        if s >= TRAD_KNOWN * 0.75:
            v += affinity(cand, name) * TRAD_APPEAL * min(1.0, s / (TRAD_KNOWN * 2))
    last = getattr(team, "last_coach", None) or {}
    if last.get("pct") is not None and last["pct"] < 0.45:
        if cand.off_scheme == last.get("off_scheme"):
            v -= PENDULUM_SCHEME
        if cand.def_scheme == last.get("def_scheme"):
            v -= PENDULUM_SCHEME * 0.5
    return v


# ── Coaches changing their systems ─────────────────────────────────────────────

OFF_STARTERS = (("QB", 1, 3.0), ("RB", 1, 1.0), ("WR", 3, 1.0), ("TE", 1, 1.0), ("OT", 2, 0.7), ("IOL", 3, 0.7))
DEF_STARTERS = (("DT", 2, 1.0), ("EDGE", 2, 1.2), ("LB", 3, 1.0), ("CB", 3, 1.0), ("S", 2, 1.0))


def roster_fit(team, scheme, side):
    """Weighted average scheme-OVR edge of the club's starters in a system."""
    from scheme_ovr import delta_for
    tot = w_sum = 0.0
    for pos, n, w in (OFF_STARTERS if side == "off" else DEF_STARTERS):
        for p in team.lineup(pos, n):
            tot += delta_for(p, scheme) * w
            w_sum += w
    return tot / w_sum if w_sum else 0.0


def fit_table(lg, side):
    """
    {abbr: {system: roster fit against the league's average fit in that system}}. Measured against the
    league because some systems flatter every roster a little; what matters is who suits it better than most.
    """
    table = OFFENSIVE_SCHEMES if side == "off" else DEFENSIVE_SCHEMES
    raw = {a: {s: roster_fit(t, s, side) for s in table} for a, t in lg.teams.items()}
    mean = {s: sum(r[s] for r in raw.values()) / len(raw) for s in table}
    return {a: {s: v - mean[s] for s, v in r.items()} for a, r in raw.items()}


def system_success(lg, side, years=3):
    """{system: average winning percentage minus .500} of clubs that ran it in recent seasons."""
    key = "off_scheme" if side == "off" else "def_scheme"
    acc = {}
    for team in lg.teams.values():
        for h in (team.identity_history or [])[-years:]:
            if h.get("year", 0) >= lg.year - years:
                acc.setdefault(h[key], []).append(h["pct"] - 0.5)
    return {s: sum(v) / len(v) for s, v in acc.items()}


def _last_pcts(team, n=2):
    return [(h["w"] + 0.5 * h["t"]) / max(1, h["w"] + h["l"] + h["t"]) for h in (team.history or [])[-n:]]


def switch_chance(team, side, fit_gap, success):
    c = team.coach
    if c.interim or (c.team_seasons or 0) < 1:
        return 0.0
    p = SWITCH_BASE + SWITCH_MISFIT * max(0.0, fit_gap - MISFIT_FREE)
    pcts = _last_pcts(team)
    losing = sum(1 for x in pcts if x < 0.4)
    p += SWITCH_LOSING * losing
    cur = c.off_scheme if side == "off" else c.def_scheme
    if success.get(cur, 0.0) < -0.07:
        p += SWITCH_STALE
    p *= 0.3 + c.r("adaptability") / 20.0 * 1.4            # stubborn coaches rarely change
    if c.age >= 60:
        p *= 0.6
    mine = c.r("offense") if side == "off" else c.r("defense")
    other = c.r("defense") if side == "off" else c.r("offense")
    if coordinators.hands(c)[side]:
        p *= WEAK_SIDE                                       # his coordinator's side: easier to change the man
    elif mine > other + 2:
        p *= 0.6                                             # his own speciality: he believes in it
    return min(SWITCH_MAX, p)


def choose_system(team, side, fit, success, rng=random):
    """(best other system, its score, current system's score) for this roster (fit: {system: edge}) and the league."""
    c = team.coach
    table = OFFENSIVE_SCHEMES if side == "off" else DEFENSIVE_SCHEMES
    fam = OFF_FAMILY if side == "off" else DEF_FAMILY
    cur = c.off_scheme if side == "off" else c.def_scheme

    def score(s):
        v = fit[s] * 0.8 + success.get(s, 0.0) * 6.0
        if fam.get(s) == fam.get(cur):
            v += FAMILY_PULL
        return v

    cur_score = score(cur) + 0.5                             # what he knows has a head start
    best, best_v = None, -1e9
    for s in table:
        if s == cur:
            continue
        v = score(s) + rng.gauss(0, 0.6) + math.log(OFF_COMMON.get(s, 1.0))
        if v > best_v:
            best, best_v = s, v
    return best, best_v, cur_score


def apply_switch(c, side, new):
    """Move a coach to a new system, keeping part of his personal habits."""
    t = c.tendencies
    if side == "off":
        old = c.off_scheme
        pairs = [(OFFENSIVE_SCHEMES[old], OFFENSIVE_SCHEMES[new]),
                 (coach_mod.SCHEME_CONCEPTS.get(old, {}), coach_mod.SCHEME_CONCEPTS.get(new, {})),
                 (coach_mod.SCHEME_SITUATIONAL.get(old, {}), coach_mod.SCHEME_SITUATIONAL.get(new, {})),
                 ({"committee": coach_mod.SCHEME_COMMITTEE.get(old, 0.45)},
                  {"committee": coach_mod.SCHEME_COMMITTEE.get(new, 0.45)})]
        c.off_scheme = new
    else:
        old = c.def_scheme
        o, n = DEFENSIVE_SCHEMES[old], DEFENSIVE_SCHEMES[new]
        pairs = [({k: o[k] for k in ("blitz", "zone", "two_high")}, {k: n[k] for k in ("blitz", "zone", "two_high")})]
        c.def_scheme = new
        t["front"] = n["front"]
    for ob, nb in pairs:
        for k, nv in nb.items():
            if not isinstance(nv, (int, float)):
                continue
            ov = ob.get(k, nv)
            lo, hi = (-1.0, 1.0) if k in ("pass_lean", "deep") else (-0.25, 0.25) if k in (
                "sit_early", "sit_short", "sit_rz") else (0.0, 1.0)
            t[k] = _clip(nv + KEEP_HABITS * (t.get(k, ov) - ov), lo, hi)
    return old


def offseason(lg, rng=random):
    """
    Before the season: some head coaches move to a new offensive or defensive system. At the user's
    club the coach asks first (team.system_ask, answered in the inbox before the first game).
    Returns [(team, side, old, new)] for the changes made.
    """
    changes = []
    fits = {side: fit_table(lg, side) for side in ("off", "def")}
    success = {side: system_success(lg, side) for side in ("off", "def")}
    for team in lg.teams.values():
        team.system_ask = None
        c = team.coach
        if any(e[0] > lg.year - SETTLE for e in c.system_log or []):
            continue                                          # still teaching the last change
        for side in rng.sample(("off", "def"), 2):
            fit = fits[side][team.abbr]
            old = c.off_scheme if side == "off" else c.def_scheme
            new, new_v, cur_v = choose_system(team, side, fit, success[side], rng)
            if new_v <= cur_v:
                continue
            gap = fit[new] - fit[old]
            if rng.random() >= switch_chance(team, side, gap, success[side]):
                continue
            why = _why(team, gap)
            if team.abbr == lg.user_abbr and not team.staff_run:
                team.system_ask = {"year": lg.year, "coach": c.name, "side": side, "old": old, "new": new,
                                   "why": why, "gap": round(gap, 1)}
            else:
                make_change(lg, team, side, new, why)
                changes.append((team, side, old, new))
            break                                             # one change a club in an offseason
    return changes


def make_change(lg, team, side, new, why):
    """Put a club's new system in place, with its news."""
    c = team.coach
    old = c.off_scheme if side == "off" else c.def_scheme
    unit = "offense" if side == "off" else "defense"
    if coordinators.runner(team, side) is not None:              # his coordinator's side: a new man for the job
        out, man = coordinators.change_for(lg, team, side, new)
        text = (f"The {team.full_name} replace {out.title.lower()} {out.name} with {man.name}, who moves the {unit} "
                f"from {old} to {new} {why}.")
    else:
        apply_switch(c, side, new)
        text = f"{c.name} moves the {team.full_name} from {old} to {new} on {unit} {why}."
    c.system_log = (c.system_log or []) + [(lg.year, team.abbr, side, old, new, why)]
    lg.add_news("Coaching", text, team.abbr)


def pending_ask(lg):
    """The user's coach's request to change systems, while it can still be answered (before the first game)."""
    team = lg.user_team
    ask = team.system_ask if team is not None else None
    if not ask or ask["year"] != lg.year or lg.phase != "regular" or lg.week > 0 or ask["coach"] != team.coach.name:
        return None
    return ask


def answer(lg, yes):
    """The user's answer to his coach. Returns (ok, message)."""
    ask, team = pending_ask(lg), lg.user_team
    if ask is None:
        return False, "It is too late to change systems this season."
    team.system_ask = None
    team.office_shock = (team.office_shock or 0.0) + (ASK_YES if yes else ASK_NO)
    if yes:
        make_change(lg, team, ask["side"], ask["new"], ask["why"])
        return True, f"Your team now runs {ask['new']}."
    return True, f"Your team stays with {ask['old']}."


def _why(team, gap):
    pcts = _last_pcts(team)
    if pcts and sum(1 for x in pcts if x < 0.4) >= 1 and gap < 1.5:
        return "after a losing season"
    if gap >= 1.5:
        return "to suit the players he has"
    return "to keep up with the league"
