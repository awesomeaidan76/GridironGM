"""Club decisions must read Player.grade, never the raised rating the user sees (ratings.shown_from_grade)."""
import os
import sys
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app_paths  # noqa: E402  (the game's folders)
SHOWN = re.compile(r"\.(ovr|pot)\b *(>=|<=|>|<|==|[-+*/])|(>=|<=|>|<|==|[-+*/]) *\w+\.(ovr|pot)\b"
                   r"|key=lambda \w+: *-?\w+\.(ovr|pot)\b")
# files that only show ratings, or define them
SKIP = re.compile(r"^(ui|glossary|main|player|ratings)")


def test_no_rule_compares_or_sorts_by_the_shown_rating():
    bad = []
    for path in app_paths.code_files():
        name = os.path.basename(path)
        if SKIP.match(name):
            continue
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            code = line.split("#")[0]
            if SHOWN.search(code) and not (name == "development.py" and "shown = " in code):
                bad.append(f"{name}:{i}: {line.strip()}")
    assert not bad, "\n".join(bad)
