# PyInstaller recipe for the Windows app:  pyinstaller --noconfirm gridiron.spec
# Makes dist/Gridiron GM/Gridiron GM.exe. Build it on Windows (Build App.bat does it all).
import os

# The game's code sits in folders under game/; each folder is searched, so modules keep their plain names.
GAME = [os.path.join(SPECPATH, "game", f) for f in ("sim", "league", "business", "ui", "app")]
a = Analysis(["main.py"], pathex=[SPECPATH] + GAME, datas=[("assets", "assets")],
             hiddenimports=["PyQt6.QtSvg"], excludes=["tkinter", "PIL", "numpy", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Gridiron GM", console=False, upx=False,
          icon=os.path.join("assets", "icons", "gridiron.ico"))
app = COLLECT(exe, a.binaries, a.datas, name="Gridiron GM", upx=False)
