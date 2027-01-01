"""The depth chart's formations (formation.py): eleven different men who can play, and every slot is shown.
Run: python -m pytest tests/test_formation.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import formation  # noqa: E402
from position_fit import DEPTH_SLOTS  # noqa: E402
from worldgen import new_league  # noqa: E402


def make_league():
    return new_league(user_abbr="DAL", seed=4)


def test_every_slot_is_in_a_formation():
    for slot in DEPTH_SLOTS:
        unit, name = formation.where(slot)
        assert any(m[0] == slot for f in formation.FORMATIONS[unit] if f[0] == name for m in f[2])


def test_eleven_different_healthy_men():
    lg = make_league()
    for team in lg.teams.values():
        for slot in ("QB", "CB", "WR"):
            team.depth(slot)[0].injury = {"name": "Ankle sprain", "weeks": 3}
        for unit in ("off", "def"):
            for name, _what, men in formation.formations(team, unit):
                got = formation.lineup(team, men)
                assert len(men) == 11, name
                assert None not in got and len({p.id for p in got}) == 11, (team.abbr, name)
                assert not any(p.sidelined for p in got), (team.abbr, name)


def test_a_package_list_set_by_hand_picks_first():
    lg = make_league()
    team = next(iter(lg.teams.values()))
    men = formation.FORMATIONS["off"][0][2]
    slot = next(i for i, m in enumerate(men) if m[0] == "SLOT")
    best = team.depth("WR")[0]
    assert formation.lineup(team, men)[slot] is not best
    team.depth_overrides["SLOT"] = [best.id]
    assert formation.lineup(team, men)[slot] is best


def test_backups_are_healthy_men_off_the_field():
    lg = make_league()
    for team in list(lg.teams.values())[:6]:
        team.depth("WR")[3].injury = {"name": "Ankle sprain", "weeks": 3}
        for unit in ("off", "def", "st"):
            for name, _what, men in formation.formations(team, unit):
                got = formation.lineup(team, men)
                behind = formation.backups(team, men, got)
                assert len(behind) == len(men)
                flat = [p.id for b in behind for p in b]
                assert len(flat) == len(set(flat)), (team.abbr, name)
                assert not set(flat) & {p.id for p in got if p is not None}, (team.abbr, name)
                assert all(len(b) <= 2 and not p.sidelined for b in behind for p in b), (team.abbr, name)
        men = formation.FORMATIONS["off"][0][2]
        got = formation.lineup(team, men)
        qb = next(i for i, m in enumerate(men) if m[0] == "QB")
        assert formation.backups(team, men, got)[qb][:1] == team.depth("QB")[1:2]


def test_returners_shown_in_the_order_the_club_uses_them():
    lg = make_league()
    for team in list(lg.teams.values())[:8]:
        for slot in ("KR", "PR"):
            assert formation.return_order(team, slot)[0] is team.returner(slot)
    order = formation.return_order(team, "KR")
    team.depth_overrides["KR"] = [order[4].id]
    assert formation.return_order(team, "KR")[0] is order[4] is team.returner("KR")


def test_offense_lines_up_legally():
    """Nobody past the line of scrimmage, seven men on it, the five linemen covered by a receiver at each end."""
    for name, _what, men in formation.FORMATIONS["off"]:
        assert min(y for _s, _l, _x, y in men) == formation.ON
        on = [m for m in men if m[3] == formation.ON]
        assert len(on) == 7 and set(formation.LINE) <= set(on), name
        across = sorted(m[2] for m in on)
        ends = [m[0] for m in on if m[2] in (across[0], across[-1])]
        assert all(slot in ("WR", "TE") for slot in ends), name          # the ends are the eligible men


def test_groups_and_notes():
    """Each group's average, and what a coach would point at: the injured, a better backup."""
    lg = make_league()
    team = next(iter(lg.teams.values()))
    men = formation.FORMATIONS["off"][0][2]
    te = team.depth("TE")
    te[2].injury = {"name": "Ankle sprain", "weeks": 3}
    team.depth_overrides["TE"] = [te[1].id, te[0].id]
    got = formation.lineup(team, men)
    groups = dict(formation.group_ratings("off", men, got))
    assert list(groups) == [g for g, _s in formation.GROUPS["off"]]
    assert groups["Quarterback"] == next(p for m, p in zip(men, got) if m[0] == "QB").ovr
    notes = formation.notes(team, "off", men, got, formation.backups(team, men, got))
    assert any(kind == "hurt" and what == "3w, ankle sprain" for kind, _who, what in notes)
    better = te[0].ovr_at("TE") >= te[1].ovr_at("TE") + 2
    assert any(kind == "better" and what.endswith("at TE") for kind, _who, what in notes) == better
    for unit in ("off", "def", "st"):
        slots = {m[0] for f in formation.FORMATIONS[unit] for m in f[2]}
        assert slots == {s for _g, group in formation.GROUPS[unit] for s in group}
