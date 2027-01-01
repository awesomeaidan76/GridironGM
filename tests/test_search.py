"""The search box's ranking (search.py), on a small made-up league. Run: python -m pytest tests/test_search.py"""
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import search  # noqa: E402


def player(pid, name, pos, rep=50, age=25, college="Ohio State"):
    return NS(id=pid, name=name, position=pos, reputation=rep, age=age, college=college)


def club(abbr, name, coach, roster):
    return NS(abbr=abbr, full_name=name, conference="AFC", division="East", coach=NS(name=coach), roster=roster)


def index():
    buf = club("BUF", "Buffalo Express", "Walt Capers", [player(1, "Chase O'Neal", "WR", 40), player(2, "Cal Reed", "QB")])
    mia = club("MIA", "Miami Herons", "Joe Reed", [player(3, "Chase Lee", "WR", 90), player(4, "Buford Hill", "CB")])
    lg = NS(teams={"BUF": buf, "MIA": mia}, standings={}, user_abbr="BUF",
            free_agents=[player(5, "Miles Free", "RB", 99)], draft_class=[player(6, "Chase Young", "WR", 99)],
            retired=[player(7, "Chase Old", "WR", 99, 40)])
    return search.Index(lg, [("capplan", "Cap Planner", "Finance"), ("roster", "Roster", "Team")],
                        [("save", "Save", "Ctrl+S")], [("Cap space", "Cap space", "Money left."), ("Reed", "Reed", "x")])


def titles(text, **kw):
    return [h["title"] for h in index().find(text, **kw)]


def test_screens_and_clubs_come_first():
    assert titles("cap")[0] == "Cap Planner"
    assert titles("mia")[0] == "Miami Herons"
    assert titles("buf")[0] == "Buffalo Express"


def test_players_by_club_fame_and_status():
    # your own player, then the famous one, a prospect, a retired player
    assert titles("chase") == ["Chase O'Neal", "Chase Lee", "Chase Young", "Chase Old"]


def test_last_name_apostrophe_and_case():
    assert titles("ONEAL") == titles("o'neal") == ["Chase O'Neal"]
    assert "Cal Reed" in titles("reed") and "Joe Reed" in titles("reed")


def test_position_with_club():
    assert titles("wr buf") == ["Chase O'Neal"]
    assert titles("fa rb") == ["Miles Free"]


def test_every_word_must_match_and_blank_finds_nothing():
    assert titles("chase zz") == [] and titles("  ") == []
    assert len(titles("c", limit=2)) == 2


def test_glossary_is_last_unless_named_exactly():
    kinds = [h["kind"] for h in index().find("cap")]
    assert kinds.index("coach") < kinds.index("glossary")
    assert index().find("cap space")[0]["kind"] == "glossary"
