"""
ui_theme.py — colors, fonts, spacing and the application stylesheet.

Every screen draws from the tables here, so a change made once applies everywhere.
Text colors must stay at 4.5:1 or better against the panels (tests/test_theme.py).
"""
import os

from settings import settings

# Accents: (text and lines on dark, text and lines on light, button fill under white text)
ACCENTS = {
    "sky": ("#7fb2f5", "#1d5fc4", "#3568b3"),
    "emerald": ("#63cf9d", "#0f7a4b", "#237850"),
    "crimson": ("#f09a92", "#bf2f36", "#b23a42"),
    "royal": ("#94a9fa", "#3a4fc9", "#4a5cc0"),
    "amber": ("#e8be5c", "#8f5a00", "#8f6212"),
    "violet": ("#bfa3e6", "#7043b8", "#7650ad"),
    "teal": ("#66cbc4", "#0b7470", "#1b7672"),
}

# Soft slate, never black: panels sit edge to edge on a slightly darker floor
DARK = {
    "bg0": "#14181e", "bg1": "#1c2129", "bg2": "#2a313c", "card": "#222831",
    "card_alt": "#252c36", "hover": "#323b48", "border": "#3a4452",
    "border_soft": "#2f3844", "text": "#e4e8ee", "text2": "#bcc5d1",
    "muted": "#98a4b4", "good": "#6fd3a3", "warn": "#e8be5c", "bad": "#f09a92",
    "info": "#8fbdf7", "gold": "#e8be5c", "input": "#1a2028", "header": "#1f252e",
    "chip": "#2a313c", "go": "#2a8257", "go_hover": "#237850", "ink": "#12161c",
    "turf": "#2f6b4c", "turf_alt": "#2b6346", "turf_dark": "#214d38",
}
LIGHT = {
    "bg0": "#dfe5ec", "bg1": "#f7f9fb", "bg2": "#eef2f7", "card": "#ffffff",
    "card_alt": "#f7f9fc", "hover": "#e3eaf3", "border": "#c6d0dc",
    "border_soft": "#e2e8f0", "text": "#18212e", "text2": "#45566c",
    "muted": "#536177", "good": "#0c6e43", "warn": "#855300", "bad": "#b52a31",
    "info": "#1d5fc4", "gold": "#855300", "input": "#ffffff", "header": "#f1f4f8",
    "chip": "#eef2f7", "go": "#237850", "go_hover": "#1d6844", "ink": "#ffffff",
    "turf": "#2f6b4c", "turf_alt": "#2b6346", "turf_dark": "#214d38",
}

# Spacing, in pixels: around a page, between rows of controls, between panels, inside a panel
PAGE = (8, 6, 8, 6)
ROW = 6
GAP = 3
PAD = 9

# Ratings from 1 to 99, by the owner's choice, on the tiers' lines: 90 blue (Elite), 84 aqua (Pro Bowl), 76 green
# (Starter), 65 lime (Rotation and Backup), below that red (Fringe)
RATING_FLOORS = (90, 84, 76, 65, 0)
RATING_BANDS = {
    "dark": list(zip(RATING_FLOORS, ("#62abff", "#4fdcc8", "#4fbf6b", "#c3e05f", "#f2867d"))),
    "light": list(zip(RATING_FLOORS, ("#1d5fc4", "#00767c", "#1c7a2c", "#5d7000", "#b52a31")))}
# A 99 overall or potential is not one color but a rainbow badge, soft enough to read the number on
RAINBOW = "rainbow"
RAINBOW_COLORS = {"dark": ("#ff9fb0", "#ffc48a", "#f3ea8c", "#98eab2", "#8fd6ff", "#c9b1ff"),
                  "light": ("#c02648", "#a84a00", "#7a6200", "#1c7a3c", "#1f66c0", "#7a3fc4")}
# Levels from 0 to 100 that are not ratings (coaches, facilities, the owner)
SCALE_BANDS = {
    "dark": [(90, "#6cc4ee"), (75, "#63cf9d"), (60, "#b5d56a"), (45, "#e8be5c"), (0, "#ec9088")],
    "light": [(90, "#0369a1"), (75, "#047857"), (60, "#4d7c0f"), (45, "#b45309"), (0, "#b91c1c")]}

