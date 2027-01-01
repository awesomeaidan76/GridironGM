"""
settings.py — persistent game settings (saved to settings.json next to
the game files). Every slider in the Settings window maps to a key here.
"""
import json
import os

from app_paths import HOME

SETTINGS_FILE = os.path.join(HOME, "settings.json")

# key: (default, group, label, kind, extra)
#   kind = "bool" | "int" | "float" | "choice"
#   extra = (min, max, step) for numbers, list of options for choice
SPEC = {
    # ── Display ──────────────────────────────────────────────────────────────
    "theme":               ("dark", "Display", "Theme", "choice", ["dark", "light"]),
    "accent":              ("sky", "Display", "Accent color", "choice",
                            ["sky", "emerald", "crimson", "royal", "amber", "violet", "teal"]),
    "color_vision":        ("standard", "Display", "Good and bad colors", "choice", ["standard", "color blind"]),
    "font_size":           (14, "Display", "Font size", "int", (10, 18, 1)),
    "table_density":       ("normal", "Display", "Table density", "choice",
                            ["compact", "normal", "comfortable"]),
    "show_ca_number":      (True, "Display", "Overall ratings as numbers", "bool", None),
    "show_pa_number":      (True, "Display", "Scouted potential", "bool", None),
    "show_archetype":      (True, "Display", "Player archetypes", "bool", None),
    "show_hidden_stats":   (False, "Display", "Reveal hidden personality traits", "bool", None),
    "color_attributes":    (True, "Display", "Color skill values", "bool", None),
    "highlight_player_team": (True, "Display", "Highlight your club in tables", "bool", None),
    "show_faces":          (True, "Display", "Faces in tables", "bool", None),
    "window_mode":         ("window", "Display", "Window", "choice", ["window", "maximized", "full screen"]),
    "start_screen":        ("home", "Display", "Open careers on", "choice",
                            ["home", "inbox", "roster", "depth chart", "schedule"]),

    # ── Match engine ─────────────────────────────────────────────────────────
    "home_field_advantage": (True, "Match Engine", "Home field advantage", "bool", None),
    "home_field_strength": (1.0, "Match Engine", "Home field strength", "float", (0.0, 3.0, 0.1)),
    "scheme_fit_strength": (1.0, "Match Engine", "Scheme fit on the field", "float", (0.0, 3.0, 0.1)),
    "game_randomness":     (1.0, "Match Engine", "Game-day randomness", "float", (0.2, 2.5, 0.1)),
    "momentum":            (1.0, "Match Engine", "In-game momentum swings", "float", (0.0, 3.0, 0.1)),
    "streakiness":         (1.0, "Match Engine", "Hot and cold streaks between games", "float", (0.0, 2.0, 0.1)),
    "weather":             (True, "Match Engine", "Weather effects", "bool", None),
    "pass_tendency":       (1.0, "Match Engine", "Passing lean", "float", (0.5, 1.5, 0.05)),
    "pace":                (1.0, "Match Engine", "Pace of play", "float", (0.7, 1.4, 0.05)),
    "fourth_down_aggression": (1.0, "Match Engine", "Fourth-down aggression", "float", (0.0, 3.0, 0.1)),
    "completion_rate":     (1.0, "Match Engine", "Completion rate", "float", (0.8, 1.2, 0.02)),
    "run_efficiency":      (1.0, "Match Engine", "Rushing efficiency", "float", (0.7, 1.3, 0.05)),
    "big_play_rate":       (1.0, "Match Engine", "Big play rate", "float", (0.2, 3.0, 0.1)),
    "turnover_rate":       (1.0, "Match Engine", "Turnover rate", "float", (0.0, 3.0, 0.1)),
    "sack_rate":           (1.0, "Match Engine", "Sack rate", "float", (0.0, 3.0, 0.1)),
    "penalty_rate":        (1.0, "Match Engine", "Penalty rate", "float", (0.0, 3.0, 0.1)),
    "fg_accuracy":         (1.0, "Match Engine", "Field goal accuracy", "float", (0.5, 1.5, 0.05)),
    "pat_distance":        (33, "Match Engine", "Extra point distance", "int", (19, 43, 1)),
    "injury_rate":         (1.0, "Match Engine", "Injury frequency", "float", (0.0, 3.0, 0.1)),
    "injury_severity":     (1.0, "Match Engine", "Injury severity", "float", (0.3, 2.5, 0.1)),
    "fatigue_rate":        (1.0, "Match Engine", "Fatigue build-up", "float", (0.0, 2.5, 0.1)),
    "fatigue_effect":      (1.0, "Match Engine", "Effect of fatigue on performance", "float", (0.0, 2.5, 0.1)),

    # ── League & season ──────────────────────────────────────────────────────
    "playoff_teams":       (7, "League", "Playoff teams per conference", "int", (2, 8, 1)),
    "overtime_rules":      ("modern", "League", "Overtime rules", "choice",
                            ["modern", "sudden death", "full period"]),
    "salary_cap":          (255_000_000, "League", "Salary cap", "int",
                            (100_000_000, 600_000_000, 5_000_000)),
    "cap_growth":          (0.05, "League", "Average league growth per season", "float", (0.0, 0.15, 0.01)),
    "hard_cap":            (True, "League", "Enforce hard cap", "bool", None),
    "roster_size":         (53, "League", "Regular season roster size", "int", (45, 65, 1)),
    "trade_deadline_week": (9, "League", "Trade deadline", "int", (1, 18, 1)),
    "practice_squad_size": (16, "League", "Practice squad size", "int", (0, 20, 1)),

    # ── Player development ───────────────────────────────────────────────────
    "growth_rate":         (1.0, "Development", "Young player growth", "float", (0.2, 3.0, 0.1)),
    "decline_rate":        (1.0, "Development", "Veteran decline", "float", (0.2, 3.0, 0.1)),
    "breakout_rate":       (1.0, "Development", "Breakouts and late bloomers", "float", (0.0, 3.0, 0.1)),
    "bust_rate":           (1.0, "Development", "Busts and sudden drop-offs", "float", (0.0, 3.0, 0.1)),
    "retirement_age_shift": (0, "Development", "Retirement age", "int", (-4, 4, 1)),
    "draft_class_strength": (1.0, "Development", "Draft class strength", "float", (0.5, 1.5, 0.05)),
    "draft_class_variety": (1.0, "Development", "Draft class variety", "float",
                            (0.0, 2.0, 0.1)),

    # ── AI behaviour ─────────────────────────────────────────────────────────
    "ai_trade_willingness": (1.0, "AI", "AI trade willingness", "float", (0.0, 2.0, 0.1)),
    "ai_fa_aggression":    (1.0, "AI", "AI free agency aggression", "float", (0.2, 2.0, 0.1)),
    "holdout_rate":        (1.0, "AI", "Contract holdout frequency", "float", (0.0, 3.0, 0.1)),
    "coach_hot_seat":      (1.0, "AI", "Coach firing frequency", "float", (0.0, 3.0, 0.1)),
    "gm_hot_seat":         (1.0, "AI", "CPU general manager firing frequency", "float", (0.0, 3.0, 0.1)),
    "ai_personality_strength": (1.0, "AI", "Front office variety", "float",
                                (0.0, 2.0, 0.1)),

    # ── Game ─────────────────────────────────────────────────────────────────
    "watch_games":         (True, "Game", "Watch your games live", "bool", None),
    "watch_speed":         (5, "Game", "Live game speed", "int", (1, 10, 1)),
    "auto_roster_moves":   (True, "Game", "Staff handle routine roster moves", "bool", None),
    "sim_stop_injury":     (True, "Game", "Stop long sims for injured starters", "bool", None),
    "sim_stop_offer":      (True, "Game", "Stop long sims for trade offers", "bool", None),
    "autosave":            (True, "Game", "Autosave after each week", "bool", None),
    "autosave_slots":      (5, "Game", "Autosaves to keep", "int", (1, 20, 1)),
    "confirm_actions":     (True, "Game", "Ask before big decisions", "bool", None),
}

