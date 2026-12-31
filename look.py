"""
look.py — the player's own changes to the game's look, kept in look.json beside settings.json.

The Look Editor (look_editor.py, a program of its own, never part of the game window) writes the file; the game
reads it when it starts and again whenever it changes, so a saved change shows in a running game within a second.
Without the file, or with a damaged one, the game looks exactly as it was designed. No Qt here.

The file holds only what differs from the game's own look:
    {"version": 1,
     "styles":  {"sub": {"weight": 700, "size": 1}},       text styles: size (+/- the Font size setting), weight,
                                                             italic, font ("text" or "display"), color
     "colors":  {"dark": {"card": "#262c35"}, "light": {}},  panel and text colors, one set a theme
     "fonts":   {"text": "Segoe UI", "display": ""},         "" is the game's bundled font
     "spacing": {"gap": 4},                                  pixels between and inside panels (needs a restart)
     "extra":   ""}                                          extra stylesheet rules, for anything else
"""
import json
import os
import re
import time

from app_paths import HOME

LOOK_FILE = os.path.join(HOME, "look.json")
FIND_FILE = os.path.join(HOME, "look_find.json")     # the editor's "Show me in the game": one style, outlined
FIND_FRESH = 15                                       # seconds; the editor rewrites it while it is on
VERSION = 1

WEIGHTS = {400: "Regular", 500: "Medium", 600: "Semibold", 700: "Bold", 800: "Extra bold"}

# key: (selector, name in plain words, where the game uses it, defaults)
#   defaults: size = pixels over the Font size setting, weight, font ("text" or "display"), color = a palette key
ROLES = {
    "h1":         ("QLabel#h1", "Page title", "The big title at the top of a page, the main menu's headings",
                   {"size": 7, "weight": 700, "font": "display"}),
    "h2":         ("QLabel#h2", "Section title", "Titles of panels and dialogs, a hover card's player name",
                   {"size": 4, "weight": 700, "font": "display"}),
    "h3":         ("QLabel#h3", "Small title", "Headings inside a panel: a profile's sections, Home's boxes",
                   {"size": 1, "weight": 700, "font": "display"}),
    "bandname":   ("QLabel#bandname", "Name in a page header",
                   "The player's or club's name in the colored band at the top of a profile or club page",
                   {"size": 9, "weight": 800, "font": "display"}),
    "bandrole":   ("QLabel#bandrole", "Line under that name",
                   "Position, age, height and weight under a player's name; the systems under a club's name",
                   {"size": 0, "weight": 700}),
    "bandnote":   ("QLabel#bandnote", "Small line in a page header",
                   "College, hometown and draft line in a profile header; notes under the header's numbers",
                   {"size": -1, "weight": 400, "color": "text2"}),
    "bandcap":    ("QLabel#bandcap", "Header number's label", "The small words over the numbers on a header's right",
                   {"size": -1, "weight": 700, "color": "text2"}),
    "bandvalue":  ("QLabel#bandvalue", "Header number", "The big numbers on a header's right; Home's last result",
                   {"size": 7, "weight": 800, "font": "display"}),
    "sub":        ("QLabel#sub", "Second line", "A plain line under a title or name: notes, explanations, card lines",
                   {"size": 0, "weight": 400, "color": "text2"}),
    "muted":      ("QLabel#muted", "Quiet note", "Small grey notes: dates, hints, what a number means",
                   {"size": -1, "weight": 400, "color": "muted"}),
    "caps":       ("QLabel#caps", "Small label", "Small grey labels over a value, on cards and tiles",
                   {"size": -2, "weight": 700, "color": "muted"}),
    "strong":     ("QLabel#strong", "Bold line", "Names and lines the game makes stand out in lists and cards",
                   {"size": 0, "weight": 700}),
    "bigvalue":   ("QLabel#bigvalue", "Tile number", "The big number in a stat tile", {"size": 8, "weight": 800,
                                                                                         "font": "display"}),
    "chip":       ("QLabel#chip", "Tag", "Small boxed tags such as a trait or a status", {"size": -2, "weight": 600,
                                                                                         "color": "text2"}),
    "story":      ("QLabel#story", "Story headline", "News headlines on the main menu", {"size": 1, "weight": 700}),
    "kind":       ("QLabel#kind", "Story kind", "The small line over a headline or inbox item ('Trade · Week 4')",
                   {"size": -1, "weight": 700}),
    "matchscore": ("QLabel#matchscore", "Game score", "The score in the live game and the box score",
                   {"size": 22, "weight": 800, "font": "display"}),
    "matchresult": ("QLabel#matchresult", "Final result", "The big result line at the end of a live game",
                    {"size": 10, "weight": 800, "font": "display"}),
    "spotname":   ("QLabel#spotname", "Depth chart name", "A starter's name on the depth chart field",
                   {"size": 0, "weight": 700}),
    "spotpos":    ("QLabel#spotpos", "Depth chart position", "The position over a starter's name on the field",
                   {"size": -3, "weight": 700, "color": "muted"}),
    "spotbkname": ("QLabel#spotbkname", "Depth chart backup", "Backups listed under a starter on the field",
                   {"size": -2, "weight": 400, "color": "text2"}),
    "header":     ("QHeaderView::section", "Table column title", "The titles over every table's columns",
                   {"size": -2, "weight": 700, "color": "muted"}),
    "tab":        ("QTabBar::tab", "Tab", "Tabs along the top of a page (Overview, Ratings, Stats...)",
                   {"size": 0, "weight": 600, "color": "muted"}),
    "nav":        ("QPushButton#nav", "Side menu item", "Screens in the menu on the left", {"size": 0, "weight": 400,
                                                                                            "color": "text2"}),
    "navhead":    ("QPushButton#navhead", "Side menu heading", "Group names in the menu on the left",
                   {"size": 0, "weight": 700, "font": "display"}),
    "button":     ("QPushButton", "Button", "Every ordinary button", {"size": 0, "weight": 400, "color": "text"}),
    "primary":    ("QPushButton#primary", "Main button", "The colored button for the main choice on a page",
                   {"size": 0, "weight": 700, "color": "#ffffff"}),
    "go":         ("QPushButton#go", "Play button", "The green Continue / Play button", {"size": 1, "weight": 700,
                                                                                         "font": "display",
                                                                                         "color": "#ffffff"}),
}

