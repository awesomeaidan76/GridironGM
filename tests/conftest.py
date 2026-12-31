"""
A clean start for every test: default settings and look (never the player's own settings.json or look.json, which is never written
either) and the same fresh random numbers, so no test depends on someone's sliders or on what ran before it.
"""
import os
import random
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import settings as settings_mod  # noqa: E402

settings_mod.SETTINGS_FILE = os.path.join(tempfile.mkdtemp(prefix="gridiron-tests-"), "settings.json")
settings_mod.settings._data = dict(settings_mod.DEFAULTS)
settings_mod.settings._league = None

import look as look_mod  # noqa: E402                    the game's own look, never the player's look.json

look_mod.LOOK_FILE = os.path.join(os.path.dirname(settings_mod.SETTINGS_FILE), "look.json")
look_mod.FIND_FILE = os.path.join(os.path.dirname(settings_mod.SETTINGS_FILE), "look_find.json")
look_mod.load()


@pytest.fixture(autouse=True)
def fresh_random():
    """Each test starts from the same random numbers; a test that seeds its own still does."""
    random.seed(20261231)
    yield