DEFAULTS = {k: v[0] for k, v in SPEC.items()}
GROUPS = ["Display", "Match Engine", "League", "Development", "AI", "Game"]

# Headings inside a tab: the setting each one stands above
SECTIONS = {
    "theme": "Look", "show_ca_number": "What tables and players show", "window_mode": "Window and start",
    "home_field_advantage": "Home field, luck and weather", "pass_tendency": "Play calling",
    "completion_rate": "Offense and defense", "fg_accuracy": "Kicking", "injury_rate": "Injuries and fatigue",
    "playoff_teams": "Playoffs and overtime", "salary_cap": "Salary cap", "roster_size": "Rosters and trades",
    "growth_rate": "Players", "draft_class_strength": "Draft classes",
    "ai_trade_willingness": "Trades and contracts", "coach_hot_seat": "Coaches and front offices",
    "watch_games": "Playing", "sim_stop_injury": "Long sims", "autosave": "Saving and confirming",
}

# How a value reads next to its slider; the other numbers are multipliers of the realistic baseline
UNITS = {"pat_distance": "{} yards", "font_size": "{}", "playoff_teams": "{} per conference", "roster_size": "{} players",
         "practice_squad_size": "{} players", "trade_deadline_week": "after week {}", "retirement_age_shift": "{:+d} years",
         "watch_speed": "{} of 10", "autosave_slots": "{}"}


