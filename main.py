"""
Gridiron GM — American football management simulation.

Run:  python main.py
"""
import os
import sys
import traceback

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

import save_manager
import shortcut
import ui_art
from app_paths import HOME
from ui_main import MainWindow, apply_palette, log_error, watch_look, ERROR_LOG
from ui_menu import LoadDialog, MainMenu, NewGameDialog


def _excepthook(exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    log_error(text)
    app = QApplication.instance()
    if app is not None:
        box = QMessageBox()
        box.setIcon(QMessageBox.Icon.Critical)
        box.setWindowTitle("Unexpected error")
        box.setText(f"Something went wrong. The details were saved to:\n{ERROR_LOG}")
        box.setDetailedText(text)
        box.exec()
    else:
        sys.__excepthook__(exc_type, exc, tb)


def _load(path, parent):
    try:
        return save_manager.load(path)
    except Exception as e:
        log_error(traceback.format_exc())
        QMessageBox.warning(parent, "Load failed", f"Could not load that save:\n{e}")
        return None


def choose_league():
    """Show the main menu until the user starts or loads a career. Returns (league, screen to open or
    None), or (None, None) to quit."""
    while True:
        menu = MainMenu()
        if menu.exec() != QDialog.DialogCode.Accepted or menu.choice in (None, "quit"):
            return None, None
        lg = None
        if menu.choice == "new":
            dlg = NewGameDialog(club=menu.club)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                lg = dlg.league
        elif menu.choice == "load":
            dlg = LoadDialog()
            if dlg.exec() == QDialog.DialogCode.Accepted and dlg.path:
                lg = _load(dlg.path, menu)
        elif menu.choice == "continue":
            lg = _load(menu.path, menu)
        if lg is not None:
            return lg, menu.screen


def main():
    os.chdir(HOME)
    try:
        import playbook
        playbook.load_user_plays()
    except Exception:
        log_error(traceback.format_exc())
    shortcut.name_the_app()
    app = QApplication(sys.argv)
    app.setApplicationName("Gridiron GM")
    app.setStyle("Fusion")
    app.setWindowIcon(ui_art.game_icon())
    apply_palette(app)
    if "--check" in sys.argv:                     # an automatic test of this copy of the game: see app_check.py
        import app_check
        return app_check.run(app, sys.argv[-1] if sys.argv[-1] != "--check" else os.path.join(HOME, "check"))
    sys.excepthook = _excepthook
    watch_look(app)                               # changes saved in the Look Editor show at once
    app.setQuitOnLastWindowClosed(False)          # the menu closes before the game window opens
    lg, screen = choose_league()
    if lg is None:
        return 0
    win = MainWindow(lg)
    win.show()
    if screen:
        win.goto(screen)
    app.setQuitOnLastWindowClosed(True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
