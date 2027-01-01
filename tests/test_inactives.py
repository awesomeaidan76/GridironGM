"""
Game-day inactives: the CPU's choices, injured players, positional coverage, the
emergency third quarterback, the user's own list, and that an inactive player never
takes the field (substitutions, injury cover, special teams, returns, packages).

  python tests/test_inactives.py        (or: python -m pytest tests/test_inactives.py)

About a minute: the last check plays a whole regular season.
"""
import os
import pickle
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import front_office as fo          # noqa: E402
import packages                    # noqa: E402
import roster_rules as rr          # noqa: E402
from position_fit import STARTERS, RETURN_SLOTS  # noqa: E402
from season import advance         # noqa: E402
from settings import settings      # noqa: E402
from worldgen import new_league    # noqa: E402

LIMIT = settings["roster_size"] - rr.GAMEDAY_INACTIVE


def _league(seed=11, user="DAL"):
    random.seed(seed)
    lg = new_league(user_abbr=user, seed=seed)
    guard = 0
    while lg.phase != "regular" and guard < 40:
        advance(lg)
        guard += 1
    assert lg.phase == "regular", lg.phase
    return lg


def _cpu(lg):
    return [t for t in lg.teams.values() if t.abbr != lg.user_abbr]


def _hurt(p, weeks=3, name="Hamstring strain"):
    p.injury = {"name": name, "weeks": weeks}


def _fill(team):
    """Keep the test roster at the full limit (some generated teams carry one or two fewer)."""
    return len(rr.gameday_roster(team))


# ── CPU selection ─────────────────────────────────────────────────────────────

def test_cpu_dresses_the_limit_and_keeps_every_role():
    lg = _league()
    for t in _cpu(lg):
        got = fo.choose_inactives(lg, t)
        roster = rr.gameday_roster(t)
        out = set(got["ids"])
        dressed = [p for p in roster if p.id not in out and p.id != got["eqb"]]
        assert len(dressed) == got["dressed"]
        assert got["dressed"] <= got["limit"], (t.abbr, got["dressed"], got["limit"])
        if len(roster) - (got["eqb"] is not None) >= LIMIT:
            assert got["dressed"] == got["limit"] == LIMIT, (t.abbr, got["dressed"], got["limit"])
        # starters, the kicker and punter, returners and package starters all dress
        for slot, n in STARTERS.items():
            if slot in RETURN_SLOTS:
                continue
            for p in t.depth(slot)[:n]:
                assert p.id not in out, (t.abbr, slot, p.name, got["reasons"].get(p.id))
        for slot in packages.PACKAGE_ORDER:
            for p in t.depth(slot)[:packages.starters(slot)]:
                assert p.id not in out, (t.abbr, slot, p.name)
        for kind in ("KR", "PR"):
            r = t.returner(kind)
            assert r is None or (r.id not in out and r.id != got["eqb"]), (t.abbr, kind)
        # every inactive has a reason; the emergency quarterback is a quarterback outside the top two
        assert all(pid in got["reasons"] for pid in out)
        if got["eqb"] is not None:
            qbs = [p for p in t.depth("QB") if p.position == "QB"]
            assert got["eqb"] in {p.id for p in qbs[2:]}, t.abbr
        ok, problems, _warn = rr.check_inactives(t, got["ids"], got["eqb"])
        assert ok, (t.abbr, problems)


def test_cpu_keeps_positional_minimums():
    lg = _league(seed=12)
    for t in _cpu(lg):
        got = fo.choose_inactives(lg, t)
        dressed = [p for p in rr.gameday_roster(t) if p.id not in set(got["ids"]) and p.id != got["eqb"]]
        counts = rr.dressed_counts(dressed)
        for grp, need in rr.GAMEDAY_MIN.items():
            have_healthy = sum(1 for p in rr.gameday_roster(t) if not rr.must_sit(p) and rr._in_group(p, grp))
            if grp == "QB":
                have_healthy -= 1 if got["eqb"] is not None else 0
            assert counts.get(grp, 0) >= min(need, have_healthy), (t.abbr, grp, counts.get(grp, 0), have_healthy)


def test_coach_philosophy_changes_close_calls():
    """A head coach who trusts young players dresses more prospects than one who doesn't."""
    lg = _league(seed=13)
    young = {"trust": 0, "none": 0}
    for t in _cpu(lg):
        for key, trust in (("trust", 1.0), ("none", 0.0)):
            t.coach.youth_trust = trust
            got = fo.choose_inactives(lg, t)
            out = set(got["ids"])
            young[key] += sum(1 for p in rr.gameday_roster(t) if p.id not in out and p.age <= 24 and p.pa > p.ca)
    assert young["trust"] > young["none"], young


