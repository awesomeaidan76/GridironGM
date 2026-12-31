"""
save_manager.py — saving, loading and exporting games.

Saves are compressed pickles (.gsav) in the "saves" folder next to the game.
Autosaves rotate. JSON export writes a readable snapshot (rosters, standings,
history) — handy for inspecting your league or feeding it to other tools.
"""
import gzip
import json
import os
import pickle
import shutil
from datetime import datetime

import menu_summary
import player as player_mod
import skill_scale
from app_paths import HOME

SAVE_VERSION = 2
SAVE_DIR = os.path.join(HOME, "saves")
AUTO_DIR = os.path.join(SAVE_DIR, "autosaves")
EXPORT_DIR = os.path.join(SAVE_DIR, "exports")


def _ensure_dirs():
    for d in (SAVE_DIR, AUTO_DIR, EXPORT_DIR):
        os.makedirs(d, exist_ok=True)


def _meta(lg):
    t = lg.user_team
    rec = lg.standings.get(lg.user_abbr) if lg.standings else None
    return {
        "version": SAVE_VERSION,
        "saved": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "league": lg.name,
        "team": t.full_name if t else "",
        "abbr": lg.user_abbr,
        "year": lg.year,
        "phase": lg.week_label,
        "record": rec.wlt() if rec else "",
    }


def _safe(name):
    s = "".join(c for c in name if c.isalnum() or c in " _-").strip()
    return s or "save"


def save(lg, name, folder=None):
    _ensure_dirs()
    lg.next_player_id = player_mod.get_id_counter()
    path = os.path.join(folder or SAVE_DIR, _safe(name) + ".gsav")
    payload = {"meta": _meta(lg), "league": lg}
    tmp = path + ".tmp"
    with gzip.open(tmp, "wb", compresslevel=5) as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)
    _write_summary(lg, path, payload["meta"])
    return path


def _write_summary(lg, path, meta):
    """The main menu's copy of what is in the save. It is only for show, so a problem here never
    stops a save."""
    try:
        return menu_summary.write(lg, path, meta)
    except Exception:
        return None


def summary(path, build=False):
    """What the menu shows about a save: from the small file next to it, or (build=True) by reading
    the save itself, for saves made before those files existed. None if it can't be read."""
    data = menu_summary.read(path)
    if data is None and build:
        try:
            with gzip.open(path, "rb") as f:
                payload = pickle.load(f)
        except Exception:
            return None
        data = _write_summary(payload["league"], path, payload.get("meta", {}))
    return data


def careers(limit=3):
    """[(save, summary or None)]: the newest save of each career, newest career first."""
    out, seen = [], set()
    for s in list_saves():
        data = summary(s["path"])
        if data is None and s["auto"] and out:
            continue                     # an old autosave of a career we can't name yet
        key = (data["league"], data["club"]["abbr"]) if data else s["path"]
        if key not in seen:
            seen.add(key)
            out.append((s, data))
            if len(out) == limit:
                break
    return out


def autosave(lg, keep=5):
    _ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = save(lg, f"auto_{lg.user_abbr}_{lg.year}_{stamp}", folder=AUTO_DIR)
    # Oldest first by the time in the name, not by club or season: another career's come between
    autos = sorted((f for f in os.listdir(AUTO_DIR) if f.endswith(".gsav")), key=lambda f: (f[-20:], f))
    while len(autos) > keep:
        try:
            delete(os.path.join(AUTO_DIR, autos.pop(0)))
        except OSError:
            break
    return path


def load(path):
    with gzip.open(path, "rb") as f:
        payload = pickle.load(f)
    lg = payload["league"]
    player_mod.set_id_counter(getattr(lg, "next_player_id", 1))
    # Keep the id counter ahead of every player in the league
    max_id = max((p.id for p in lg.all_players(True) + lg.retired + lg.draft_class), default=0)
    player_mod.set_id_counter(max_id + 1)
    import staff as staff_mod
    staff_mod.ensure_league(lg)
    return lg


def read_meta(path):
    data = menu_summary.read(path)
    if data is not None and data.get("meta"):
        return data["meta"]
    try:
        with gzip.open(path, "rb") as f:
            payload = pickle.load(f)
        return payload.get("meta", {})
    except Exception:
        return {}