# Blue to orange instead of green to red, for players who can't tell green from red. The steps also
# differ in brightness, so they can be told apart without any color.
SAFE = {"dark": {"good": "#74bdf5", "warn": "#ecd77a", "bad": "#ee9152", "gold": "#ecd77a"},
        "light": {"good": "#0b5fa5", "warn": "#765900", "bad": "#8a2f00", "gold": "#765900"}}
SAFE_BANDS = {"dark": [(90, "#5cb3f5"), (75, "#8fcdf7"), (60, "#d3dde8"), (45, "#ecd77a"), (0, "#ee9152")],
              "light": [(90, "#0a4f94"), (75, "#1f6fb8"), (60, "#56657a"), (45, "#806000"), (0, "#8a2f00")]}
SAFE_RATINGS = {theme: [(floor, color) for floor, (_, color) in zip(RATING_FLOORS, bands)]
                for theme, bands in SAFE_BANDS.items()}
SAFE_PALETTES = {"dark": {**DARK, **SAFE["dark"]}, "light": {**LIGHT, **SAFE["light"]}}
# Current Ability (1-200) bands
CA_BANDS = [(180, 90), (140, 75), (100, 60), (70, 45), (0, 0)]


def color_safe():
    return settings["color_vision"] == "color blind"


def palette():
    if color_safe():
        return SAFE_PALETTES["light" if settings["theme"] == "light" else "dark"]
    return LIGHT if settings["theme"] == "light" else DARK


def T(key):
    return palette()[key]


def accent():
    """The accent for text and lines on the current theme."""
    a = ACCENTS.get(settings["accent"], ACCENTS["sky"])
    return a[1] if settings["theme"] == "light" else a[0]


def accent_fill():
    """The deeper accent that white button text sits on."""
    return ACCENTS.get(settings["accent"], ACCENTS["sky"])[2]


def _banded(bands, value):
    for floor, col in bands:
        if value >= floor:
            return col
    return bands[-1][1]


def _theme():
    return "light" if settings["theme"] == "light" else "dark"


def rating_color(v):
    """The color of any 1-99 rating of a player or a club: overall, potential, skills, units."""
    return _banded((SAFE_RATINGS if color_safe() else RATING_BANDS)[_theme()], v)


attr_color = ovr_color = team_color = rating_color


def overall_color(v):
    """The color of a player's overall or potential: RAINBOW at 99. cell() and label() know how to show it."""
    return RAINBOW if v >= 99 else rating_color(v)


def rainbow():
    """[(place from 0 to 1, color)] from left to right."""
    colors = RAINBOW_COLORS[_theme()]
    return [(i / (len(colors) - 1), c) for i, c in enumerate(colors)]


def fill_css(color):
    """A stylesheet background in this color, RAINBOW included."""
    if color != RAINBOW:
        return f"background: {color};"
    stops = ", ".join(f"stop:{at:.2f} {c}" for at, c in rainbow())
    return f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0.35, {stops});"


def badge_css(color):
    """A rating badge: the number in dark (or white) ink on its color."""
    return f"{fill_css(color)} color: {T('ink')}; border-radius: 3px; padding: 0 6px;"


def scale_color(value):
    """The color of a level from 0 to 100 that is not a player's rating: coaches, facilities, the owner."""
    return _banded((SAFE_BANDS if color_safe() else SCALE_BANDS)[_theme()], value)


def ca_color(ca):
    """Current Ability, 1 to 200."""
    return scale_color(next(level for floor, level in CA_BANDS if ca >= floor))


def morale_color(m):
    if m >= 75:
        return T("good")
    if m >= 50:
        return T("text2")
    if m >= 30:
        return T("warn")
    return T("bad")


def result_color(r):
    return {"W": T("good"), "L": T("bad"), "T": T("warn")}.get(r, T("text2"))


def fs(delta=0):
    return max(8, settings["font_size"] + delta)


# Bundled in assets/fonts (SIL Open Font License): Inter with equal-width digits for text and
# tables, Plus Jakarta Sans for headings. Without the files the game uses the system font.
ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icons").replace(os.sep, "/")
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")
FONT_FILES = ("GridironText-Regular.ttf", "GridironText-Bold.ttf",
              "GridironDisplay-Regular.ttf", "GridironDisplay-Bold.ttf")