# ── Injuries ──────────────────────────────────────────────────────────────────

def test_injured_players_fill_inactive_spots_first():
    lg = _league(seed=14)
    t = _cpu(lg)[0]
    n = _fill(t)
    base = fo.choose_inactives(lg, t)
    backups = [p for p in rr.gameday_roster(t) if p.id not in base["ids"] and p.id not in fo._dress_roles(t)
               and p.position not in ("QB", "K", "P")]
    for p in backups[:2]:
        _hurt(p)
    got = fo.choose_inactives(lg, t)
    for p in backups[:2]:
        assert p.id in got["ids"] and got["reasons"][p.id].startswith("Injured"), got["reasons"].get(p.id)
    scratches = [i for i in got["ids"] if got["reasons"][i].startswith("Healthy")]
    base_scratches = [i for i in base["ids"] if base["reasons"][i].startswith("Healthy")]
    assert len(scratches) == max(0, len(base_scratches) - 2), (len(scratches), len(base_scratches))
    # So many hurt that nobody healthy has to sit: fewer than the limit dress
    for p in backups[2:8]:
        _hurt(p, weeks=2)
    got = fo.choose_inactives(lg, t)
    assert not [i for i in got["ids"] if got["reasons"][i].startswith("Healthy")]
    assert got["dressed"] == n - len(got["ids"]) - (got["eqb"] is not None) <= LIMIT
    # A questionable player who plays through it dresses; one who doesn't is inactive
    q = backups[0]
    q.injury = {"name": "Ankle sprain", "weeks": 1, "play": True}
    assert q.id not in fo.choose_inactives(lg, t)["ids"]
    q.injury = {"name": "Ankle sprain", "weeks": 1}
    assert q.id in fo.choose_inactives(lg, t)["ids"]


def test_hurt_starter_is_replaced_and_replacement_dresses():
    lg = _league(seed=15)
    t = _cpu(lg)[1]
    cb1 = t.depth("CB")[0]
    _hurt(cb1, weeks=5)
    got = fo.choose_inactives(lg, t)
    assert cb1.id in got["ids"]
    new_starters = t.depth("CB")[:STARTERS["CB"]]
    assert cb1 not in new_starters and all(p.id not in got["ids"] for p in new_starters)


# ── Rules: eight linemen, emergency quarterback, check_inactives ─────────────

def test_fewer_than_eight_linemen_drops_the_limit():
    lg = _league(seed=16)
    t = _cpu(lg)[2]
    ol = [p for p in rr.gameday_roster(t) if p.position in rr.OL_POSITIONS]
    for p in ol[7:]:
        _hurt(p, weeks=4)
    got = fo.choose_inactives(lg, t)
    dressed = [p for p in rr.gameday_roster(t) if p.id not in set(got["ids"])]
    assert rr.dressed_counts(dressed).get("OL", 0) == 7
    assert got["limit"] == LIMIT - 1 and got["dressed"] <= LIMIT - 1, got
    assert rr.gameday_limit(8) == LIMIT and rr.gameday_limit(7) == LIMIT - 1
    # Dressing everyone breaks the rule and says why; dressing a hurt player too
    ok, problems, _ = rr.check_inactives(t, [p.id for p in ol[7:]])
    assert not ok and any("at most" in x for x in problems), problems
    ok, problems, _ = rr.check_inactives(t, [])
    assert not ok and any("can't play" in x for x in problems), problems


def test_emergency_quarterback_only_when_both_are_out():
    lg = _league(seed=17)
    t = next(t for t in _cpu(lg) if len([p for p in rr.gameday_roster(t) if p.position == "QB"]) >= 3)
    got = fo.choose_inactives(lg, t)
    assert got["eqb"] is not None
    rr.set_inactives(lg, t, got["ids"], got["eqb"])
    eqb = t.get_player(got["eqb"])
    qb1, qb2 = [p for p in t.depth("QB") if p.position == "QB"][:2]
    assert eqb not in t.depth("QB") and eqb not in t.lineup("QB", 2)
    _hurt(qb1, weeks=0, name="Knock")             # hurt during the game: one quarterback left
    assert eqb not in t.depth("QB") and t.depth("QB")[0] is qb2
    _hurt(qb2, weeks=0, name="Knock")
    assert t.depth("QB")[0] is eqb and t.lineup("QB", 2)[0] is eqb
    # He is still inactive everywhere else
    assert eqb not in t.lineup("WR", 6) and t.returner("KR") is not eqb
    rr.clear_inactives(t)
    assert t.emergency_qb is None and not any(p.inactive for p in t.roster)