def list_saves():
    _ensure_dirs()
    out = []
    for folder, auto in ((SAVE_DIR, False), (AUTO_DIR, True)):
        for fn in os.listdir(folder):
            if not fn.endswith(".gsav"):
                continue
            path = os.path.join(folder, fn)
            out.append({"path": path, "file": fn, "auto": auto,
                        "modified": os.path.getmtime(path),
                        "size_kb": os.path.getsize(path) // 1024})
    out.sort(key=lambda s: -s["modified"])
    return out


# ── Careers from another copy of the game ─────────────────────────────────────

def _has_saves(folder):
    for sub in ("saves", os.path.join("saves", "autosaves")):
        try:
            if any(fn.endswith(".gsav") for fn in os.listdir(os.path.join(folder, sub))):
                return True
        except OSError:
            pass
    return False


def older_game(home=None):
    """The game folder this app was built in, if it has careers (the app is made in dist/Gridiron GM), or None."""
    folder = home or HOME
    for _ in range(2):
        folder = os.path.dirname(folder)
        if os.path.isfile(os.path.join(folder, "main.py")) and _has_saves(folder):
            return folder
    return None


def bring_over(folder, home=None):
    """Copy saves, pictures, playbooks and the Look Editor's look from another game folder. The other folder is only read, and nothing
    already here is replaced. `folder` may also be its saves folder. Returns the number of saves copied, or
    None if there are none in it."""
    folder, home = os.path.normpath(folder), home or HOME
    if not _has_saves(folder) and os.path.basename(folder).lower() == "saves":
        folder = os.path.dirname(folder)
    if not _has_saves(folder):
        return None
    copied = 0
    for part in ("saves", "graphics", "playbooks"):
        for where, _dirs, names in os.walk(os.path.join(folder, part)):
            target = os.path.join(home, os.path.relpath(where, folder))
            for fn in names:
                to = os.path.join(target, fn)
                if os.path.exists(to) or fn.endswith(".tmp"):
                    continue
                os.makedirs(target, exist_ok=True)
                shutil.copy2(os.path.join(where, fn), to + ".tmp")
                os.replace(to + ".tmp", to)
                copied += fn.endswith(".gsav")
    mine, theirs = os.path.join(home, "look.json"), os.path.join(folder, "look.json")
    if os.path.exists(theirs) and not os.path.exists(mine):        # the Look Editor's look
        shutil.copy2(theirs, mine)
    return copied


def delete(path):
    os.remove(path)
    try:
        os.remove(menu_summary.path_for(path))
    except OSError:
        pass


# ── JSON export ───────────────────────────────────────────────────────────────

def _player_json(p):
    return {
        "id": p.id, "name": p.name, "position": p.position, "age": p.age,
        "team": p.team, "archetype": p.archetype, "ovr": p.ovr, "pot": p.pot,
        "roles": dict(p.roles), "ca_internal": p.ca, "pa_internal": p.pa,
        "height": p.height_str, "weight": p.weight, "college": p.college,
        "attributes": skill_scale.skills(p), "personality": p.hidden, "morale": p.morale,
        "reputation": p.reputation,
        "contract": p.contract, "draft": p.draft,
        "injury": p.injury["name"] if p.injury else None,
        "season_stats": dict(p.season_stats),
        "career": {str(y): {"team": s["team"], "stats": dict(s["stats"])}
                   for y, s in p.career.items()},
        "awards": p.awards,
    }


def export_json(lg, name):
    _ensure_dirs()
    data = {
        "meta": _meta(lg),
        "teams": {
            a: {"name": t.full_name, "conference": t.conference, "division": t.division,
                "overall": t.overall, "coach": {"name": t.coach.name,
                                                "offense": t.coach.off_scheme,
                                                "defense": t.coach.def_scheme,
                                                "record": t.coach.record_str},
                "history": t.history,
                "roster": [_player_json(p) for p in t.roster]}
            for a, t in lg.teams.items()
        },
        "standings": {a: {"w": r.w, "l": r.l, "t": r.t, "pf": r.pf, "pa": r.pa}
                      for a, r in lg.standings.items()},
        "free_agents": [_player_json(p) for p in lg.free_agents],
        "history": [{k: v for k, v in h.items() if k not in ("schemes",)} for h in lg.history],
        "season_trends": {str(k): v for k, v in lg.season_trends.items()},
    }
    path = os.path.join(EXPORT_DIR, _safe(name) + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, default=str)
    return path
