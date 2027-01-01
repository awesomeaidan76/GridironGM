"""
Settings: every one reaches the game, a career's own stay its own, and the window changes only what you change.

    python -m pytest tests/test_settings.py        (~15 s, no PyQt6 needed)
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "fakeqt"))
sys.path.insert(0, ROOT)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import pytest  # noqa: E402

import front_office as fo  # noqa: E402
import save_manager  # noqa: E402
import settings as settings_mod  # noqa: E402
import ui_dialogs  # noqa: E402
import ui_widgets  # noqa: E402
from settings import DEFAULTS, SECTIONS, SPEC, settings, value_text  # noqa: E402
from worldgen import new_league  # noqa: E402

from PyQt6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication([])


class Owner:
    """What the Settings window asks of the window that opens it."""

    def __init__(self, lg=None):
        self.lg = lg

    def apply_theme(self):
        pass


@pytest.fixture(scope="module")
def made():
    return new_league(user_abbr="DAL", seed=4)


@pytest.fixture
def league(made, monkeypatch, tmp_path):
    monkeypatch.setattr(settings_mod, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    monkeypatch.setattr(settings, "_data", dict(DEFAULTS))
    made.custom_settings, made.salary_cap, made.vacation_prefs = None, DEFAULTS["salary_cap"], None
    settings.use_league(made)
    yield made
    settings.release_league()


def test_every_setting_is_used_somewhere():
    code = ""
    for path in app_paths.code_files():
        if os.path.basename(path) not in ("settings.py", "glossary.py", "ui_dialogs.py"):
            with open(path, encoding="utf-8") as f:
                code += f.read()
    unused = [k for k in SPEC if not re.search(rf"settings(\[|\.get\()\"{k}\"", code)]
    assert unused == []


def test_values_read_in_plain_words():
    assert set(SECTIONS) <= set(SPEC)
    assert [value_text(k, DEFAULTS[k]) for k in ("salary_cap", "cap_growth", "sack_rate", "trade_deadline_week")] == \
        ["$255M", "5% a season", "1×", "after week 9"]
    assert value_text("completion_rate", 0.98) == "0.98×" and value_text("retirement_age_shift", -2) == "-2 years"


def test_a_career_keeps_its_settings_to_itself(league):
    settings.set("injury_rate", 3.0)
    settings.set("font_size", 16)
    assert settings["injury_rate"] == 3.0 and league.custom_settings["injury_rate"] == 3.0
    settings.release_league()
    assert settings["injury_rate"] == 1.0, "new careers start from the main menu's values"
    assert settings["font_size"] == 16


def test_saving_without_a_change_changes_nothing(league):
    league.salary_cap = 1_234_567_890                          # far past the slider after decades of growth
    before = dict(league.custom_settings)
    ui_dialogs.SettingsDialog(Owner(league))._save()
    assert league.salary_cap == 1_234_567_890 and league.custom_settings == before
    assert settings._data == DEFAULTS


def test_the_cap_slider_moves_a_running_careers_cap(league):
    dlg = ui_dialogs.SettingsDialog(Owner(league))
    _kind, slider, lo, step, _k = dlg.controls["salary_cap"]
    slider.setValue((300_000_000 - lo) // step)
    dlg._save()
    assert league.salary_cap == 300_000_000


def test_reset_waits_for_save_and_leaves_a_running_cap(league):
    settings.set("sack_rate", 2.0)
    league.salary_cap = 400_000_000
    dlg = ui_dialogs.SettingsDialog(Owner(league))
    for group in settings_mod.GROUPS:
        dlg._reset(group)
    assert settings["sack_rate"] == 2.0
    dlg._save()
    assert settings["sack_rate"] == 1.0 and league.salary_cap == 400_000_000


def test_front_office_variety_reaches_todays_managers(league):
    fo.ensure(league)

    def spread():
        gms = [fo.gm_of(t) for t in league.teams.values() if fo.gm_of(t)]
        return sum(abs(v - 0.5) for g in gms for v in g.traits.values()) / len(gms)
    normal = spread()
    fo.rescale_personalities(league, 1.0, 0.0)
    flat = spread()
    fo.rescale_personalities(league, 0.0, 2.0)
    assert flat < normal * 0.75 < normal * 1.2 < spread()
    fo.rescale_personalities(league, 2.0, 1.0)
    assert abs(spread() - normal) < normal * 0.1


def test_offer_choice_counts_after_the_first_sim(league):
    league.vacation_prefs = {"staff": True, "trades": "accept"}
    dlg = ui_dialogs.SettingsDialog(Owner(league))
    dlg.controls["sim_stop_offer"][1].setChecked(False)
    dlg._save()
    assert league.vacation_prefs == {"staff": True, "trades": "reject"}


def test_the_newest_autosave_survives_another_clubs(league, monkeypatch, tmp_path):
    for name in ("SAVE_DIR", "AUTO_DIR", "EXPORT_DIR"):
        monkeypatch.setattr(save_manager, name, str(tmp_path / name))
    os.makedirs(save_manager.AUTO_DIR)
    for name in ("auto_WAS_2030_20260101_100000", "auto_WAS_2031_20260101_110000"):
        with open(os.path.join(save_manager.AUTO_DIR, name + ".gsav"), "w"):
            pass
    path = save_manager.autosave(league, keep=2)               # DAL comes first by name, but it is the newest
    left = [f for f in os.listdir(save_manager.AUTO_DIR) if f.endswith(".gsav")]
    assert os.path.exists(path) and sorted(left) == sorted([os.path.basename(path), "auto_WAS_2031_20260101_110000.gsav"])


def test_display_switches_reach_every_table(league):
    p = league.user_team.roster[0]
    settings.set("show_ca_number", False)
    settings.set("show_pa_number", False)
    settings.set("highlight_player_team", False)
    assert not ui_widgets.ovr_cell(p.ovr)["text"].isdigit()
    assert not ui_widgets.fit_cell(p, league.user_team)["text"][0].isdigit()
    assert ui_widgets.pot_cell(p)["text"] == "—" and ui_widgets.mine_color(True) is None


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