def value_text(key, value):
    """A setting's value as the Settings window shows it: "1.2x", "$255M", "5%", "after week 9"."""
    kind = SPEC[key][3]
    if kind == "bool":
        return "on" if value else "off"
    if kind == "choice":
        return str(value).capitalize()
    if key == "salary_cap":
        return f"${value / 1e6:,.0f}M"
    if key == "cap_growth":
        return f"{value * 100:.0f}% a season"
    if key == "retirement_age_shift" and value == 0:
        return "normal"
    if key in UNITS:
        return UNITS[key].format(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".") + "×" if value % 1 else f"{value:.0f}×"


# Groups that belong to a league (saved inside it, like ZenGM's league settings).
# The global settings file holds the values new leagues start with; they change from the main menu.
LEAGUE_GROUPS = ("Match Engine", "League", "Development", "AI")
LEAGUE_KEYS = frozenset(k for k, v in SPEC.items() if v[1] in LEAGUE_GROUPS)

# Settings that no longer exist. Old saves and settings files may still hold them; they are dropped
# on load. cpu_intelligence was the difficulty dial and gm_can_be_fired the job-security switch:
# every league now plays one fixed experience, and every owner can fire you.
RETIRED_KEYS = ("cpu_intelligence", "gm_can_be_fired")


# The settings file always holds every value, so an old default is stored like a real choice. When a
# default changes, files from before that version get the new one where they still hold the old.
OLD_LOOK_DEFAULTS = {"accent": "crimson", "font_size": 13}          # before the December 2026 redesign
OLD_DEFAULTS = {2: OLD_LOOK_DEFAULTS, 3: {"playoff_teams": 6}}      # version that changed them -> old values
LOOK_VERSION = max(OLD_DEFAULTS)


class Settings:
    def __init__(self):
        self._data = dict(DEFAULTS)
        self._league = None          # the active league's own settings dict
        self.load()

    def use_league(self, lg):
        """Make this league's settings active (creating them from the current defaults)."""
        own = getattr(lg, "custom_settings", None)
        if not isinstance(own, dict):
            own = {}
        for k in RETIRED_KEYS:
            own.pop(k, None)
        for k in LEAGUE_KEYS:
            if k not in own:
                own[k] = self._data.get(k, DEFAULTS[k])
        lg.custom_settings = own
        self._league = own

    def release_league(self):
        self._league = None

    def load(self):
        if not os.path.exists(SETTINGS_FILE):
            return
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            for version, olds in OLD_DEFAULTS.items():
                if saved.get("look_version", 1) < version:
                    for k, old in olds.items():
                        if saved.get(k) == old:
                            del saved[k]
            for k, v in saved.items():
                if k in DEFAULTS and type(v) is type(DEFAULTS[k]):
                    self._data[k] = v
                elif k in DEFAULTS and isinstance(DEFAULTS[k], float) \
                        and isinstance(v, int):
                    self._data[k] = float(v)
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump({**self._data, "look_version": LOOK_VERSION}, f, indent=2)
        except OSError as e:
            print(f"Could not save settings: {e}")

    def get(self, key, fallback=None):
        lg = self._league
        if lg is not None and key in lg:
            return lg[key]
        if key in self._data:
            return self._data[key]
        return DEFAULTS.get(key, fallback)

    def set(self, key, value):
        if key not in DEFAULTS:
            return
        if isinstance(DEFAULTS[key], bool):
            value = bool(value)
        elif isinstance(DEFAULTS[key], int):
            value = int(round(value))
        elif isinstance(DEFAULTS[key], float):
            value = float(value)
        if self._league is not None and key in LEAGUE_KEYS:
            self._league[key] = value        # this career only: new ones start from the main menu's values
        else:
            self._data[key] = value

    def __getitem__(self, key):
        return self.get(key)


settings = Settings()
