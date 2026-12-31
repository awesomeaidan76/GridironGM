"""A new league opens at the talent level leagues settle at, with payrolls under the cap."""
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import new_league                                                 # noqa: E402


def test_new_leagues_open_at_the_settled_level():
    leagues = [new_league(seed=s, user_abbr="DAL") for s in (501, 502, 503, 504)]
    rosters = [[p for t in lg.teams.values() for p in t.roster] for lg in leagues]
    assert 70.0 < statistics.mean(p.ovr for r in rosters for p in r) < 73.0              # settled: 71.2
    assert 50 < statistics.mean(sum(p.ovr >= 90 for p in r) for r in rosters) < 85       # settled: 66
    assert any(p.ovr >= 99 for r in rosters for p in r)
    prime = statistics.mean(p.grade for r in rosters for p in r if 27 <= p.age <= 30)
    young = statistics.mean(p.grade for r in rosters for p in r if p.age <= 23)
    assert prime > young + 8                       # the veterans still around are the good ones
    for lg in leagues:
        assert len(lg.free_agents) >= 250
        for t in lg.teams.values():
            assert sum(p.salary for p in t.roster) <= lg.salary_cap
