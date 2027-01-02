"""
menu_summary.py — what the main menu shows about a save, without opening it.

A save is a few megabytes and takes a while to read, so each one gets a small JSON file next to it
(`career.gsav` -> `career.gsav.json`) with the club, last scores, headlines, leaders and the division
table. The file is only a copy for display: deleting it loses nothing, and saves from before this
existed get theirs the first time the menu or the Load screen opens them. No UI code here.
"""
import json
import os
import random

SUMMARY_VERSION = 2             # 2: people have what their drawn face needs
HEADLINES = 10

# News category -> (label on the menu, color name in ui_theme, how much it matters)
CATEGORIES = {
    "Championship": ("Champions", "gold", 20),
    "Hall of Fame": ("Hall of Fame", "gold", 9),
    "Playoffs": ("Playoffs", "gold", 8),
    "Awards": ("Award", "accent", 7),
    "Trade": ("Trade", "warn", 6),
    "Rivalry": ("Rivalry", "bad", 5),
    "Performance": ("Big day", "good", 5),
    "Coaching": ("Coaches", "warn", 5),
    "Signing": ("Signing", "good", 5),
    "Front Office": ("Front office", "warn", 4),
    "Draft": ("Draft", "accent", 4),
    "Contract": ("Contract", "good", 4),
    "Free Agency": ("Free agency", "good", 4),
    "Retirement": ("Retirement", "text2", 4),
    "Development": ("Development", "good", 4),
    "Injury": ("Injury", "bad", 3),
    "League": ("League", "accent", 3),
    "Shortlist": ("Shortlist", "accent", 3),
    "Transactions": ("Roster move", "text2", 2),
    "Roster": ("Roster move", "text2", 2),
    "Release": ("Release", "text2", 1),
}

LEADER_STATS = (("Passing", "pass_yds", "yds"), ("Rushing", "rush_yds", "yds"),
                ("Receiving", "rec_yds", "yds"), ("Sacks", "sacks", ""),
                ("Interceptions", "def_int", ""), ("Tackles", "tackles", ""),
                ("Touchdowns", "tds", ""), ("Passer rating", "rating", ""))
MIN_RATING_ATTEMPTS = 14        # a team game, for the passer rating leader

STAR_STATS = {
    "QB": (("pass_yds", "Yards"), ("pass_td", "TDs"), ("pass_int", "INTs")),
    "RB": (("rush_att", "Carries"), ("rush_yds", "Yards"), ("rush_td", "TDs")),
    "FB": (("rush_att", "Carries"), ("rush_yds", "Yards"), ("rush_td", "TDs")),
    "WR": (("rec", "Catches"), ("rec_yds", "Yards"), ("rec_td", "TDs")),
    "TE": (("rec", "Catches"), ("rec_yds", "Yards"), ("rec_td", "TDs")),
}
DEFENSE_STATS = (("tackles", "Tackles"), ("sacks", "Sacks"), ("def_int", "INTs"))


def _stat(line, key):
    if key == "tackles":
        from stats import total_tackles
        return total_tackles(line)
    if key == "tds":
        return line["rush_td"] + line["rec_td"] + line["kr_td"] + line["pr_td"] + line["def_td"]
    if key == "rating":
        from stats import passer_rating
        return passer_rating(line) if line["pass_att"] >= MIN_RATING_ATTEMPTS * max(1, line["gp"]) else 0
    return line[key]


def _ordinal(n):
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def headline(category, text):
    """A news line as a short title and one line of detail."""
    title, detail = _split(category, text)
    if detail.startswith("(") and detail.endswith(")"):
        detail = detail[1:-1]
    return title, detail[:1].upper() + detail[1:]


def _split(category, text):
    text = text.strip()
    if category == "Performance" and text.endswith(")") and " (" in text:
        title, _, rest = text.partition(" (")
        return title, rest[:-1].split(", ", 1)[-1]
    if category == "Awards" and ": " in text:
        award, _, rest = text.partition(": ")
        who, _, line = rest.partition(" — ")
        return f"{who} is {award.split(' (week')[0]}", line
    if category == "Trade" and text.startswith("TRADE: "):
        deal, _, why = text[7:].partition(". ")
        send, _, back = deal.partition(" for ")
        return send, f"For {back}" if back else why
    if category == "Injury" and "): " in text:
        who, _, what = text.partition("): ")
        name, _, tag = who.partition(" (")
        what, _, out = what.partition(", ")
        return f"{name}: {what}", f"{tag}, {out}" if out else tag
    for mark in (". ", "! ", " — ", ": "):
        head, sep, tail = text.partition(mark)
        if sep and 12 < len(head) and tail:
            return head + ("!" if mark == "! " else ""), tail
    return text.rstrip("."), ""


