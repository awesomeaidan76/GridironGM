"""A new league opens at the talent level leagues settle at, with payrolls under the cap."""
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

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
            assert 0.72 * lg.salary_cap <= t.payroll <= lg.salary_cap      # no club opens with a mountain of room


def test_a_seed_gives_the_same_schedule_every_time_the_game_starts():
    """Python shuffles its sets differently on every start; nothing in the sim may depend on that."""
    import subprocess
    code = ("import random, sys; sys.path.insert(0, sys.argv[1]); import app_paths; from worldgen import new_league; "
            "print(new_league(user_abbr='DAL', seed=5).schedule, random.random())")
    home = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    runs = {subprocess.run([sys.executable, "-c", code, home], env=dict(os.environ, PYTHONHASHSEED=h),
                           capture_output=True, text=True, check=True).stdout for h in ("1", "2")}
    assert len(runs) == 1


def test_new_leagues_open_with_new_and_long_serving_coaches_and_gms():
    """Stays as in the NFL (coaches about 4 seasons, GMs about 5), with ages and records to match."""
    leagues = [new_league(seed=s) for s in range(601, 607)]
    coaches = [t.coach for lg in leagues for t in lg.teams.values()]
    clubs = [(lg, t.gm) for lg in leagues for t in lg.teams.values()]
    for name, stays, low, high in (("coaches", [c.team_seasons for c in coaches], 3.2, 4.9),
                                   ("GMs", [g.seasons for _lg, g in clubs], 4.0, 6.0)):
        assert low < statistics.mean(stays) < high, name
        assert 0.05 < sum(s >= 10 for s in stays) / len(stays) < 0.30, name
        assert sum(s <= 1 for s in stays) / len(stays) > 0.12, name
    for c in coaches:
        assert c.seasons >= c.team_seasons and c.career_wins + c.career_losses == c.seasons * 17
        assert c.age - c.seasons >= 34 and c.age < 68
    for lg, g in clubs:
        assert g.hired == lg.year - g.seasons and g.club_wins + g.club_losses == g.seasons * 17
        assert g.wins >= g.club_wins and g.age - g.career_seasons >= 34 and g.age < 70
    long = [c.win_pct for c in coaches if c.team_seasons >= 8]
    assert statistics.mean(long) > statistics.mean(c.win_pct for c in coaches if c.team_seasons <= 2) + 0.03


def test_one_bad_first_season_does_not_stand_for_three():
    import front_office as fo
    from team import Team
    t = Team.__new__(Team)
    bad = {"w": 3, "l": 14, "t": 0, "exit": -1}
    t.history = [bad]
    assert 0.38 < fo._judged_pct(t) < 0.41
    t.history = [bad] * 3
    assert abs(fo._judged_pct(t) - 3 / 17) < 1e-9
