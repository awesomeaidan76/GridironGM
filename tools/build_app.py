"""
Build the app: dist/Gridiron GM/ with "Gridiron GM.exe" (on Windows), ready to be zipped or moved anywhere.

    python tools/build_app.py          (needs: pip install PyQt6 pyinstaller)

An app can only be built on the kind of computer it is for, so run it on Windows for a Windows app.
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "dist", "Gridiron GM")
YOURS = ("saves", "graphics", "settings.json", "ui_state.json", "look.json")
README = """Gridiron GM
===========

Double-click "Gridiron GM" to play. Python is not needed. Windows may warn about an unknown app the first
time: choose "More info", then "Run anyway".

"Look Editor" changes how the game looks: text sizes, bold and italic, fonts, colors and spacing. Save there and
a running game changes at once. "Back to the game's own look" in the editor undoes it all.

Keep this folder together, somewhere you can write to (your Desktop or Documents, not Program Files).
Your saves, settings and pictures are kept here, in: saves, graphics, settings.json, ui_state.json, look.json.

Moving from the older version (Play.bat), or to a newer app: choose "Bring my careers over" on the start menu and
pick the old folder. It copies saves, pictures and your look; copy settings.json yourself to keep your settings.
"""


def main():
    if os.path.isdir(APP) and any(os.path.exists(os.path.join(APP, name)) for name in YOURS):
        print(f"There are saves or settings in {APP}.\nMove that folder somewhere else first: building "
              "would delete them.")
        return 1
    done = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "gridiron.spec"], cwd=ROOT)
    if done.returncode:
        return done.returncode
    shutil.copytree(os.path.join(ROOT, "playbooks"), os.path.join(APP, "playbooks"), dirs_exist_ok=True)
    with open(os.path.join(APP, "READ ME.txt"), "w", encoding="utf-8") as f:
        f.write(README)
    size = sum(os.path.getsize(os.path.join(d, n)) for d, _, names in os.walk(APP) for n in names)
    print(f"\nDone: {APP} ({size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
