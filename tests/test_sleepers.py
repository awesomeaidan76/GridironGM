"""Draft classes: a full undrafted group, and sleepers the whole league underrates (draft.sleepers)."""
import copy
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)

import draft                                # noqa: E402
import staff                                # noqa: E402
from worldgen import new_league             # noqa: E402

random.seed(8)
LG = new_league(user_abbr="DAL", seed=8)
CLASSES = [draft.generate_class(copy.copy(LG)) for _ in range(4)]


def test_a_class_fills_the_draft_and_a_large_undrafted_group():
    for c in CLASSES:
        assert len(c) - 7 * 32 >= 230


def test_most_sleepers_are_projected_late_or_undrafted():
    s = [p for c in CLASSES for p in c if p.overlooked]
    assert 35 * 4 <= len(s) <= 90 * 4           # 72 a class on average, 54-90
    assert sum(p.proj_round >= 5 for p in s) >= 0.6 * len(s)
    assert sum(p.proj_round == 1 for p in s) <= 0.08 * len(s)


def test_scouting_a_sleeper_uncovers_part_of_him():
    p = next(p for p in CLASSES[0] if p.overlooked > 40)
    far, near = staff.draft_view(p, 1.0), staff.draft_view(p, 0.4)
    assert far[0] < near[0] < p.ca and far[1] < near[1] < p.pa
    assert staff.draft_view(next(p for p in CLASSES[0] if not p.overlooked)) != far


def test_the_league_catches_on_with_time():
    p = max((p for p in CLASSES[0] if p.overlooked), key=lambda p: p.pa - p.ca)
    q = copy.copy(p)
    q.scout_noise = (0.0, 0.0)
    mids = []
    for q.years_pro in (0, 1, 2):
        mids.append(sum(q.scouted_pa_range(10)))
    assert mids[0] <= mids[1] <= mids[2] and mids[0] < mids[2]
    assert q.scouted_ca(10) == q.ca


def test_old_saves_have_no_sleepers():
    p = copy.copy(CLASSES[0][0])
    p.__dict__.pop("overlooked", None)
    assert p.overlooked == 0 and staff.draft_view(p) == (p.ca, p.pa)