def person(p, coach=False):
    """What ui_art needs to draw this man, now that the league itself is not open."""
    out = {"name": p.name, "age": p.age}
    if coach:
        out["coach"] = True
    for key in () if coach else ("id", "jersey", "height", "weight"):
        out[key] = getattr(p, key, 0)
    return out


def _subject(lg, text, team):
    """The first man named in a story: one of the club's own if there is one, else anybody. None if nobody is."""
    def first(people):
        found = [(text.find(p.name), i) for i, (p, _c) in enumerate(people) if p.name in text]
        return people[min(found)[1]] if found else None
    t = lg.teams.get(team)
    own = [(p, False) for p in t.roster] + [(t.coach, True)] if t else []
    hit = first(own) or first([(p, False) for p in lg.all_players(include_fa=True) + lg.retired])
    return person(*hit) if hit else None


def headlines(lg):
    """The best recent stories: newest week first, your club and big events ahead of routine moves."""
    weeks, order = {}, []
    for item in reversed(lg.news):
        year, week, category, text, team = item
        if category not in CATEGORIES or "is playing through" in text:
            continue
        if (year, week) not in weeks:
            if len(order) == 4:
                break
            order.append((year, week))
            weeks[(year, week)] = []
        weeks[(year, week)].append(item)
    out = []
    for key in order:
        scored = []
        for i, (year, week, category, text, team) in enumerate(weeks[key]):
            label, color, weight = CATEGORIES[category]
            if category == "Injury" and ("cleared to play" in text or "ahead of schedule" in text):
                label, color = "Recovery", "good"
            if team and team == lg.user_abbr:
                weight += 3.5
            elif category == "Injury":
                weight -= 1
            scored.append((-weight, i, category, label, color, text, team, week))
        seen = {}
        for _, _, category, label, color, text, team, week in sorted(scored):
            seen[category] = seen.get(category, 0) + 1
            if seen[category] > 3:
                continue
            title, detail = headline(category, text)
            out.append({"label": label, "color": color, "title": title, "detail": detail,
                        "team": team, "week": week, "who": _subject(lg, text, team)})
            if len(out) == HEADLINES:
                return out
    return out


def _scores(lg):
    """The latest round of games, yours first; before the first game, the first week's fixtures."""
    games = []
    if lg.playoff_results:
        games = [g for rnd in reversed(list(lg.playoff_results.values())) for g in rnd]
        title = "Latest playoff games"
    if not games and lg.results:
        week = max(lg.results)
        games = lg.results[week]
        title = f"Week {week + 1} results"
    if games:
        rows = [{"away": g.away, "home": g.home, "away_score": g.away_score, "home_score": g.home_score}
                for g in games]
    elif lg.schedule and lg.phase == "regular" and lg.week < len(lg.schedule):
        title = f"Week {lg.week + 1} games"
        rows = [{"away": a, "home": h, "away_score": None, "home_score": None}
                for h, a in lg.schedule[lg.week]]
    else:
        return {"title": "", "games": []}
    if not lg.playoff_results:                      # playoff games stay newest first
        rows.sort(key=lambda r: lg.user_abbr not in (r["home"], r["away"]))
    return {"title": title, "games": rows[:8]}


def _next_game(lg):
    """Your next scheduled game, or None."""
    if lg.phase != "regular":
        return None
    for w in range(lg.week, len(lg.schedule)):
        for home, away in lg.schedule[w]:
            if lg.user_abbr in (home, away):
                opp = lg.teams[away if home == lg.user_abbr else home]
                return {"week": w + 1, "home": home == lg.user_abbr, "opponent": opp.abbr,
                        "record": lg.standings[opp.abbr].wlt(), "ovr": lg.team_rating(opp),
                        "my_ovr": lg.team_rating(lg.user_team)}
    return None


def _leaders(players):
    """[(player, team)] -> one row per statistic, or the best-rated players before any are recorded."""
    rows = []
    for label, key, unit in LEADER_STATS:
        if not players:
            break
        p, abbr = max(players, key=lambda pt: _stat(pt[0].season_stats, key))
        v = _stat(p.season_stats, key)
        if v:
            rows.append({"label": label, "name": p.name, "pos": p.position, "team": abbr, "who": person(p),
                         "value": f"{v:,g} {unit}".strip()})
    if rows:
        return {"title": "leaders", "rows": rows}
    best = sorted(players, key=lambda pt: -pt[0].grade)[:len(LEADER_STATS)]
    return {"title": "best players",
            "rows": [{"label": p.position, "name": p.name, "pos": p.position, "team": abbr, "who": person(p),
                      "value": f"{p.ovr} OVR"} for p, abbr in best]}


