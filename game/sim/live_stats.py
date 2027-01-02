"""
live_stats.py — running team totals while a game is watched, read from its play-by-play (no UI code).

The engine keeps only the final totals, so the match view adds up each play's text as it is shown. Penalties that
wipe out a play are left out. When the game ends the view shows the official totals instead.
"""
import re

_YARDS = re.compile(r" for (-?\d+) yards?")
_SACK = re.compile(r"SACKED.*? for (-?\d+)")
_PENALTY = re.compile(r"PENALTY: [^,]+, (\w+)|\(\+\d+ [^,]+, (\w+)\)|PENALTY on (\w+)")
_LATERALS = re.compile(r"^Laterals!.* (\d+) yards, TOUCHDOWN|^Lateral after lateral.* after (-?\d+) yards")      # a pass, a run
_EXTRA = re.compile(r"\(\+(\d+) ")
KEYS = ("rush", "pass", "plays", "turnovers", "penalties", "third", "third_made")


def add(totals, res, j):
    """Add play number j of a game to {club: {key: number}}."""
    _quarter, _clock, club, situation, text, kind = res.plays[j]
    if kind != "play" or club not in totals:
        return
    t = totals[club]
    flag = _PENALTY.search(text)
    if flag:
        guilty = next(g for g in flag.groups() if g)
        if guilty in totals:
            totals[guilty]["penalties"] += 1
    if "PENALTY" in text:                 # before the snap, or it wiped out the play
        return
    play = text
    sack, yards = _SACK.search(play), _YARDS.search(play)
    rush = " rush" in play or "scrambles" in play or "kneels" in play
    a_pass = " pass " in play or "throws it away" in play or "spikes" in play or "SACKED" in play
    last = _LATERALS.search(play)         # the last play of a half: a pass if it scores, a run if not
    if last:
        yards, a_pass = last if last.group(1) else re.search(r"after (-?\d+) yards", play), bool(last.group(1))
    elif not (rush or a_pass):
        return
    t["plays"] += 1
    gain = int(sack.group(1)) if sack else -1 if "kneels" in play else int(yards.group(1)) if yards else 0
    t["pass" if a_pass else "rush"] += gain
    # Without the comma: recovered and returned for a defensive touchdown
    lost = "INTERCEPTED" in play or "FUMBLE, recovered by" in play or "FUMBLE recovered by" in play
    if lost:
        t["turnovers"] += 1
    if situation.startswith("3rd") and "spikes" not in play and "kneels" not in play:
        t["third"] += 1
        togo = situation.split("& ")[1].split(" ")[0]
        need = int(togo) if togo.isdigit() else 100
        extra = _EXTRA.search(play)
        # A touchdown counts as a conversion, as in the box score
        t["third_made"] += not lost and ("TOUCHDOWN" in play or gain + (int(extra.group(1)) if extra else 0) >= need)


def start(home, away):
    return {club: dict.fromkeys(KEYS, 0) for club in (home, away)}


def final(res):
    """The official totals, in the same shape."""
    out = {}
    for club in (res.home, res.away):
        s = res.team_stats[club]
        out[club] = {"rush": s["rush_yds"], "pass": s["pass_yds"] - s["sack_yds"],
                     "plays": s["pass_att"] + s["sacked"] + s["rush_att"], "turnovers": s["turnovers"],
                     "penalties": s["penalties"], "third": s["third_att"], "third_made": s["third_conv"]}
    return out


def gain(text):
    """The yards on a play's own line, or None when it has none to show (kicks, incompletions, notes)."""
    if "PENALTY" in text or not (" rush" in text or " pass " in text or "SACKED" in text):
        return None
    m = _SACK.search(text) or _YARDS.search(text)
    return int(m.group(1)) if m else None


def is_key(play):
    """Worth stopping for: scores, turnovers, sacks, fourth downs, long gains and third downs that move the chains."""
    _quarter, _clock, _club, situation, text, kind = play
    if kind == "score" or any(w in text for w in ("TOUCHDOWN", "INTERCEPTED", "FUMBLE", "SACKED", "BLOCKED", "NO GOOD")):
        return True
    if kind != "play":
        return text in ("Halftime", "Turnover on downs") or text.startswith("INJURY")
    yards = gain(text)
    if yards is None:
        return False
    togo = situation.split("& ")[1].split(" ")[0] if "& " in situation else ""
    return yards >= 20 or situation.startswith("4th") or \
        (situation.startswith("3rd") and togo.isdigit() and yards >= int(togo))


# ── The box score as it stood at any play (watched games) ──────────────────────
# The engine writes a line to GameResult.stat_tape each time one of these changes: (play line, player id or club,
# stat, value after). Snaps and grades are left out: they are counted every snap and only mean much at the end.
TAPE_PLAYER = frozenset((
    "pass_att", "pass_cmp", "pass_int", "pass_long", "pass_td", "pass_yds", "sacked",
    "fumbles", "rush_20", "rush_att", "rush_long", "rush_td", "rush_yds",
    "drops", "rec", "rec_long", "rec_td", "rec_yds", "targets", "yac",
    "def_int", "def_td", "ff", "fr", "pd", "qb_hits", "sacks", "tfl", "tkl_ast", "tkl_solo",
    "fg_long", "fga", "fga_0_39", "fga_40_49", "fga_50", "fgm", "fgm_0_39", "fgm_40_49", "fgm_50", "xpa", "xpm",
    "punt_long", "punt_tb", "punt_yds", "punts", "punts_in20",
    "kr", "kr_td", "kr_yds", "pr", "pr_td", "pr_yds"))
TAPE_TEAM = frozenset((
    "first_downs", "pass_yds", "sack_yds", "pass_cmp", "pass_att", "sacked", "rush_yds", "rush_att",
    "third_conv", "third_att", "fourth_conv", "fourth_att", "rz_trips", "turnovers", "penalties", "pen_yds",
    "punts", "top", "epa", "epa_plays", "succ", "pressured", "dropbacks"))


def has_tape(res):
    return bool(getattr(res, "stat_tape", None))


def box_at(res, shown):
    """(player lines, team lines) after the first `shown` lines of the play-by-play, in the shapes of
    GameResult.player_stats and team_stats. With every line shown it is the final box score, less snaps and grades."""
    from collections import Counter
    players, teams = {}, {res.home: Counter(), res.away: Counter()}
    for line, owner, key, value in res.stat_tape:
        if line >= shown:
            break
        book = teams.get(owner) if isinstance(owner, str) else None
        if book is None:
            book = players.get(owner)
            if book is None:
                book = players[owner] = Counter()
        book[key] = value
    for t in teams.values():
        t["total_yds"] = t["pass_yds"] - t["sack_yds"] + t["rush_yds"]
    return players, teams
