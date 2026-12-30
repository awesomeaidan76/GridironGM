"""
app_check.py — "does this copy of the game work?" Started with `python main.py --check FOLDER` (or the
Windows app with the same words). It starts a league, opens every screen, plays a week, saves and loads,
and leaves check.txt and a few pictures in FOLDER. Used by the automatic Windows build; the player's own
saves and settings are not touched.
"""
import os
import time
import traceback

PICTURES = ("home", "roster", "depth", "playoffs", "staff")


def run(app, folder):
    """0 if everything opened, 1 if not."""
    os.makedirs(folder, exist_ok=True)
    lines, ok = [], True
    try:
        ok = _screens(app, folder, lines)
    except Exception:
        ok = False
        lines.append(traceback.format_exc())
    lines.append("RESULT: " + ("OK" if ok else "FAILED"))
    with open(os.path.join(folder, "check.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def _screens(app, folder, lines):
    import app_paths
    import save_manager
    import season
    import settings as settings_mod
    import ui_main
    import ui_state
    from ui_menu import MainMenu
    from worldgen import new_league

    settings_mod.SETTINGS_FILE = os.path.join(folder, "settings.json")
    settings_mod.settings._data["autosave"] = False
    ui_state.STATE_FILE = os.path.join(folder, "ui_state.json")
    save_manager.SAVE_DIR = os.path.join(folder, "saves")
    save_manager.AUTO_DIR = os.path.join(folder, "saves", "autosaves")
    save_manager.EXPORT_DIR = os.path.join(folder, "saves", "exports")
    errors = []
    ui_main.log_error = errors.append
    lines.append(f"packed: {app_paths.PACKED}, player files: {app_paths.HOME}")

    def shot(widget, name):
        app.processEvents()
        app.processEvents()
        widget.grab().save(os.path.join(folder, name + ".png"))

    menu = MainMenu()
    menu.show()
    shot(menu, "menu")
    menu.close()
    start = time.time()
    lg = new_league()
    lg.user_abbr = next(iter(lg.teams))
    lines.append(f"new league in {time.time() - start:.1f} s")
    win = ui_main.MainWindow(lg)
    win.resize(1440, 900)
    win.show()
    while lg.phase != "regular" or lg.week < 1:
        season.advance(lg)
    for key in ui_main.SCREENS:
        start = time.time()
        win.goto(key)
        app.processEvents()
        lines.append(f"{key}: {1000 * (time.time() - start):.0f} ms")
        if key in PICTURES:
            shot(win, key)
    path = save_manager.save(lg, "check")
    again = save_manager.load(path)
    lines.append(f"saved and loaded: {again.user_team.full_name}, {again.week_label}")
    lines += errors
    return not errors and again.week == lg.week
