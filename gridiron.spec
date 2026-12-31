# PyInstaller recipe for the Windows app:  pyinstaller --noconfirm gridiron.spec
# Makes dist/Gridiron GM/ with "Gridiron GM.exe" and "Look Editor.exe" side by side, sharing one set of files, so
# the editor's look.json is the one the game reads. Build it on Windows (Build App.bat does it all).
import os

EXCLUDES = ["tkinter", "PIL", "numpy", "pytest"]
ICON = os.path.join("assets", "icons", "gridiron.ico")

a = Analysis(["main.py"], pathex=[SPECPATH], datas=[("assets", "assets")],
             hiddenimports=["PyQt6.QtSvg"], excludes=EXCLUDES)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Gridiron GM", console=False, upx=False, icon=ICON)

e = Analysis(["look_editor.py"], pathex=[SPECPATH], datas=[], excludes=EXCLUDES)
epyz = PYZ(e.pure)
editor = EXE(epyz, e.scripts, exclude_binaries=True, name="Look Editor", console=False, upx=False, icon=ICON)

app = COLLECT(exe, a.binaries, a.datas, editor, e.binaries, e.datas, name="Gridiron GM", upx=False)
