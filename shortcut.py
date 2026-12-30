"""
shortcut.py — a "Gridiron GM" icon on the Windows desktop. No UI code here.

The shortcut starts the game with pythonw.exe, so no black console window opens behind it. Nothing is
installed and nothing outside the desktop changes; deleting the icon undoes it.
"""
import os
import subprocess
import sys

from app_paths import CODE, HOME, PACKED

ICON = os.path.join(CODE, "assets", "icons", "gridiron.ico")
NAME = "Gridiron GM.lnk"
APP_ID = "GridironGM.Game"

# Paths travel as environment variables, so quotes or brackets in a folder name can't break the script.
# Windows itself is asked for the desktop folder because OneDrive often moves it.
_SCRIPT = (
    "$ErrorActionPreference='Stop';"
    "$d=[Environment]::GetFolderPath('Desktop');"
    "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([IO.Path]::Combine($d,$env:GRIDIRON_NAME));"
    "$s.TargetPath=$env:GRIDIRON_EXE;$s.Arguments=$env:GRIDIRON_ARGS;"
    "$s.WorkingDirectory=$env:GRIDIRON_DIR;$s.IconLocation=$env:GRIDIRON_ICON;"
    "$s.Description='Gridiron GM';$s.Save()"
)


def available():
    return sys.platform == "win32"


def exists():
    """Whether the icon is already on the desktop (in the usual places)."""
    roots = [os.environ.get(k) for k in ("USERPROFILE", "OneDrive")]
    return any(r and os.path.exists(os.path.join(r, "Desktop", NAME)) for r in roots)


def target():
    """(program, arguments) that start the game without a console window."""
    if PACKED:
        return sys.executable, ""
    windowless = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if os.path.exists(windowless):
        return windowless, "main.py"
    return os.path.join(HOME, "Play.bat"), ""


def create():
    """Put the icon on the desktop. Returns "" or what went wrong."""
    if not available():
        return "Desktop icons can only be made on Windows."
    exe, args = target()
    env = dict(os.environ, GRIDIRON_NAME=NAME, GRIDIRON_EXE=exe, GRIDIRON_ARGS=args,
               GRIDIRON_DIR=HOME, GRIDIRON_ICON=ICON)
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT], env=env,
                              capture_output=True, text=True, timeout=30,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    return "" if done.returncode == 0 else (done.stderr.strip() or "Windows refused to make the shortcut.")


def name_the_app():
    """Windows shows Python's icon on the taskbar unless the game says it is a program of its own."""
    if not available():
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (AttributeError, OSError):
        pass
