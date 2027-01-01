"""
app_paths.py — where the game's files are. No UI code here.

CODE is the folder with the game's own files (code, fonts, icons). HOME is where the player's files go:
saves, settings, pictures, playbooks and the error log. Run from source they are the same folder. In the
Windows app the game's own files are packed away in `_internal`, and HOME is the folder with the .exe.

The game's code is sorted into folders (game/sim, game/league, game/business, game/ui, game/app) only to be
easier to find. Importing this file puts those folders on the import path, so every file keeps its plain name
("import league", never "game.league"): saved careers store those names and must keep loading. This file
stays next to main.py, or HOME would move and saves and settings would seem to disappear.
"""
import os
import sys

CODE = os.path.dirname(os.path.abspath(__file__))
PACKED = bool(getattr(sys, "frozen", False))
HOME = os.path.dirname(os.path.abspath(sys.executable)) if PACKED else CODE

FOLDERS = ("sim", "league", "business", "ui", "app")
GAME_DIRS = [os.path.join(CODE, "game", f) for f in FOLDERS]
for _d in reversed(GAME_DIRS):
    if _d not in sys.path:
        sys.path.insert(0, _d)


def code_files():
    """Paths of the game's own .py files, in every folder (tests read the source)."""
    return sorted(os.path.join(d, f) for d in GAME_DIRS if os.path.isdir(d)
                  for f in os.listdir(d) if f.endswith(".py"))


def code_file(name):
    """The path of one of the game's .py files by its plain name, such as "league.py"."""
    for d in GAME_DIRS:
        if os.path.exists(os.path.join(d, name)):
            return os.path.join(d, name)
    return os.path.join(CODE, name)
