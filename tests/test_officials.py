"""Officiating crews (officials.py): habits, assignments, records, and what they may not do."""
import os
import pickle
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest                                   # noqa: E402

import engine                                   # noqa: E402
import league                                   # noqa: E402
import officials                                # noqa: E402
import season                                   # noqa: E402
import worldgen                                 # noqa: E402


@pytest.fixture(scope="module")
def saved():
    random.seed(5)
    lg = worldgen.new_league(user_abbr="BUF", seed=5)
    while lg.week < 2:
        season.advance(lg)
    return pickle.dumps(lg)


@pytest.fixture
def lg(saved):
    random.seed(1)
    return pickle.loads(saved)


def test_seventeen_even_out(lg):
    assert len(lg.crews) == officials.CREWS and len({c["id"] for c in lg.crews}) == officials.CREWS
    for k in officials.KINDS:
        now = [c["now"][k] for c in lg.crews]
        assert sum(now) / len(now) == pytest.approx(1.0, abs=0.005)
        assert min(now) >= officials.RANGE[0] - 1e-9 and max(now) <= officials.RANGE[1] + 1e-9


def test_assignments_are_fair(lg):
    games, met = Counter(), Counter()
    for plan, week in zip(lg.crew_plan["weeks"], lg.schedule):
        assert set(plan) == {h for h, _a in week}
        assert len(set(plan.values())) == len(week)                    # nobody works two games in a week
        for h, a in week:
            games[plan[h]] += 1
            met[plan[h], h] += 1
            met[plan[h], a] += 1
    assert max(games.values()) - min(games.values()) <= 1
    assert max(met.values()) <= officials.AGAIN + 1


def test_the_assigned_crew_works_the_game_and_the_record_adds_up(lg):
    for w, games in lg.results.items():
        for g in games:
            assert g.officials["crew"] == lg.crew_plan["weeks"][w][g.home]
    flags = sum(int(t["penalties"]) for w in lg.results.values() for g in w for t in g.team_stats.values())
    rows = [c["log"][lg.year] for c in lg.crews if lg.year in c["log"]]
    assert sum(r["all"] for r in rows) == flags
    assert sum(r["games"] for r in rows) == sum(len(w) for w in lg.results.values())
    assert 0 <= flags - sum(r[k] for r in rows for k in officials.KINDS) <= 0.05 * flags        # the rest: kicks


def test_habits_reach_the_field_and_favour_nobody(lg):
    a, b = lg.teams["SEA"], lg.teams["DAL"]
    crew = dict(ref="A", crew=1, presnap=1.0, holding=1.0, coverage=1.0, rough=1.0)

    def flags(**habits):
        total, side = Counter(), Counter()
        for i in range(50):
            random.seed(i)
            x, y = pickle.loads(pickle.dumps((a, b)))
            g = engine.simulate_game(x, y, officials=dict(crew, **habits), keep_pbp=False)
            total.update(g.flags)
            side.update({t: int(s["penalties"]) for t, s in g.team_stats.items()})
        return total, side
    base, _ = flags()
    for kind in ("holding", "rough"):
        more, _ = flags(**{kind: 1.5})
        less, _ = flags(**{kind: 0.6})
        assert less[kind] < base[kind] < more[kind]


def test_defense_flags(lg):
    even = dict(coverage=1.0, rough=1.0)
    assert officials.defense_flags(even, True, 1.0) == officials.defense_flags(even, False, 1.0) == 1.0
    hard = dict(coverage=1.0, rough=1.5)
    assert officials.defense_flags(hard, False, 1.0) > officials.defense_flags(hard, True, 1.0) > 1.0


def test_pass_interference_at_the_nfls_rate(lg):
    """About one a game, at the spot of the ball, a first down, and never on a drop, a tipped ball or a Hail Mary."""
    clubs, flags, calls = list(lg.teams), Counter(), []
    for i in range(60):
        random.seed(i)
        a, b = pickle.loads(pickle.dumps((lg.teams[clubs[i % 32]], lg.teams[clubs[(i + 7) % 32]])))
        g = engine.simulate_game(a, b)
        text = [p.text if hasattr(p, "text") else str(p) for p in g.plays]
        calls += [t for t in text if "PENALTY: Defensive pass interference" in t]
        flags.update(k for t in text for k in ("Unnecessary roughness", "Face mask") if k in t)
    assert 0.6 <= len(calls) / 60 <= 1.5                                       # NFL 1.03
    assert sum(flags.values()) / 60 < 1.4                                      # NFL 0.90
    for t in calls:
        assert "automatic first down" in t
        assert not any(w in t for w in ("DROPPED", "batted", "Hail Mary", "throws it away"))


def test_no_crew_plays_the_usual_game(lg):
    g = engine.simulate_game(lg.teams["SEA"], lg.teams["DAL"])
    assert g.officials is None and sum(g.flags.values()) > 0


def test_old_save(lg):
    state = lg.__getstate__()
    state.pop("crews")
    state.pop("crew_plan")
    for w in state["results"].values():
        for g in w:
            g.__dict__.pop("officials", None)
            g.__dict__.pop("flags", None)
    old = league.League.__new__(league.League)
    old.__setstate__(state)
    assert old.crews == [] and old.results[0][0].officials is None
    assert officials.preview(old, old.schedule[old.week][0][0]).startswith("Referee ")
    season.advance(old)
    assert all(g.officials for g in old.results[old.week - 1])


def test_what_a_crew_is_known_for_comes_from_its_record(lg):
    c = lg.crews[0]
    c["now"] = dict.fromkeys(officials.KINDS, 1.0)
    for y, row in c["log"].items():
        row["holding"] = int(row["holding"] * 1.6)
        row["rough"] = int(row["rough"] * 0.5)
    text = officials.known_for(lg, c)
    assert "calls a lot of holding" in text and "lets them hit" in text
    c["log"] = {lg.year: {"games": 1, "all": 12, "presnap": 4, "holding": 5, "coverage": 1, "rough": 2}}
    assert officials.known_for(lg, c) == ""                                    # one game says nothing
    c["log"] = {}
    c["since"] = lg.year
    assert officials.known_for(lg, c) == "" and officials.record(lg, c)["games"] == 0


def test_playoff_crews_are_experienced_and_let_more_go(lg):
    picks = [officials.playoff_crew(lg) for _ in range(6)]
    assert len({c["id"] for c in picks}) == 6
    assert all(lg.year - c["since"] >= officials.PLAYOFF_SEASONS for c in picks)
    assert lg.year - officials.playoff_crew(lg, final=True)["since"] >= officials.FINAL_SEASONS
    a, b = officials.game(picks[0]), officials.game(picks[0], playoff=True)
    assert all(b[k] < a[k] for k in officials.KINDS)


def test_referees_come_and_go_without_touching_the_sims_random_numbers(lg):
    random.seed(3)
    before = random.getstate()
    changed = 0
    for _ in range(40):
        news = officials.season_end(lg)
        lg.year += 1
        changed += len(news)
        assert len({c["id"] for c in lg.crews}) == officials.CREWS
        assert all(len(c["log"]) <= officials.MEMORY + 1 for c in lg.crews)
        officials.ensure(lg)
    assert random.getstate() == before
    assert 20 <= changed <= 90                                                 # NFL: one or two a season
