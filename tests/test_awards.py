"""The MVP race: a quarterback wins it unless someone else has clearly the better season."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401
import awards  # noqa: E402
from worldgen import new_league  # noqa: E402


def _race(qb, wr):
    """MVP of a league of ordinary seasons where one quarterback and one receiver stand out this much."""
    random.seed(3)
    lg = new_league(seed=3)
    star = {}
    for t in lg.teams.values():
        for pos, n, yds, sd in (("QB", 1, "pass_yds", 500), ("WR", 3, "rec_yds", 250)):
            for p in sorted(t.players_at(pos), key=lambda p: -p.ca)[:n]:
                s = p.season_stats
                s["gp"] = s["gs"] = 17
                s[yds] = int(random.gauss(3600 if pos == "QB" else 700, sd))
                star.setdefault(pos, p)
    star["QB"].season_stats["pass_yds"] = qb
    star["WR"].season_stats["rec_yds"] = wr
    return awards.compute(lg)["MVP"]


def test_great_quarterback_beats_great_receiver():
    assert _race(4900, 1400)["pos"] == "QB"


def test_historic_receiver_can_still_win():
    assert _race(4000, 2400)["pos"] == "WR"


if __name__ == "__main__":
    test_great_quarterback_beats_great_receiver()
    test_historic_receiver_can_still_win()
    print("ok")
