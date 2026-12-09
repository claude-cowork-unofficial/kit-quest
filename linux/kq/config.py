"""Constants for Woof Quest."""
import os
import json

W, H = 384, 216
FPS = 60
TILE = 16
ROWS = 15
TITLE = "Woof Quest"

SAVE_DIR = os.path.join(os.path.expanduser("~"), ".config", "kitquest")
SAVE_PATH = os.path.join(SAVE_DIR, "save.json")

DEFAULT_SAVE = {"unlocked": 1, "cleared": [], "best": {}, "music": 6, "sfx": 8, "fullscreen": False}

WORLD_NAMES = ["GREEN MEADOWS", "SUNSCORCH DUNES", "FROSTPEAK", "MOLTEN DEPTHS"]


def load_save():
    s = dict(DEFAULT_SAVE)
    try:
        with open(SAVE_PATH) as f:
            d = json.load(f)
        for k in s:
            if k in d:
                s[k] = d[k]
    except Exception:
        pass
    return s


def write_save(s):
    try:
        os.makedirs(SAVE_DIR, exist_ok=True)
        with open(SAVE_PATH, "w") as f:
            json.dump(s, f)
    except Exception:
        pass