# Palette keys the editor offers, in plain words
COLORS = {
    "bg0": "Window floor (behind the panels)", "bg1": "Top bar and side menu", "bg2": "Raised boxes and buttons",
    "card": "Panels and tables", "card_alt": "Every other table row", "header": "Table column titles' row",
    "hover": "Under the mouse", "border": "Lines and edges", "border_soft": "Thin lines between rows",
    "text": "Main text", "text2": "Second lines", "muted": "Quiet notes and labels",
    "good": "Good news", "warn": "Warning", "bad": "Bad news", "info": "Information", "input": "Text boxes",
    "chip": "Tags", "go": "Play button", "go_hover": "Play button under the mouse",
}

# key: (default, low, high, plain words). Read when the game starts, so a change needs a restart.
SPACING = {
    "page_x": (8, 0, 40, "Space at a page's left and right edges"),
    "page_y": (6, 0, 40, "Space at a page's top and bottom"),
    "row": (6, 0, 30, "Space between rows of controls"),
    "gap": (3, 0, 30, "Space between panels"),
    "pad": (9, 0, 30, "Space inside a panel, around its contents"),
}

_data = {}
_stamp = None
version = 0          # goes up each time the look changes, for anything that keeps a copy


def empty():
    return {"version": VERSION, "styles": {}, "colors": {"dark": {}, "light": {}}, "fonts": {"text": "", "display": ""},
            "spacing": {}, "extra": ""}


def _color(v):
    """A color as #rrggbb (what every part of the game can read), or None."""
    if not isinstance(v, str) or not v.startswith("#") or len(v) not in (4, 7):
        return None
    if len(v) == 4:
        v = "#" + "".join(ch * 2 for ch in v[1:])
    try:
        int(v[1:], 16)
    except ValueError:
        return None
    return v.lower()


def _dict(v):
    return v if isinstance(v, dict) else {}


_COMPOUND = r"(?:(?:[A-Za-z_][\w-]*|\*)(?:#-?[A-Za-z_][\w-]*|\.-?[A-Za-z_][\w-]*|::?[A-Za-z][A-Za-z-]*)*|(?:#-?[A-Za-z_][\w-]*|\.-?[A-Za-z_][\w-]*|::?[A-Za-z][A-Za-z-]*)+)"
_SELECTOR = re.compile(rf"\s*{_COMPOUND}(?:\s*>\s*{_COMPOUND}|\s+{_COMPOUND})*\s*")
_ATOM = r"(?:-?\d*\.?\d+(?:[a-z]+|%)?|-?[A-Za-z_][\w-]*|#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})|\"[\w .,/:-]*\"|'[\w .,/:-]*')"
_TOKEN = rf"(?:{_ATOM}|[a-z-]+\(\s*(?:{_ATOM}|[\w./:-]+)(?:\s*,\s*{_ATOM})*\s*\))"
_DECL = re.compile(rf"\s*[a-z][a-z-]*\s*:\s*{_TOKEN}(?:\s*,\s*{_TOKEN}|\s+{_TOKEN})*\s*")


