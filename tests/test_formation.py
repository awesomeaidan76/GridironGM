"""The depth chart's formations (formation.py): eleven different men who can play, and every slot is shown.
Run: python -m pytest tests/test_formation.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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
