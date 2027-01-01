"""
The injury model (injuries.py): frequency, severity and recovery stay separate systems, and
the front office responds to injuries on their merits.

    python tests/test_injuries.py        (or python -m pytest tests/test_injuries.py)
"""
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import injuries as inj
from player import generate_player


def _player(pos="WR", age=26, dur=70, seed=1):
    random.seed(seed)
    p = generate_player(pos, age, 120)
    p.attrs["injury_resistance"] = dur
    p.recur = None
    p.recovery = None
    p.cond = 60
    p.load = 0.0
    return p


def test_durability_changes_frequency_not_severity():
    tough, fragile = _player(dur=92), _player(dur=35)
    assert inj.chance(tough, "tackler") < inj.chance(fragile, "tackler") * 0.7
    random.seed(4)
    a = [inj.roll_injury(tough, event="tackler")["weeks"] for _ in range(3000)]
    random.seed(4)
    b = [inj.roll_injury(fragile, event="tackler")["weeks"] for _ in range(3000)]
    assert a == b                                     # same draws, same severity


def test_formula_is_exposure_weighted():
    p = _player()
    one = inj.chance(p, "carrier")
    r = inj.risk(p, "carrier")
    assert abs(one - (1 - (1 - inj.BASE) ** (inj.EXPOSURE["carrier"] * r))) < 1e-12
    # 25 carries expose a back far more than 8
    many = 1 - (1 - one) ** 25
    few = 1 - (1 - one) ** 8
    assert many > 2.5 * few


def test_age_is_personal_and_not_linear():
    rb = _player("RB", age=24)
    base = inj.age_mult(rb)
    assert base == 1.0
    clock = inj.body_clock(rb)
    rb.age = int(clock) + 2
    two = inj.age_mult(rb) - 1
    rb.age = int(clock) + 6
    six = inj.age_mult(rb) - 1
    assert six > 3 * two > 0                          # accelerates with age
    qb = _player("QB", age=31)
    rb2 = _player("RB", age=31)
    qb.inj_clock = rb2.inj_clock = 0.0
    qb.curve_shift = rb2.curve_shift = (0.0, 0.0)
    assert inj.age_mult(qb) < inj.age_mult(rb2)       # a 31-year-old back is older than a QB


def test_recurrence_is_region_specific():
    p = _player()
    before_ham = inj.risk(p, "route")
    before_hit = inj.risk(p, "qb_hit")
    inj.add_recurrence(p, {"tier": "moderate", "region": "hamstring"})
    assert inj.risk(p, "route") > before_ham * 1.2    # routes strain hamstrings
    assert inj.risk(p, "qb_hit") < before_hit * 1.05  # a hit to the QB barely cares
    random.seed(3)
    names = [inj.pick_type(p, "route") for _ in range(2000)]
    q = _player(seed=2)
    random.seed(3)
    names_q = [inj.pick_type(q, "route") for _ in range(2000)]
    assert names.count("Hamstring strain") > names_q.count("Hamstring strain")
    for _ in range(40):
        inj.fade_recurrence(p)
    inj.fade_recurrence(p, offseason=True)
    assert (p.recur or {}).get("hamstring", 0) < 0.15


def test_conditioning_and_fatigue_hit_soft_tissue():
    fit, unfit = _player(), _player()
    fit.cond, unfit.cond = 85, 25
    assert inj.risk(unfit, "route") > inj.risk(fit, "route") * 1.3
    assert inj.risk(unfit, "blocker") < inj.risk(fit, "blocker") * 1.15
    p = _player()
    assert inj.chance(p, "open_field", energy=55) > inj.chance(p, "tackler", energy=100)


def test_staged_recovery_and_specific_penalties():
    p = _player()
    p.injury = {"name": "Hamstring strain", "region": "hamstring", "soft": True, "tier": "moderate",
                "weeks": 1, "total": 3}
    assert inj.stage(p) == "Questionable"
    p.injury["weeks"] = 3
    assert inj.stage(p) == "Out"
    random.seed(1)
    inj.start_return(p, p.injury)
    p.injury = None
    assert inj.stage(p) == "Limited"
    pen = inj.recovery_penalties(p)
    assert set(pen) <= {"speed", "acceleration"} and pen
    assert inj.kickoff_rust(p) > 0 and inj.ease_points(p) > 0
    inj.week_passed(p)
    assert inj.stage(p) == "Returning" and inj.kickoff_rust(p) == 0
    assert sum(inj.recovery_penalties(p).values()) < sum(pen.values())
    inj.week_passed(p)
    assert p.recovery is None and inj.stage(p) == ""