def rules_ok(text):
    """True when extra stylesheet rules are written plainly: `QLabel#h2, QPushButton:hover { name: value; ... }`.
    Qt drops the WHOLE stylesheet over one mistake, so the game never uses rules that fail this check (the editor
    says so). Strict on purpose: anything unusual is refused rather than risked."""
    if not isinstance(text, str):
        return False
    if text.count("/*") != text.count("*/"):
        return False
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    rules = re.findall(r"([^{}]*)\{([^{}]*)\}", text)
    if re.sub(r"[^{}]*\{[^{}]*\}", "", text).strip():
        return False
    for selectors, body in rules:
        if not all(_SELECTOR.fullmatch(sel) for sel in selectors.split(",")):
            return False
        if not all(_DECL.fullmatch(decl) for decl in body.split(";") if decl.strip()):
            return False
    return True


def clean(raw):
    """Keep only what the game understands, so a hand-edited or damaged file can never break the game."""
    out = empty()
    if not isinstance(raw, dict):
        return out
    for key, st in _dict(raw.get("styles")).items():
        if key not in ROLES or not isinstance(st, dict):
            continue
        good = {}
        if isinstance(st.get("size"), (int, float)) and not isinstance(st.get("size"), bool) \
                and st["size"] == st["size"] and abs(st["size"]) < 1000:
            good["size"] = max(-6, min(30, int(st["size"])))
        if not isinstance(st.get("weight"), bool) and st.get("weight") in WEIGHTS:
            good["weight"] = st["weight"]
        if isinstance(st.get("italic"), bool):
            good["italic"] = st["italic"]
        if st.get("font") in ("text", "display"):
            good["font"] = st["font"]
        c = st.get("color")
        if isinstance(c, str) and c in COLORS:
            good["color"] = c
        elif _color(c):
            good["color"] = _color(c)
        if good:
            out["styles"][key] = good
    for theme in ("dark", "light"):
        for k, v in _dict(_dict(raw.get("colors")).get(theme)).items():
            if k in COLORS and _color(v):
                out["colors"][theme][k] = _color(v)
    for k in ("text", "display"):
        v = _dict(raw.get("fonts")).get(k)
        if isinstance(v, str) and len(v) < 80 and not any(ch in v for ch in "'\";{}\\\n"):
            out["fonts"][k] = v.strip()
    for k, v in _dict(raw.get("spacing")).items():
        if k in SPACING and isinstance(v, int) and not isinstance(v, bool):
            low, high = SPACING[k][1:3]
            out["spacing"][k] = max(low, min(high, v))
    if isinstance(raw.get("extra"), str):
        out["extra"] = raw["extra"][:20000]
    return out


def read(path=None):
    """The look in a file; the game's own look when there is none or it can't be read, whatever is in it."""
    try:
        with open(path or LOOK_FILE, "r", encoding="utf-8") as f:
            return clean(json.load(f))
    except Exception:                    # missing, half-written, not JSON, too deep, not text...
        return empty()


def write(data, path=None):
    path = path or LOOK_FILE
    data = clean(data)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def _mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def load():
    """Read look.json now (the game calls this once at the start)."""
    global _data, _stamp, version
    _stamp = _mtime(LOOK_FILE)
    _data = read()
    version += 1


def use(data):
    """Look with this data instead of the file's (the editor's preview, and tests)."""
    global _data, version
    _data = clean(data)
    version += 1


def changed():
    """True (and the new look read) when look.json was saved since the last read."""
    if _mtime(LOOK_FILE) == _stamp:
        return False
    load()
    return True


def current():
    return _data or empty()


def style(key):
    """A text style with the player's changes over the game's own."""
    return {"font": "text", "italic": False, "color": "", **ROLES[key][3], **current()["styles"].get(key, {})}


def colors(theme):
    return current()["colors"].get(theme, {})


def font(kind):
    return current()["fonts"].get(kind, "")


def spacing(key):
    return current()["spacing"].get(key, SPACING[key][0])


def extra():
    """Extra stylesheet rules, only when written correctly (one mistake would undo the game's whole look)."""
    text = current()["extra"]
    return text if rules_ok(text) else ""


def find_target():
    """The style the editor asks the game to outline, while the editor keeps asking."""
    stamp = _mtime(FIND_FILE)
    if stamp is None or time.time() - stamp > FIND_FRESH:
        return None
    try:
        with open(FIND_FILE, "r", encoding="utf-8") as f:
            key = json.load(f).get("style")
    except Exception:
        return None
    return key if isinstance(key, str) and key in ROLES else None


load()