def _star(lg):
    """Your best performer last game, or your best player before you have played."""
    from stats import fantasy_like_value
    games = lg.team_results(lg.user_abbr)
    if games:
        g = games[-1]
        best = None
        for pid, line in g.player_stats.items():
            name, pos, abbr, _ = g.player_meta[pid]
            if abbr == lg.user_abbr:
                score = fantasy_like_value(line)
                if best is None or score > best[0]:
                    best = (score, name, pos, line, pid)
        if best is not None:
            _, name, pos, line, pid = best
            p = lg.find_player(pid)
            cols = STAR_STATS.get(pos, DEFENSE_STATS)
            return {"title": "Your star last game", "name": name, "pos": pos, "who": person(p) if p else None,
                    "stats": [[f"{_stat(line, key):g}", label] for key, label in cols]}
    if not lg.user_team.roster:
        return None
    p = max(lg.user_team.roster, key=lambda q: q.grade)
    return {"title": "Your best player", "name": p.name, "pos": p.position, "who": person(p),
            "stats": [[str(p.ovr), "OVR"], [str(p.age), "Age"], [str(p.reputation), "Fame"]]}


def _waiting(lg):
    import inbox
    items = inbox.action_items(lg)
    return {"count": len(items),
            "items": [{"title": it["title"], "priority": it["priority"]} for it in items[:5]]}


def build(lg):
    """Everything the menu shows about this league, as plain JSON-ready data."""
    from season import continue_label
    team = lg.user_team
    rec = lg.standings.get(team.abbr) if lg.standings else None
    conf, div = lg.division_of(team.abbr)
    table = lg.division_standings(conf, div)
    ranks = sorted(lg.teams.values(), key=lambda t: -t.overall)
    gm = getattr(lg, "gm", None) or {}
    results = []
    for g in lg.team_results(team.abbr)[-5:]:
        mine, theirs = g.score_of(team.abbr), g.score_of(g.opponent(team.abbr))
        results.append("W" if mine > theirs else "L" if mine < theirs else "T")
    everyone = [(p, a) for a, t in lg.teams.items() for p in t.roster]
    return {
        "version": SUMMARY_VERSION,
        "league": lg.name, "year": lg.year, "phase": lg.phase, "week": lg.week_label,
        "next_step": continue_label(lg),
        "club": {"abbr": team.abbr, "name": team.full_name, "nickname": team.name,
                 "record": rec.wlt() if rec else "", "division": f"{conf} {div}",
                 "place": _ordinal([r.abbr for r in table].index(team.abbr) + 1),
                 "roster_rank": ranks.index(team) + 1, "ovr": lg.team_rating(team),
                 "cap_space": team.cap_space(lg.salary_cap),
                 "owner": int(gm["confidence"]) if "confidence" in gm else None,
                 "last_five": results,
                 "titles": sum(1 for h in lg.history if h.get("champion") == team.abbr)},
        "teams": {a: {"name": t.name, "city": t.full_name, "colors": list(t.colors)}
                  for a, t in lg.teams.items()},
        "scores": _scores(lg), "next": _next_game(lg), "waiting": _waiting(lg),
        "headlines": headlines(lg), "star": _star(lg),
        "leaders": _leaders(everyone),
        "club_leaders": _leaders([(p, team.abbr) for p in team.roster]),
        "table": [{"abbr": r.abbr, "record": r.wlt(), "diff": r.diff, "streak": r.streak}
                  for r in table],
    }


def path_for(save_path):
    return save_path + ".json"


def write(lg, save_path, meta):
    """Write the summary next to its save. Looking at a league never changes it or its luck."""
    state = random.getstate()
    try:
        data = build(lg)
    finally:
        random.setstate(state)
    data["meta"] = meta
    data["save_bytes"] = os.path.getsize(save_path)       # a replaced save file gets a new summary
    tmp = path_for(save_path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path_for(save_path))
    return data


def read(save_path):
    """The stored summary, or None when it is missing, damaged or belongs to another version of the save."""
    try:
        with open(path_for(save_path), encoding="utf-8") as f:
            data = json.load(f)
        if data["version"] == SUMMARY_VERSION and data["save_bytes"] == os.path.getsize(save_path):
            return data
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None