def font_family():
    return "'Gridiron Text', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"


def display_name():
    """The title font's own name, for text the game paints itself."""
    return "Gridiron Display"


def display_family():
    return "'Gridiron Display', 'Gridiron Text', 'Segoe UI', Arial, sans-serif"


def _rgba(hex_color, alpha):
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _channels(hex_color):
    h = hex_color.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def contrast(a, b):
    """Contrast ratio of two colors, 1 to 21 (WCAG). Normal text needs 4.5."""
    lums = []
    for color in (a, b):
        parts = [c / 255 for c in _channels(color)]
        parts = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        lums.append(0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2])
    return (max(lums) + 0.05) / (min(lums) + 0.05)


def club_tint(team_color):
    """A club's color mixed into the panel: as strong as it can be with the text on it still readable."""
    p = palette()
    base, club = _channels(p["bg2"]), _channels(team_color)
    for share in (0.9, 0.75, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1):
        mix = "#" + "".join(f"{round(c * share + b * (1 - share)):02x}" for c, b in zip(club, base))
        if contrast(mix, p["text2"]) >= 4.5:
            return mix
    return p["bg2"]


def stylesheet():
    p = palette()
    a = accent()
    fill = accent_fill()
    disp = display_family()
    f = settings["font_size"]
    pad = {"compact": "1px 3px", "normal": "3px 4px", "comfortable": "6px 9px"}.get(
        settings["table_density"], "3px 4px")
    return f"""
    * {{ font-family: {font_family()}; font-size: {f}px; }}
    QMainWindow, QDialog {{ background: {p['bg0']}; color: {p['text']}; }}
    QWidget {{ color: {p['text']}; }}
    QWidget#screen {{ background: {p['bg0']}; }}
    QLabel {{ background: transparent; }}
    QLabel#h1 {{ font-family: {disp}; font-size: {f + 7}px; font-weight: 700; }}
    QLabel#h2 {{ font-family: {disp}; font-size: {f + 4}px; font-weight: 700; }}
    QLabel#h3 {{ font-family: {disp}; font-size: {f + 1}px; font-weight: 700; }}
    QLabel#sub {{ color: {p['text2']}; }}
    QLabel#muted {{ color: {p['muted']}; font-size: {f - 1}px; }}
    QLabel#caps {{ color: {p['muted']}; font-size: {f - 2}px; font-weight: 700;
                   }}
    QLabel#bigvalue {{ font-family: {disp}; font-size: {f + 8}px; font-weight: 800; }}
    QLabel#chip {{ background: {p['chip']}; border: 1px solid {p['border']};
                   border-radius: 4px; padding: 1px 7px; color: {p['text2']};
                   font-size: {f - 2}px; font-weight: 600; }}

    QFrame#topbar {{ background: {p['bg1']}; border-bottom: 1px solid {p['border']}; }}
    QFrame#sidebar {{ background: {p['bg1']}; border-right: 1px solid {p['border']}; }}
    QFrame#card {{ background: {p['card']}; border: none; border-radius: 3px; }}
    QFrame#tile {{ background: {p['card']}; border: none; border-radius: 3px; }}
    QFrame#hero {{ border-radius: 3px; }}
    QFrame#panel {{ background: {p['card']}; border: none; }}
    QFrame#hovercard {{ background: {p['card']}; border: 1px solid {p['border']}; }}
    QFrame#fact {{ background: {p['bg2']}; border: none; border-radius: 3px; }}
    QDialog#menu, QWidget#lines {{ background: {p['border_soft']}; }}
    QLabel#strong {{ font-weight: 700; }}
    QLabel#matchscore {{ font-family: {disp}; font-size: {f + 22}px; font-weight: 800; }}
    QLabel#matchresult {{ font-family: {disp}; font-size: {f + 10}px; font-weight: 800; }}
    QWidget#feed {{ background: {p['card']}; }}
    QFrame#feedrow {{ background: {p['card']}; border: none; border-bottom: 1px solid {p['border_soft']}; }}
    QWidget#fieldbar {{ background: {p['bg1']}; }}
    QPushButton#spot, QPushButton#spoton, QPushButton#spothurt {{ background: {p['card']}; border-radius: 5px;
        padding: 0; border: 1px solid {p['border']}; text-align: left; }}
    QPushButton#spothurt {{ border: 1px solid {p['bad']}; }}
    QPushButton#spoton {{ border: 2px solid {a}; }}
    QPushButton#spot:hover, QPushButton#spoton:hover, QPushButton#spothurt:hover {{ background: {p['hover']}; }}
    QPushButton#spot:focus {{ border-color: {p['text2']}; }}
    QLabel#spotname {{ font-weight: 700; font-size: {f}px; }}
    QLabel#spotpos {{ color: {p['muted']}; font-size: {f - 3}px; font-weight: 700; }}
    QLabel#spotovr {{ color: {p['ink']}; border-radius: 3px; padding: 0; font-weight: 700; }}
    QLabel#spottag {{ color: {p['bad']}; font-size: {f - 3}px; font-weight: 700; }}
    QWidget#spotbk {{ background: transparent; border-top: 1px solid {p['border_soft']}; }}
    QLabel#spotbkname {{ color: {p['text2']}; font-size: {f - 2}px; background: transparent; }}
    QLabel#spotbkovr {{ font-size: {f - 2}px; font-weight: 700; background: transparent; }}
    QPushButton#unitbtn {{ background: transparent; border: none; border-bottom: 2px solid transparent;
                           border-radius: 0; padding: 3px 10px; color: {p['text2']}; font-weight: 600; }}
    QPushButton#unitbtn:hover {{ color: {p['text']}; }}
    QPushButton#unitbtn:checked {{ color: {p['text']}; font-weight: 700; border-bottom-color: {a}; }}
    QLabel#story {{ font-size: {f + 1}px; font-weight: 700; }}
    QLabel#kind {{ font-size: {f - 1}px; font-weight: 700; }}
    QLabel#menunote {{ color: #ffffff; font-size: {f - 1}px; }}
    QPushButton#menurow, QPushButton#menugo, QPushButton#clubpick {{ border: none; border-radius: 0; padding: 0; }}
    QPushButton#menurow {{ background: {p['card']}; border-bottom: 1px solid {p['border_soft']}; }}
    QPushButton#clubpick {{ background: transparent; border-radius: 3px; }}
    QPushButton#menurow:hover, QPushButton#clubpick:hover, QPushButton#menurow:focus,
    QPushButton#clubpick:focus {{ background: {p['hover']}; }}
    QPushButton#menugo {{ background: {p['go']}; }}
    QPushButton#menugo:hover {{ background: {p['go_hover']}; }}
    QPushButton#link {{ background: transparent; border: none; color: {a}; padding: 0; font-weight: 600; }}
    QPushButton#link:hover {{ color: {p['text']}; }}
    QFrame#divider {{ background: {p['border']}; border: none; max-height: 1px; min-height: 1px; }}

    QPushButton {{ background: {p['bg2']}; border: 1px solid {p['border']};
                   border-radius: 4px; padding: 5px 12px; color: {p['text']}; }}
    QPushButton:hover {{ background: {p['hover']}; }}
    QPushButton:pressed {{ background: {p['border']}; }}
    QPushButton:disabled {{ color: {p['muted']}; background: {p['bg1']};
                            border-color: {p['border_soft']}; }}
    QPushButton#primary {{ background: {fill}; border: 1px solid {fill}; color: white;
                           font-weight: 700; padding: 5px 15px; }}
    QPushButton#primary:hover {{ background: {_rgba(fill, 0.85)}; }}
    QPushButton#go {{ background: {p['go']}; border: 1px solid {p['go']}; color: white;
                      font-family: {disp}; font-size: {f + 1}px; font-weight: 700; padding: 5px 16px; }}
    QPushButton#go:hover {{ background: {p['go_hover']}; }}
    QPushButton#go:disabled {{ background: {p['bg2']}; border-color: transparent; color: {p['muted']}; }}
    QPushButton#primary:disabled {{ background: {_rgba(fill, 0.35)}; border-color: transparent;
                                    color: {_rgba('#ffffff', 0.6)}; }}
    QPushButton#danger {{ color: {p['bad']}; }}
    QPushButton#ghost {{ background: transparent; border: none; color: {p['text2']};
                         padding: 4px 8px; }}
    QPushButton#ghost:hover {{ color: {p['text']}; background: {p['hover']}; }}
    QPushButton#nav {{ background: transparent; border: none; border-radius: 0;
                       text-align: left; padding: 4px 8px 4px 37px; color: {p['text2']}; }}
    QPushButton#nav:hover {{ background: {p['hover']}; color: {p['text']}; }}
    QPushButton#nav:checked {{ background: {_rgba(a, 0.2)}; color: {p['text']};
                               font-weight: 700; border-left: 3px solid {a}; padding-left: 34px; }}
    QPushButton#navhead {{ background: transparent; border: none; border-radius: 0; text-align: left;
                           padding: 6px 10px 3px 10px; font-family: {disp}; font-weight: 700; }}
    QPushButton#navhead:hover {{ color: {a}; }}
    QPushButton#navfoot {{ background: transparent; border: none; border-radius: 0; text-align: right;
                           padding: 6px 12px; color: {p['text2']}; }}
    QPushButton#navfoot:hover, QPushButton#navfoot:checked {{ color: {p['text']}; }}
    QToolButton#rail {{ background: transparent; border: none; border-radius: 4px; padding: 4px 0 2px 0;
                        color: {p['text2']}; font-size: {f - 2}px; }}
    QToolButton#rail:hover {{ background: {p['hover']}; }}
    QToolButton#rail:checked {{ background: {_rgba(a, 0.2)}; color: {p['text']}; font-weight: 700; }}
    QLabel#count {{ background: #c94742; color: #ffffff; border-radius: 7px; padding: 0 5px;
                    font-size: {f - 2}px; font-weight: 700; }}
    QPushButton#bandtab {{ background: transparent; border: none; border-radius: 0; color: {p['text2']};
                           padding: 5px 12px; font-weight: 600; }}
    QPushButton#bandtab:hover {{ background: {_rgba(p['text'], 0.07)}; color: {p['text']}; }}
    QPushButton#bandtab:checked {{ background: {_rgba(p['text'], 0.14)}; color: {p['text']}; }}
    QLabel#bandname {{ font-family: {disp}; font-size: {f + 9}px; font-weight: 800; }}
    QLabel#bandvalue {{ font-family: {disp}; font-size: {f + 7}px; font-weight: 800; }}
    QLabel#bandcap, QLabel#bandnote {{ color: {p['text2']}; font-size: {f - 1}px; }}
    QLabel#bandcap, QLabel#bandrole {{ font-weight: 700; }}
    QPushButton#crumb {{ background: transparent; border: none; color: {p['text2']}; padding: 2px 0; }}
    QPushButton#crumb:hover {{ color: {a}; }}
    QFrame#results {{ background: {p['bg2']}; border: 1px solid {p['border']}; border-radius: 4px; }}
    QPushButton#result {{ background: transparent; border: none; border-radius: 3px; padding: 0; }}
    QPushButton#result:hover {{ background: {p['hover']}; }}
    QPushButton#result:checked {{ background: {_rgba(a, 0.24)}; }}
    QPushButton#chipbtn {{ background: {p['chip']}; border: 1px solid {p['border']};
                           border-radius: 4px; padding: 3px 9px; color: {p['text2']};
                           font-size: {f - 1}px; }}
    QPushButton#chipbtn:checked {{ background: {_rgba(a, 0.2)}; border-color: {a};
                                   color: {p['text']}; font-weight: 700; }}
    QToolButton {{ background: {p['bg2']}; border: 1px solid {p['border']};
                   border-radius: 4px; padding: 5px 8px; color: {p['text']}; }}
    QToolButton:hover {{ background: {p['hover']}; }}
    QToolButton::menu-indicator {{ image: none; }}

    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: {p['input']}; border: 1px solid {p['border']}; border-radius: 4px;
        padding: 4px 8px; color: {p['text']}; selection-background-color: {fill}; }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border-color: {a}; }}
    QSpinBox::up-button, QDoubleSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::down-button {{
        background: transparent; border: none; width: 18px; }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url("{ICON_DIR}/sort-up.png");
        width: 10px; height: 10px; }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url("{ICON_DIR}/chevron-down.png");
        width: 10px; height: 10px; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox::down-arrow {{ image: url("{ICON_DIR}/chevron-down.png"); width: 12px; height: 12px; }}
    QComboBox QAbstractItemView {{ background: {p['card']}; border: 1px solid {p['border']};
        selection-background-color: {_rgba(a, 0.3)}; color: {p['text']}; }}

    QTableWidget, QTableView {{ background: {p['card']}; alternate-background-color: {p['card_alt']};
        border: none; border-radius: 3px; gridline-color: transparent;
        selection-background-color: {_rgba(a, 0.28)}; selection-color: {p['text']}; }}
    QTableWidget::item {{ padding: {pad}; border-bottom: 1px solid {p['border_soft']}; }}
    QHeaderView::section {{ background: {p['header']}; color: {p['muted']}; border: none;
        border-bottom: 1px solid {p['border']}; padding: 4px 6px; font-weight: 700;
        font-size: {f - 2}px; }}
    QHeaderView::down-arrow {{ image: url("{ICON_DIR}/chevron-down.png"); width: 10px; height: 10px;
        subcontrol-origin: padding; subcontrol-position: center right; right: 3px; }}
    QHeaderView::up-arrow {{ image: url("{ICON_DIR}/sort-up.png"); width: 10px; height: 10px;
        subcontrol-origin: padding; subcontrol-position: center right; right: 3px; }}
    QHeaderView::section:hover {{ color: {p['text']}; }}
    QTableCornerButton::section {{ background: {p['header']}; border: none; }}

    QListWidget {{ background: {p['card']}; border: none; border-radius: 3px; padding: 2px; }}
    QListWidget::item {{ padding: 4px 7px; border-radius: 3px; }}
    QListWidget::item:selected {{ background: {_rgba(a, 0.25)}; color: {p['text']}; }}
    QListWidget::item:hover {{ background: {p['hover']}; }}

    QTextBrowser {{ background: {p['card']}; border: none; border-radius: 3px; padding: 6px; }}

    QTabWidget::pane {{ border: none; }}
    QTabBar::tab {{ background: transparent; color: {p['muted']}; padding: 5px 12px;
                    border: none; border-bottom: 2px solid transparent; font-weight: 600; }}
    QTabBar::tab:selected {{ color: {p['text']}; border-bottom: 2px solid {a}; }}
    QTabBar::tab:hover {{ color: {p['text']}; }}

    QScrollArea {{ border: none; background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {p['border']}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {p['border']}; border-radius: 4px; min-width: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px;
                            border: 1px solid {p['border']}; background: {p['input']}; }}
    QCheckBox::indicator:checked {{ background: {fill}; border-color: {a};
                                    image: url("{ICON_DIR}/check.png"); }}
    QSlider {{ min-height: 20px; }}
    QSlider::groove:horizontal {{ height: 6px; background: {p['border']}; border-radius: 3px; }}
    QSlider::sub-page:horizontal {{ background: {a}; border-radius: 3px; }}
    QSlider::handle:horizontal {{ background: white; border: 2px solid {a}; width: 14px;
                                  height: 14px; margin: -6px 0; border-radius: 8px; }}
    QProgressBar {{ background: {p['border_soft']}; border: none; border-radius: 4px;
                    height: 8px; text-align: center; color: transparent; }}
    QProgressBar::chunk {{ background: {a}; border-radius: 4px; }}
    QMenu {{ background: {p['card']}; border: 1px solid {p['border']}; padding: 4px; }}
    QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {_rgba(a, 0.25)}; }}
    QToolTip {{ background: {p['card']}; color: {p['text']}; border: 1px solid {p['border']};
                padding: 5px; }}
    QStatusBar {{ background: {p['bg1']}; color: {p['text2']}; border-top: 1px solid {p['border']}; }}
    QGroupBox {{ border: 1px solid {p['border_soft']}; border-radius: 4px; margin-top: 14px;
                 padding: 8px; font-weight: 700; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {p['muted']}; }}
    QSplitter::handle {{ background: {p['border_soft']}; }}
    """
