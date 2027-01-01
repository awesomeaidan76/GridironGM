"""
Look of the interface: text contrast in both themes, bundled files, and the settings upgrade.

    python -m pytest tests/test_theme.py        (or: python tests/test_theme.py)

Runs without PyQt6: ui_theme.py and settings.py only touch Qt when a widget asks them to.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "fakeqt"))
sys.path.insert(0, ROOT)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import settings as settings_mod  # noqa: E402
import ui_theme  # noqa: E402


contrast = ui_theme.contrast
PALETTES = {"dark": ui_theme.DARK, "light": ui_theme.LIGHT}
SAFE = ui_theme.SAFE_PALETTES
TEXT = ("text", "text2", "muted", "good", "warn", "bad")
PANELS = ("card", "card_alt", "bg0", "bg1")


def test_text_is_readable_on_every_panel():
    for theme, p in PALETTES.items():
        for name in TEXT:
            for panel in PANELS:
                ratio = contrast(p[name], p[panel])
                assert ratio >= 4.5, f"{theme}: {name} on {panel} is {ratio:.2f}:1"


def test_button_text_is_readable():
    for theme, p in PALETTES.items():
        for name in ("text", "text2", "bad"):
            for face in ("btn", "btn_hover"):
                assert contrast(p[name], p[face]) >= 4.5, (theme, name, face)


def test_color_blind_palette():
    """Readable like the standard one, and still different from each other in red-green color blindness."""
    def seen(color):                      # what is left without the red-green signal: blue against yellow, and light
        r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
        yellow = 0.6 * g + 0.4 * r
        return 0.8 * (b - yellow), 0.3 * r + 0.59 * g + 0.11 * b
    data = settings_mod.settings._data
    old = data["theme"], data["color_vision"]
    try:
        data["color_vision"] = "color blind"
        for theme, p in SAFE.items():
            data["theme"] = theme
            for name in TEXT:
                for panel in PANELS:
                    assert contrast(p[name], p[panel]) >= 4.5, (theme, name, panel)
            for v in (45, 66, 79, 87, 93):
                c = ui_theme.ovr_color(v)
                assert contrast(c, p["card"]) >= 4.5 and contrast(c, p["ink"]) >= 4.5, (theme, v, c)
            for a, b in (("good", "bad"), ("good", "warn"), ("warn", "bad")):
                (x1, y1), (x2, y2) = seen(p[a]), seen(p[b])
                assert abs(x1 - x2) + abs(y1 - y2) > (18 if theme == "light" else 30), (theme, a, b)
    finally:
        data["theme"], data["color_vision"] = old


def test_accents_are_readable():
    for key, (on_dark, on_light, fill) in ui_theme.ACCENTS.items():
        assert contrast(on_dark, ui_theme.DARK["card"]) >= 4.5, key
        assert contrast(on_light, ui_theme.LIGHT["card"]) >= 4.5, key
        assert contrast("#ffffff", fill) >= 4.5, key
    for p in PALETTES.values():
        assert contrast("#ffffff", p["go"]) >= 4.5


def test_rating_colors():
    """Ratings are read both as colored text on a panel and as dark (or white) ink on a colored chip."""
    old = settings_mod.settings["theme"]
    try:
        for theme, p in PALETTES.items():
            settings_mod.settings._data["theme"] = theme
            for v in (45, 66, 70, 79, 84, 95):
                c = ui_theme.ovr_color(v)
                assert contrast(c, p["card"]) >= 4.5, (theme, v, c)
                assert contrast(c, p["ink"]) >= 4.5, (theme, v, c, "chip")
    finally:
        settings_mod.settings._data["theme"] = old


def test_rating_bands_are_the_owners():
    """90-99 blue, 84-89 aqua, 76-83 green, 65-75 lime, 64 and below red, the same for players, skills and clubs."""
    for theme in PALETTES:
        colors = [c for _, c in ui_theme.RATING_BANDS[theme]]
        old = settings_mod.settings["theme"]
        try:
            settings_mod.settings._data["theme"] = theme
            for lo, hi, want in zip((90, 84, 76, 65, 1), (99, 89, 83, 75, 64), colors):
                for f in (ui_theme.ovr_color, ui_theme.attr_color, ui_theme.team_color):
                    assert f(lo) == f(hi) == want, (theme, lo, hi)
        finally:
            settings_mod.settings._data["theme"] = old
        assert len(set(colors)) == 5
        assert all(contrast(c, PALETTES[theme]["ink"]) >= 4.5 for c in ui_theme.RAINBOW_COLORS[theme])
    assert ui_theme.overall_color(99) == ui_theme.RAINBOW != ui_theme.overall_color(98)


def test_club_colors_never_hide_the_text():
    import re
    with open(app_paths.code_file("league.py"), encoding="utf-8") as f:
        clubs = set(re.findall(r"#[0-9A-Fa-f]{6}", f.read())) | {"#ffffff", "#ffb612", "#000000"}
    data = settings_mod.settings._data
    old = data["theme"]
    try:
        for theme, p in PALETTES.items():
            data["theme"] = theme
            for c in clubs:
                assert contrast(ui_theme.club_tint(c), p["text2"]) >= 4.5, (theme, c)
    finally:
        data["theme"] = old


def test_bundled_files_exist():
    for name in ui_theme.FONT_FILES:
        assert os.path.getsize(os.path.join(ui_theme.FONT_DIR, name)) > 10_000, name
    for name in ("chevron-down", "sort-up", "check"):
        for scale in ("", "@2x"):
            assert os.path.exists(os.path.join(ui_theme.ICON_DIR, f"{name}{scale}.png"))


def _load(tmp, stored):
    path = os.path.join(tmp, "settings.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(stored, f)
    old, settings_mod.SETTINGS_FILE = settings_mod.SETTINGS_FILE, path
    try:
        return type(settings_mod.settings)()
    finally:
        settings_mod.SETTINGS_FILE = old


def test_old_settings_file_gets_the_new_look_but_keeps_choices():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        st = _load(tmp, dict(settings_mod.OLD_LOOK_DEFAULTS))
        for key in settings_mod.OLD_LOOK_DEFAULTS:
            assert st[key] == settings_mod.DEFAULTS[key], key
        st = _load(tmp, dict(settings_mod.OLD_LOOK_DEFAULTS, font_size=17, theme="light"))
        assert st["font_size"] == 17 and st["theme"] == "light"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
