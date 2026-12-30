"""
search.py — finds players, clubs, coaches, screens and glossary terms from a few typed letters.
No UI code: `Index` is built when the search box opens and `find` runs on every key press.

Every word typed must start a word of the entry, so "wr buf" lists Buffalo's receivers and
"cap" finds the Cap Planner. Screens and clubs come first, then people, then the glossary.
"""
import re

from ratings import POSITION_NAMES

ORDER = {"screen": 0, "club": 1, "player": 2, "coach": 3, "action": 4, "glossary": 5}
LABELS = {"screen": "Screen", "club": "Club", "player": "Player", "coach": "Coach", "action": "Action",
          "glossary": "Glossary"}


def words(text):
    """'O'Neal Jr. (CB)' -> ['oneal', 'jr', 'cb']"""
    return re.findall(r"[a-z0-9+]+", text.lower().replace("'", "").replace("’", ""))


class Index:
    """`screens`, `actions` and `terms` are lists of (key, title, note)."""

    def __init__(self, lg, screens=(), actions=(), terms=()):
        self.rows = []          # (kind, key, title, note, name words, other words, weight)
        for kind, items in (("screen", screens), ("action", actions), ("glossary", terms)):
            for key, title, note in items:
                self._add(kind, key, title, note, "", 0)
        mine = lg.user_abbr
        for t in lg.teams.values():
            rec = lg.standings.get(t.abbr)
            self._add("club", t.abbr, t.full_name, f"{t.conference} {t.division} · {rec.wlt() if rec else ''}",
                      t.abbr, 100 if t.abbr == mine else 0)
            self._add("coach", t.abbr, t.coach.name, f"Head coach · {t.full_name}", "", 0)
            for p in t.roster:
                self._player(p, t.full_name, f"{t.abbr} {t.full_name}", 60 if t.abbr == mine else 0)
        for p in lg.free_agents:
            self._player(p, "Free agent", "fa", 0)
        for p in lg.draft_class:
            self._player(p, f"Draft prospect, {p.college}", f"draft {p.college}", -20)
        for p in lg.retired:
            self._player(p, "Retired", "retired", -60)

    def _add(self, kind, key, title, note, extra, weight):
        self.rows.append((kind, key, title, note, words(title), words(extra), weight))

    def _player(self, p, where, extra, weight):
        self._add("player", p.id, p.name, f"{POSITION_NAMES.get(p.position, p.position)} · {where} · Age {p.age}",
                  f"{p.position} {extra}", weight + p.reputation)

    def find(self, text, limit=9):
        """The best matches, as dicts with kind, key, title and note."""
        typed = words(text)
        if not typed:
            return []
        phrase = " ".join(typed)
        hits = []
        for row in self.rows:
            kind, _key, title, _note, names, others, weight = row
            score = 0
            for t in typed:
                if any(w.startswith(t) for w in names):
                    score += 2 if t in names else 1
                elif not any(w.startswith(t) for w in others):
                    break
            else:
                whole = " ".join(names)
                rank = 0 if whole == phrase else 1 if whole.startswith(phrase) else 2 if score else 3
                if kind == "glossary" and rank:
                    rank += 4                       # the glossary never pushes people off the list
                hits.append((rank, ORDER[kind], -score, -weight, title, row))
        hits.sort(key=lambda h: h[:5])
        return [{"kind": h[5][0], "key": h[5][1], "title": h[5][2], "note": h[5][3]} for h in hits[:limit]]
