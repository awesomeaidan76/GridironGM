"""
The Look Editor's file (look.json) and what the game does with it: the game's own look without the file, the
player's changes when there is one, a damaged file ignored, a saved change followed by a running game, and the
editor itself opening and drawing its preview.

    python -m pytest tests/test_look.py
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "fakeqt"))
sys.path.insert(0, ROOT)

import look  # noqa: E402
import ui_theme  # noqa: E402
from settings import settings  # noqa: E402


def _rules(sheet):
    """Selector -> properties, later rules over earlier ones (enough to compare two sheets)."""
    import re
    out = {}
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", sheet):
        props = dict((k.strip(), " ".join(v.split())) for k, v in
                     (p.split(":", 1) for p in body.split(";") if ":" in p))
        for s in sel.split(","):
            out.setdefault(" ".join(s.split()), {}).update(props)
    return out


def teardown_function(_fn):
    look.use(look.empty())
    for path in (look.LOOK_FILE, look.FIND_FILE):
        if os.path.exists(path):
            os.remove(path)
    look.load()


def test_no_file_is_the_games_own_look():
    assert not os.path.exists(look.LOOK_FILE)
    look.load()
    rules = _rules(ui_theme.stylesheet())
    f = settings["font_size"]
    assert rules["QLabel#h1"]["font-size"] == f"{f + 7}px" and rules["QLabel#h1"]["font-weight"] == "700"
    assert rules["QLabel#sub"]["color"] == ui_theme.DARK["text2"]
    assert rules["QPushButton#primary"]["color"] == "#ffffff"
    assert "#ff2bd6" not in ui_theme.stylesheet()
    assert ui_theme.palette() is ui_theme.DARK
    assert (ui_theme.GAP, ui_theme.PAD, ui_theme.ROW) == (3, 9, 6)


def test_every_style_is_in_the_sheet():
    rules = _rules(ui_theme.stylesheet())
    for key, (selector, name, where, defaults) in look.ROLES.items():
        assert selector in rules, key
        assert name and where, key
        assert defaults["weight"] in look.WEIGHTS, key


def test_changes_reach_the_sheet():
    look.write({"styles": {"sub": {"weight": 700, "size": 2, "italic": True, "font": "display"},
                           "header": {"color": "good"}},
                "colors": {"dark": {"card": "#30343c"}}, "fonts": {"text": "Verdana"},
                "extra": "QLabel#h2 { border-bottom: 1px solid red; }"})
    look.load()
    sheet = ui_theme.stylesheet()
    rules = _rules(sheet)
    f = settings["font_size"]
    sub = rules["QLabel#sub"]
    assert (sub["font-weight"], sub["font-size"], sub["font-style"]) == ("700", f"{f + 2}px", "italic")
    assert "Gridiron Display" in sub["font-family"]
    assert rules["QHeaderView::section"]["color"] == ui_theme.DARK["good"]
    assert ui_theme.T("card") == "#30343c" and ui_theme.DARK["card"] != "#30343c"
    assert rules["*"]["font-family"].startswith("'Verdana'")
    assert rules["QLabel#h2"]["border-bottom"] == "1px solid red"
    settings._data["theme"] = "light"
    try:
        assert ui_theme.T("card") == ui_theme.LIGHT["card"]           # each theme keeps its own colors
    finally:
        settings._data["theme"] = "dark"


def test_damaged_or_strange_files_are_ignored():
    with open(look.LOOK_FILE, "w", encoding="utf-8") as f:
        f.write("{ not json")
    look.load()
    assert look.current() == look.empty()
    data = look.clean({"styles": {"nope": {"weight": 700}, "sub": {"weight": 650, "size": "big", "color": "red;}"}},
                       "colors": {"dark": {"card": "blue", "text": "#123456", "made_up": "#000000"}},
                       "fonts": {"text": "x'; } * { color: red"}, "spacing": {"gap": 500, "pad": "9"}, "extra": 5})
    assert data["styles"] == {} and data["colors"]["dark"] == {"text": "#123456"}
    assert data["fonts"]["text"] == "" and data["spacing"] == {"gap": 30} and data["extra"] == ""


def test_running_game_follows_a_saved_change():
    look.load()
    assert not look.changed()
    look.write({"styles": {"sub": {"weight": 700}}})
    t = time.time() + 5
    os.utime(look.LOOK_FILE, (t, t))
    assert look.changed() and look.style("sub")["weight"] == 700
    assert not look.changed()


def test_show_me_in_the_game():
    assert look.find_target() is None
    with open(look.FIND_FILE, "w", encoding="utf-8") as f:
        json.dump({"style": "sub"}, f)
    assert look.find_target() == "sub"
    assert "QLabel#sub { background: #ff2bd6" in ui_theme.stylesheet()
    old = time.time() - look.FIND_FRESH - 5
    os.utime(look.FIND_FILE, (old, old))                 # the editor stopped asking (closed or crashed)
    assert look.find_target() is None


def test_editor_opens_and_saves():
    import look_editor
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    look_editor._own_look("dark")
    win = look_editor.Editor()
    win.role_list.setCurrentRow(list(look.ROLES).index("bandrole"))
    win.set_style("weight", 400)
    win.set_style("size", 3)
    win.set_style("size", 0)                              # back to the game's own size: not kept
    win.set_color("muted", "#a0a8b8")
    win.set_spacing("gap", 6)
    assert win.data["styles"] == {"bandrole": {"weight": 400}}
    win.do_undo()
    assert "gap" not in win.data["spacing"]
    assert not os.path.exists(look.LOOK_FILE)            # nothing is written before Save
    win.save()
    saved = look.read()
    assert saved["styles"] == {"bandrole": {"weight": 400}} and saved["colors"]["dark"] == {"muted": "#a0a8b8"}
    win.reset_all()
    assert win.data == look.empty() and look.read() == saved
    app.processEvents()


def test_game_restyles_when_the_look_is_saved():
    import ui_main
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    look.load()
    ui_main.check_look(app)
    assert not ui_main.check_look(app)                    # nothing new: nothing done
    look.write({"styles": {"sub": {"weight": 800}}})
    t = time.time() + 5
    os.utime(look.LOOK_FILE, (t, t))
    assert ui_main.check_look(app)
    assert _rules(ui_theme.stylesheet())["QLabel#sub"]["font-weight"] == "800"
    with open(look.FIND_FILE, "w", encoding="utf-8") as f:
        json.dump({"style": "h2"}, f)
    assert ui_main.check_look(app) and look.find_target() == "h2"


def test_nothing_in_the_file_can_stop_the_game():
    """Half-written, wrong types, odd numbers, deleted while the game runs: the game always keeps a working look."""
    import ui_main
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    bodies = ['{"styles": {"sub": {"weight": 7', "", "null", "[1, 2]", '"text"', "\x00\xff",
              '{"styles": [1], "colors": [2], "fonts": "x", "spacing": null, "extra": 5}',
              '{"styles": {"sub": {"size": 1e999, "weight": true, "italic": "yes", "color": ["x"]}}}',
              '{"colors": {"dark": {"card": "#abc", "text": "#12345", "muted": 7}, "light": "x"}}',
              '{"spacing": {"gap": -99, "pad": 1e9, "row": true}}', "[" * 5000 + "]" * 5000]
    for i, body in enumerate(bodies):
        with open(look.LOOK_FILE, "w", encoding="utf-8", errors="ignore") as f:
            f.write(body)
        t = time.time() + 10 + i
        os.utime(look.LOOK_FILE, (t, t))
        ui_main.check_look(app)
        sheet = ui_theme.stylesheet()
        assert "QLabel#h1" in sheet, body
        for key in look.COLORS:
            assert len(ui_theme.T(key)) == 7, (body, key)          # every color stays #rrggbb
        ui_theme.club_tint("#123456")
    assert look.clean({"colors": {"dark": {"card": "#ABC"}}})["colors"]["dark"]["card"] == "#aabbcc"
    os.remove(look.LOOK_FILE)                                        # deleted while the game runs
    ui_main.check_look(app)
    assert look.current() == look.empty()
    with open(look.FIND_FILE, "w", encoding="utf-8") as f:
        f.write('{"style": ["h1"]}')
    assert look.find_target() is None


def test_extra_rules_with_a_mistake_are_never_used():
    """Qt throws away the whole stylesheet over one mistake, so a rule that isn't plainly written is left out."""
    good = ["QLabel#h2 { border-bottom: 1px solid #3a4452; padding-bottom: 2px; }",
            "QWidget#screen > QLabel, QPushButton#ghost:hover { font-family: \"Segoe UI\", Arial; color: rgba(1,2,3,0.5) }",
            "/* note */ QHeaderView::section { font-size: 12px }", ""]
    bad = ["QLabel { color: ", "garbage", "QLabel#h2 { color: red; } }", "/* open", "QLabel { color red }",
           "34 { }", ".-9 { }", ":- { }", "QLabel { color: % }", "QLabel { color: #12 }", "@import x;",
           "QLabel { color: red } QLabel { background: url(x) y) }"]
    for text in good:
        assert look.rules_ok(text), text
    for text in bad:
        assert not look.rules_ok(text), text
        look.use({"extra": text})
        assert look.extra() == "" and text not in ui_theme.stylesheet()
