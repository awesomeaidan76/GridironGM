"""Drawn faces (faces.py): always the same for one person, never touching the game's dice.
Run: python -m pytest tests/test_faces.py"""
import os
import random
import sys
import xml.dom.minidom

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_paths  # noqa: E402,F401  (puts the game's folders on the import path)
import faces  # noqa: E402


def test_same_person_same_face_and_no_dice_used():
    random.seed(5)
    before = random.getstate()
    first = [faces.svg(seed) for seed in range(40)]
    assert random.getstate() == before
    assert first == [faces.svg(seed) for seed in range(40)]
    assert len(set(first)) == 40


def test_pictures_are_valid_at_every_age_and_size():
    for seed in range(60):
        for coach in (False, True):
            xml.dom.minidom.parseString(faces.svg(seed, ("#123456", "#fedcba"), 21 + seed // 2, seed / 60, coach))