# ── The user's own list ───────────────────────────────────────────────────────

def test_user_list_is_followed_and_topped_up():
    lg = _league(seed=18)
    t = lg.user_team
    coach = fo.choose_inactives(lg, t)
    kr = t.returner("KR")
    nickel = t.depth("NCB")[0]
    # The user sits his kick returner and nickel back: they sit; the head coach fills the rest
    t.inactive_plan = {"ids": [kr.id, nickel.id], "eqb": coach["eqb"]}
    got = fo.choose_inactives(lg, t, picks=t.inactive_plan["ids"], eqb=t.inactive_plan["eqb"])
    assert kr.id in got["ids"] and nickel.id in got["ids"]
    assert got["reasons"][kr.id] == "Your choice"
    assert got["dressed"] <= got["limit"]
    rr.set_inactives(lg, t, got["ids"], got["eqb"])
    assert t.returner("KR") is not kr and t.returner("PR") is not kr
    assert nickel not in t.depth("NCB") and nickel not in t.lineup("CB", 6)
    for slot in [s for s in STARTERS if s not in RETURN_SLOTS] + packages.PACKAGE_ORDER:
        assert all(not p.inactive for p in t.lineup(slot, 8)), slot
    rr.clear_inactives(t)
    # Too few on the list: the head coach sits the rest and says who
    t.inactive_plan = {"ids": [], "eqb": None}
    got = fo.choose_inactives(lg, t, picks=[], eqb=None)
    assert got["added"] and got["dressed"] <= got["limit"]
    t.inactive_plan = None


def test_game_week_prep_puts_the_list_in_force_and_clears_it():
    lg = _league(seed=19)
    playing = [a for g in lg.schedule[lg.week] for a in g]
    fo.game_week_prep(lg, playing)
    for a in playing:
        t = lg.teams[a]
        out = [p for p in t.roster if p.inactive]
        assert out and len([p for p in rr.gameday_roster(t) if not p.inactive and not rr.must_sit(p)]) <= LIMIT
        assert t.inactive_week is not None
    fo.end_gameday(lg, playing)
    assert not any(p.inactive for t in lg.teams.values() for p in t.roster)


# ── Never on the field, over a whole season ──────────────────────────────────

def test_inactive_players_never_take_the_field():
    lg = _league(seed=20)
    games = checked = eqb_played = 0
    while lg.phase == "regular":
        advance(lg)
        assert not any(p.inactive for t in lg.teams.values() for p in t.roster), "flags must clear after games"
    for g in lg.all_results(include_playoffs=False):
        games += 1
        for abbr in (g.home, g.away):
            eqb = (g.emergency_qb or {}).get(abbr)
            ids = [i for i, _n, _p in g.inactives[abbr]]
            assert len(ids) >= rr.GAMEDAY_INACTIVE - 1, (abbr, len(ids))
            for pid in ids:
                checked += 1
                if pid == eqb:
                    if pid in g.player_stats:
                        eqb_played += 1
                        # only after quarterbacks were hurt in that game
                        assert any(inj[2] == abbr and g.player_meta.get(inj[0], ("", ""))[1] == "QB"
                                   for inj in g.injuries), (abbr, g.summary())
                    continue
                assert pid not in g.player_stats, (abbr, g.summary(), pid)
                assert pid not in g.starters, (abbr, pid)
    assert games >= 200 and checked >= games * 8, (games, checked)
    print(f"  {games} games, {checked} inactive players checked, emergency QB played {eqb_played} times")


# ── Old saves ─────────────────────────────────────────────────────────────────

def test_old_save_loads_and_plays():
    lg = _league(seed=21)
    advance(lg)
    blob = pickle.dumps(lg)
    old = pickle.loads(blob)
    # Strip everything this feature added, as an older save would be
    for t in old.teams.values():
        for k in ("inactive_plan", "emergency_qb", "inactive_week", "inactive_last", "eqb_last"):
            t.__dict__.pop(k, None)
        for p in t.roster:
            p.__dict__.pop("inactive", None)
    for g in old.all_results():
        g.__dict__.pop("inactives", None)
        g.__dict__.pop("emergency_qb", None)
    old = pickle.loads(pickle.dumps(old))
    assert old.all_results()[0].inactives is None
    advance(old)
    assert old.all_results()[-1].inactives


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print(f"ok  {name}")
    print(f"{len(tests)} inactive tests passed")


if __name__ == "__main__":
    main()
