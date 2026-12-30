# PyInstaller recipe for the Windows app:  pyinstaller --noconfirm gridiron.spec
# Makes dist/Gridiron GM/Gridiron GM.exe. Build it on Windows (Build App.bat does it all).
import os

a = Analysis(["main.py"], pathex=[SPECPATH], datas=[("assets", "assets")],
             hiddenimports=["PyQt6.QtSvg"], excludes=["tkinter", "PIL", "numpy", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Gridiron GM", console=False, upx=False,
          icon=os.path.join("assets", "icons", "gridiron.ico"))
app = COLLECT(exe, a.binaries, a.datas, name="Gridiron GM", upx=False)
