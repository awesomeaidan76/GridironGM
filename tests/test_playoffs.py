"""
The playoffs with today's NFL field: 7 clubs a conference, one bye, higher seeds at home, re-seeded each round.

    python -m pytest tests/test_playoffs.py        (~20 s: one season is played)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest  # noqa: E402

import settings as settings_mod  # noqa: E402
from season import advance, playoff_pairs, playoff_round_name  # noqa: E402
from settings import DEFAULTS, settings  # noqa: E402
from worldgen import new_league  # noqa: E402


def test_seven_clubs_play_as_in_the_nfl(monkeypatch):
    monkeypatch.setattr(settings, "_data", dict(DEFAULTS))
    lg = new_league(user_abbr="DAL", seed=8)
    settings.use_league(lg)
    try:
        while lg.phase != "playoffs":
            advance(lg)
        assert [len(s) for s in lg.playoff_seeds.values()] == [7, 7]
        seed = {a: i + 1 for s in lg.playoff_seeds.values() for i, a in enumerate(s)}
        names, games = [], []
        while lg.phase == "playoffs":
            name, pairs = playoff_round_name(lg), playoff_pairs(lg)
            if not names:
                assert sorted((seed[h], seed[a]) for h, a in pairs) == [(2, 7)] * 2 + [(3, 6)] * 2 + [(4, 5)] * 2
            elif name != "Championship Game":
                assert all(seed[h] < seed[a] for h, a in pairs)
                for conf, alive in lg.playoff_alive.items():      # the best seed left meets the worst
                    left = sorted(seed[a] for a in alive)
                    assert (left[0], left[-1]) in [(seed[h], seed[a]) for h, a in pairs]
            names.append(name)
            games.append(len(pairs))
            advance(lg)
        assert names == ["Wild Card Round", "Divisional Round", "Conference Championship", "Championship Game"]
        assert games == [6, 4, 2, 1]
        results = [t.history[-1]["result"] for t in lg.teams.values()]
        assert {r: results.count(r) for r in set(results)} == {
            "Missed playoffs": 18, "Lost Wild Card": 6, "Lost Divisional": 4, "Lost Conference": 2,
            "Lost Championship": 1, "Champions": 1}
        while lg.phase != "draft":
            advance(lg)
        first = lg.draft_orig[:32]
        assert not set(first[:18]) & set(seed) and first[31] == lg.history[-1]["champion"]
    finally:
        settings.release_league()


@pytest.mark.parametrize("stored, teams, accent", [
    ({"look_version": 2, "playoff_teams": 6, "accent": "crimson"}, 7, "crimson"),      # crimson was chosen after the redesign
    ({"look_version": 2, "playoff_teams": 8}, 8, "sky"),
    ({"look_version": 3, "playoff_teams": 6}, 6, "sky")])
def test_old_settings_files_move_to_seven(stored, teams, accent, monkeypatch, tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(stored))
    monkeypatch.setattr(settings_mod, "SETTINGS_FILE", str(path))
    st = settings_mod.Settings()
    assert (st["playoff_teams"], st["accent"]) == (teams, accent)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
