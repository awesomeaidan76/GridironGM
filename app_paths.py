"""
app_paths.py — where the game's files are. No UI code here.

CODE is the folder with the game's own files (code, fonts, icons). HOME is where the player's files go:
saves, settings, pictures, playbooks and the error log. Run from source they are the same folder. In the
Windows app the game's own files are packed away in `_internal`, and HOME is the folder with the .exe.
"""
import os
import sys

CODE = os.path.dirname(os.path.abspath(__file__))
PACKED = bool(getattr(sys, "frozen", False))
HOME = os.path.dirname(os.path.abspath(sys.executable)) if PACKED else CODE
