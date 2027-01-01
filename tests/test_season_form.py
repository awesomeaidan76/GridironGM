"""Career years (season_form.py), season-record news (records.py), and what they may not do."""
import copy
import os
import random
import statistics as st
import sys
from collections import Counter

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HOME)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import committee                                 # noqa: E402
import engine                                    # noqa: E402
import records                                   # noqa: E402
import season_form                               # noqa: E402
from worldgen import new_league                  # noqa: E402

LG = new_league(user_abbr="DAL", seed=6)


def men(pos=None):
    return [p for t in LG.teams.values() for p in t.roster if pos in (None, p.position)]


def test_few_have_a_career_year_and_the_average_is_zero():
    random.seed(1)
    rows = [season_form.draw() for _ in range(60000)]
    share = sum(s for _, s in rows) / len(rows)
    assert abs(share - season_form.CAREER_YEAR) < 0.004
    assert abs(st.mean(v for v, _ in rows)) < 0.05
    assert min(v for v, s in rows if s) >= season_form.CAREER_LIFT[0]


def test_stars_have_less_room_to_grow():
    """A career year makes a good player great; it doesn't turn the best player in the league into a cartoon."""
    ranked = sorted(men("WR"), key=lambda p: p.play_grade)
    shares = [season_form.room(p) for p in ranked]
    assert shares == sorted(shares, reverse=True) and shares[0] == 1.0 and shares[-1] < 0.75
    assert all(season_form.room(p) <= season_form.POS_LIFT["QB"] for p in men("QB"))


def test_it_lasts_a_season_and_no_longer():
    random.seed(2)
    p = copy.copy(men("WR")[0])
    p.season_form = None
    a = season_form.points(p, 2030)
    assert all(season_form.points(p, 2030) == a for _ in range(5))
    p.season_form = (2030, 9.0, True)
    assert season_form.career_year(p, 2030) and not season_form.career_year(p, 2031)
    season_form.points(p, 2031)
    assert p.season_form[0] == 2031


def play(change, n, seed=5, a=3, b=9):
    """n games between two clubs, each from the same fresh state (no injuries or fatigue carried over)."""
    random.seed(seed)
    teams = list(LG.teams.values())
    lines = []
    for _ in range(n):
        home, away = copy.deepcopy((teams[a], teams[b]))
        man = change(home)
        lines.append(engine.simulate_game(home, away, season=2026, rules=LG.rules).player_stats.get(man.id, Counter()))
    return lines


def test_a_career_year_shows_on_the_field():
    """The same receiver over the same games: far more yards in his career year."""
    def yards(pts):
        def change(home):
            for p in home.roster:
                p.season_form = (2026, 0.0, False)
            wr = max((p for p in home.roster if p.position == "WR" and not p.injury), key=lambda p: p.ovr)
            wr.season_form = (2026, pts, pts > 0)
            return wr
        return st.mean(x["rec_yds"] for x in play(change, 60))
    assert yards(9.0) > 1.12 * yards(0.0)


def test_a_staff_spares_a_running_quarterback():
    class Sim:
        res = type("R", (), {})()
    qb = men("QB")[0]
    got = []
    for n in (0, 6, 10, 16):
        Sim.res.player_stats = {qb.id: Counter(rush_att=n)}
        got.append(engine.GameSim._qb_spare(Sim, qb))
    assert got[0] == got[1] == 1.0 and got[1] > got[2] > got[3] > 0.2


def fake_league(year=2030, week=14):
    lg = copy.copy(LG)
    lg.year, lg.week, lg.news, lg.season_marks, lg.career_year_news = year, week, [], {}, {}
    lg.schedule = [[] for _ in range(18)]
    lg.retired = []
    return lg


def clear():
    for p in men():
        p.season_stats, p.career = Counter(), {}


def test_season_records_make_the_news_once():
    clear()
    a, b = men("WR")[0], men("WR")[1]
    a.career = {2029: {"team": a.team, "stats": Counter(rec_yds=1700, gp=17)}}
    lg = fake_league()
    b.season_stats = Counter(rec_yds=1500, gp=14)
    records.season_record_news(lg)
    assert len(lg.news) == 1 and "chasing the season record for receiving yards" in str(lg.news[0])
    b.season_stats, lg.season_marks["chased"] = Counter(rec_yds=1700, gp=15), []
    records.season_record_news(lg)
    assert "has tied the season record" in str(lg.news)
    b.season_stats = Counter(rec_yds=1701, gp=16)
    lg.week = 16
    records.season_record_news(lg)
    records.season_record_news(lg)
    told = [str(n) for n in lg.news if "RECORD" in str(n)]
    assert len(told) == 1 and "1,701" in told[0] and "1,700" in told[0] and a.name in told[0]
    # next year his mark is the one to beat
    b.career = {2030: {"team": b.team, "stats": Counter(b.season_stats)}}
    b.season_stats = Counter()
    lg.year, lg.week = 2031, 0
    assert records.season_marks(lg)["rec_yds"][:2] == (1701, b.name)
    clear()


def test_a_first_season_has_no_records_to_break():
    clear()
    men("RB")[0].season_stats = Counter(rush_yds=2500, gp=17)
    lg = fake_league(2026, 17)
    records.season_record_news(lg)
    assert not lg.news
    clear()


def test_the_papers_notice_a_career_year_only_when_the_numbers_are_there():
    clear()
    for i, p in enumerate(men("WR")):
        p.season_stats = Counter(rec_yds=400 + i, gp=9)
        p.season_form = (2030, 0.0, False)
    star, quiet = men("WR")[-1], men("WR")[0]
    star.season_form = quiet.season_form = (2030, 9.0, True)
    lg = fake_league(2030, 9)
    season_form.weekly_news(lg)
    season_form.weekly_news(lg)
    assert len(lg.news) == 1 and star.name in str(lg.news[0])
    clear()


def test_poor_decisions_cost_interceptions():
    """Same arm, same team: the reckless quarterback throws many more."""
    def rate(dm):
        def change(home):
            qb = home.lineup("QB", 1)[0]
            qb.attrs.update(decision_making=dm)
            return qb
        lines = play(change, 90, 7)
        return sum(x["pass_int"] for x in lines) / sum(x["pass_att"] for x in lines)
    low, high = rate(92), rate(55)
    assert high > 1.4 * low, (high, low)


def test_the_committee_wakes_a_dull_league():
    lg = fake_league(2032)
    lg.history = [{"averages": {"ppg": 20.0, "ny_a": 5.5}}] * 3
    lg.qb_injury_history, moves = [], 0
    for s in range(30):
        random.seed(s)
        lg.rules, lg.rule_history = committee.default_rules(), []
        moves += any(k in ("coverage", "holding") and n > 0 for k, n in committee.review(lg))
    assert moves >= 15


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
