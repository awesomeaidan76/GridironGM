"""
The main menu's summary of a save: complete in every phase, kept next to the save, and without any
effect on the league.

    python -m pytest tests/test_menu_summary.py        (~20 s: plays part of a season)
"""
import json
import os
import pickle
import random
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import menu_summary  # noqa: E402
import save_manager  # noqa: E402
import season  # noqa: E402
from worldgen import new_league  # noqa: E402


@pytest.fixture(scope="module")
def league():
    random.seed(4)
    lg = new_league("Test League")
    lg.user_abbr = "NOL"
    lg.user_team.tactics = season.default_tactics()
    return lg


@pytest.fixture
def saves(tmp_path, monkeypatch):
    for name, folder in (("SAVE_DIR", "s"), ("AUTO_DIR", "s/a"), ("EXPORT_DIR", "s/e")):
        monkeypatch.setattr(save_manager, name, str(tmp_path / folder))
    return tmp_path


def check(d):
    json.dumps(d)
    assert len(d["leaders"]["rows"]) >= 6 and d["club_leaders"]["rows"] and len(d["table"]) == 4
    assert d["star"]["name"] and d["next_step"]
    for h in d["headlines"]:
        assert h["title"] and (h["team"] is None or h["team"] in d["teams"])


def test_new_league_then_a_few_weeks(league):
    d = menu_summary.build(league)
    check(d)
    assert d["leaders"]["title"] == "best players"            # nobody has played yet
    while league.phase != "regular":
        season.advance(league)
    d = menu_summary.build(league)
    check(d)
    assert d["next"]["week"] == 1 and all(g["home_score"] is None for g in d["scores"]["games"])
    for _ in range(3):
        season.advance(league)
    d = menu_summary.build(league)
    check(d)
    assert d["scores"]["title"] == "Week 3 results" and d["leaders"]["title"] == "leaders"
    assert "NOL" in (d["scores"]["games"][0]["home"], d["scores"]["games"][0]["away"]) or \
        all("NOL" not in (g["home"], g["away"]) for g in league.results[2])
    assert len(d["headlines"]) == menu_summary.HEADLINES


def test_saving_does_not_change_the_league_or_its_luck(league, saves):
    before, state = pickle.dumps(league.standings), random.getstate()
    path = save_manager.save(league, "one")
    assert random.getstate() == state and pickle.dumps(league.standings) == before
    assert save_manager.summary(path)["club"]["abbr"] == "NOL"
    assert save_manager.read_meta(path)["team"] == league.user_team.full_name


def test_missing_damaged_and_replaced_files(league, saves):
    path = save_manager.save(league, "one")
    note = menu_summary.path_for(path)
    with open(note, "w") as f:
        f.write("{broken")
    assert save_manager.summary(path) is None
    assert save_manager.summary(path, build=True)["club"]["abbr"] == "NOL"
    with open(path, "ab") as f:                               # another file copied over the save
        f.write(b"x")
    assert save_manager.summary(path) is None
    with open(path, "wb") as f:
        f.write(b"not a save")
    assert save_manager.summary(path, build=True) is None
    save_manager.delete(path)
    assert save_manager.careers() == []


def test_a_summary_problem_never_stops_a_save(league, saves, monkeypatch):
    monkeypatch.setattr(menu_summary, "build", lambda lg: 1 / 0)
    assert save_manager.load(save_manager.save(league, "one")).user_abbr == "NOL"


def test_autosaves_rotate_with_their_summaries_and_careers_are_grouped(league, saves, monkeypatch):
    stamps = iter(range(100))

    class Clock:
        @staticmethod
        def now():
            n = next(stamps)
            return type("T", (), {"strftime": staticmethod(lambda fmt: f"2026_{n:03}")})
    monkeypatch.setattr(save_manager, "datetime", Clock)
    for _ in range(4):
        save_manager.autosave(league, keep=2)
    files = os.listdir(save_manager.AUTO_DIR)
    assert len(files) == 4 and sum(f.endswith(".gsav.json") for f in files) == 2
    assert len(save_manager.careers()) == 1                   # one career, however many saves


@pytest.mark.parametrize("category,text,title,detail", [
    ("Performance", "Isaac Morris threw for 433 yards and 4 TD (BAL vs PIT, BAL 37 @ PIT 30 (OT))",
     "Isaac Morris threw for 433 yards and 4 TD", "BAL 37 @ PIT 30 (OT)"),
    ("Awards", "Defensive Player of the Week (week 6): Al Day (S, BAL) — 8 tkl, 2 INT",
     "Al Day (S, BAL) is Defensive Player of the Week", "8 tkl, 2 INT"),
    ("Trade", "TRADE: BOS send RB Al Day to CLE for 2027 Round 5 pick. The Minutemen cash in.",
     "BOS send RB Al Day to CLE", "For 2027 Round 5 pick"),
    ("Injury", "Chad Holland (RB, NOL): torn triceps (season-ending), out for the season",
     "Chad Holland: torn triceps (season-ending)", "RB, NOL, out for the season"),
    ("League", "The 2026 season is underway.", "The 2026 season is underway", ""),
])
def test_headlines(category, text, title, detail):
    assert menu_summary.headline(category, text) == (title, detail)


def test_people_in_the_summary_can_be_drawn(league):
    d = menu_summary.build(league)
    for p in d["club_leaders"]["rows"] + d["leaders"]["rows"]:
        assert p["who"]["name"] == p["name"] and p["who"]["id"]
    man = league.user_team.roster[0]
    assert menu_summary._subject(league, f"{man.name} signs a new deal", "NOL")["id"] == man.id
    assert menu_summary._subject(league, "Quiet week across the league", "NOL") is None


def test_careers_come_over_from_an_older_game_folder(tmp_path):
    old, new = tmp_path / "game", tmp_path / "game" / "dist" / "Gridiron GM"
    (old / "saves" / "autosaves").mkdir(parents=True)
    (old / "graphics").mkdir()
    (new / "saves").mkdir(parents=True)
    (old / "main.py").write_text("")
    assert save_manager.older_game(str(new)) is None and save_manager.bring_over(str(old), str(new)) is None
    for name in ("saves/a.gsav", "saves/b.gsav", "saves/autosaves/c.gsav", "graphics/x.png"):
        (old / name).write_text("old")
    (new / "saves" / "b.gsav").write_text("new")
    assert save_manager.older_game(str(new)) == str(old)
    assert save_manager.bring_over(str(old / "saves"), str(new)) == 2
    assert (new / "saves" / "b.gsav").read_text() == "new"              # nothing here is replaced
    assert (new / "saves" / "autosaves" / "c.gsav").read_text() == "old" and (new / "graphics" / "x.png").exists()
    assert (old / "saves" / "a.gsav").exists()
