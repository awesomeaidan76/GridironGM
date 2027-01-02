"""How clubs split the carries: most have a clear lead back, some a workhorse, some a real committee."""
import os
import random
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401
import engine  # noqa: E402
from worldgen import new_league  # noqa: E402


def _shares(change=None):
    random.seed(8)
    lg = new_league(seed=8)
    teams = list(lg.teams.values())
    out = []
    for a, b in zip(teams[::2], teams[1::2]):
        sim = engine.GameSim(a, b)
        for side in (sim.home, sim.away):
            if change:
                side.plan = dict(side.plan, committee=change)
            side._backfield()
            out.append(side.bf["share"])
    return out


def test_lead_backs_lead_and_clubs_differ():
    s = _shares()
    assert 0.70 <= st.mean(s) <= 0.84                     # the plan before fatigue, specialists and injuries
    assert max(s) >= 0.85 and min(s) <= 0.70 and st.pstdev(s) >= 0.05


def test_the_coach_decides_how_much_of_a_committee_it_is():
    assert st.mean(_shares(0.1)) > st.mean(_shares(0.8)) + 0.10


if __name__ == "__main__":
    test_lead_backs_lead_and_clubs_differ()
    test_the_coach_decides_how_much_of_a_committee_it_is()
    print("ok")
