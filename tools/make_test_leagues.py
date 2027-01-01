"""
make_test_leagues.py - small saved leagues, one for each part of the year, for checks and screenshots.

    python tools/make_test_leagues.py [folder] [--seed N]      (default folder: tests/leagues, ~1 min)

Writes ordinary saves (load them in the game, with save_manager.load, or tools/ui_shots.py --save):
    in-season.gsav      week 6 of the first season
    resign.gsav         the re-signing window after that season (tags, options, extensions)
    draft.gsav          the draft, before the first pick
    free-agency.gsav    the first day of free agency (offer sheets, restricted players)
    preseason.gsav      training camp of the second season
The user runs BUF. The same seed gives the same leagues; make them again after a change to saved data.
"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import save_manager  # noqa: E402
import season  # noqa: E402
import worldgen  # noqa: E402

STOPS = [("in-season", lambda lg: lg.phase == "regular" and lg.week >= 6),
         ("resign", lambda lg: lg.phase == "resign"),
         ("free-agency", lambda lg: lg.phase == "free_agency"),
         ("draft", lambda lg: lg.phase == "draft"),
         ("preseason", lambda lg: lg.phase == "preseason")]


def main(argv):
    seed = 1
    if "--seed" in argv:
        i = argv.index("--seed")
        seed = int(argv[i + 1])
        del argv[i:i + 2]
    folder = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "tests", "leagues")
    os.makedirs(folder, exist_ok=True)
    random.seed(seed)
    lg = worldgen.new_league(user_abbr="BUF", seed=seed)
    while lg.phase != "regular":
        season.advance(lg)
    for name, here in STOPS:
        guard = 0
        while not here(lg):
            season.advance(lg)
            guard += 1
            assert guard < 100, f"never reached {name} (stuck in {lg.phase})"
        path = save_manager.save(lg, name, folder)
        print(f"{name:12s} {lg.year} {lg.phase:12s} week {lg.week:2d}  {os.path.getsize(path) / 1e6:.1f} MB  {path}")


if __name__ == "__main__":
    main(sys.argv[1:])