def test_lasting_damage_only_for_some_serious_injuries():
    random.seed(9)
    p = _player("RB")
    lasting = {t: 0 for t in inj.TIERS}
    n = {t: 0 for t in inj.TIERS}
    for _ in range(6000):
        i = inj.roll_injury(p, event="carrier")
        n[i["tier"]] += 1
        lasting[i["tier"]] += i["lasting"]
    assert lasting["knock"] == lasting["minor"] == 0
    assert lasting["moderate"] == 0
    assert 0 < lasting["season"] < n["season"]
    dur = p.attrs["injury_resistance"]
    inj.apply_lasting_damage(p, {"name": "Torn ACL", "region": "knee", "tier": "season", "lasting": True})
    assert p.attrs["injury_resistance"] == dur        # history never lowers durability


def test_event_decides_the_injury():
    p = _player("OT")
    random.seed(5)
    trench = [inj.INJURY_TYPES[inj.pick_type(p, "blocker")][0] for _ in range(3000)]
    w = _player("WR")
    route = [inj.INJURY_TYPES[inj.pick_type(w, "route")][0] for _ in range(3000)]
    assert trench.count("hamstring") < 0.05 * len(trench)
    assert route.count("hamstring") > 0.3 * len(route)
    assert trench.count("knee") + trench.count("ankle") > 0.3 * len(trench)


def test_old_injury_dicts_still_work():
    p = _player()
    p.injury = {"name": "Ankle sprain", "weeks": 2, "season_ending": False}
    assert inj.stage(p) in ("Out", "Rehab")
    assert inj.weekly_progress(p) in (None, "setback", "ahead")
    p.injury = {"name": "Torn ACL", "weeks": 1, "season_ending": True}
    assert inj.weekly_progress(p) == "cleared"
    inj.start_return(p, p.injury)
    assert p.recovery and p.recovery["tier"] == "season"
    assert inj.tier_of("Bruised ribs", 0) == "knock"


def test_front_office_signs_only_when_the_street_is_better():
    import front_office as fo
    from worldgen import new_league
    random.seed(2)
    lg = new_league(user_abbr=None, seed=2)
    while lg.phase != "regular":
        from season import advance
        advance(lg)
    team = next(iter(lg.teams.values()))
    lb = team.depth("LB")[0]
    pool_before = len(lg.free_agents)
    lb.injury = {"name": "Torn ACL", "region": "knee", "tier": "season", "weeks": 30, "total": 30,
                 "season_ending": True}
    # make the street empty of linebackers: the backup plays
    saved = [q for q in lg.free_agents if q.position == "LB"]
    lg.free_agents = [q for q in lg.free_agents if q.position != "LB"]
    fo.injury_cover(lg, team)
    assert lb.injury.get("eval") and len(lg.free_agents) == pool_before - len(saved)
    # a clearly better free agent than the next man up: a contender signs him
    lb.injury.pop("eval")
    star = max(saved, key=lambda q: q.ovr)
    from position_fit import STARTERS
    nxt = [q for q in team.depth("LB") if q.position == "LB"][STARTERS["LB"] - 1:]
    star.attrs = dict(star.attrs)
    for k in star.attrs:
        star.attrs[k] = min(99, star.attrs[k] + 25)
    star.recalc()
    star.injury = None
    lg.free_agents.append(star)
    team.plan = dict(team.plan or {}, mode="Contend")
    lg.salary_cap = team.payroll * 3
    assert star.ovr - nxt[0].ovr_at("LB") >= 10
    fo.injury_cover(lg, team)
    assert star.team == team.abbr

if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok ", name)
            n += 1
    print(f"{n} injury tests passed")
