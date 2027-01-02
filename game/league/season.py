"""
season.py — the flow of a league year.

Phases, in order:
  regular      18 weeks (17 games + bye)
  playoffs     one round per Continue
  season_end   awards are out; retirements are announced on Continue
  resign       re-sign your expiring players (AI teams decide on Continue)
  free_agency  the open market: clubs bid for free agents over five rounds (bidding.py)
  draft        pick when you're on the clock; afterwards the last free agents find jobs
  preseason    training camp & development; Continue starts the new season
"""
import math
import random
from collections import Counter

import awards as awards_mod
import records as records_mod
import negotiation as nego
import draft as draft_mod
import committee
import staff as staff_mod
import roster_rules as rr
import eras
import front_office as fo
import identity
import bidding
import free_agency as fa
import position_fit as fit
import substitutions as sub
import benching
import reputation
import season_form
import locker_room
import coaching
import coordinators
import tenders
import waivers
import revenue
import crowd
import rivalry
import officials
import homework
from coach import hire_from_tree, generate_coach
from development import develop, retirement_chance
from engine import simulate_game
import injuries as inj_mod
from schedule import build_schedule
from settings import settings
from stats import merge, fantasy_like_value, summary_line
from team import TACTIC_SLIDERS

PHASES = ["regular", "playoffs", "season_end", "resign", "free_agency", "draft", "preseason"]

PHASE_TITLES = {
    "regular": "Regular Season", "playoffs": "Playoffs", "season_end": "Season Review",
    "resign": "Re-signing Period", "draft": "Draft", "free_agency": "Free Agency",
    "preseason": "Training Camp",
}


def continue_label(lg):
    ph = lg.phase
    if ph == "regular":
        return f"Play Week {lg.week + 1}"
    if ph == "playoffs":
        return f"Play {playoff_round_name(lg)}"
    return {
        "season_end": "Continue to Re-signing",
        "resign": "Open Free Agency",
        "draft": "Finish the Draft",
        "free_agency": "Continue to the Draft",
        "preseason": f"Start the {lg.year + 1} Season",
    }[ph]


# ── New season ────────────────────────────────────────────────────────────────

def default_tactics():
    return {k: 50 for k in TACTIC_SLIDERS}


def start_new_season(lg, first=False):
    if not first:
        last = lg.year
        if (lg.cap_year or 0) <= last:
            revenue.close_year(lg)          # a save from before the cap year turned over at season's end
        lg.year += 1
        drafted_now = lambda p: p.draft and p.draft.get("year") in (last, lg.year) and p.years_pro == 0
        for team in lg.teams.values():
            for p in team.roster:
                if not drafted_now(p):
                    p.age += 1
                    old, new, note = develop(p, team, last_season=last)
                    _development_news(lg, p, team, old, new, note)
                _offseason_heal(p, lg, team)
                benching.new_season(p)
                fit.offseason_decay(p, last)
                gained = fit.offseason_conditioning(p)
                if gained and team.abbr == lg.user_abbr:
                    lg.add_news("Development", f"{p.name} {'added' if gained > 0 else 'dropped'} "
                                               f"{abs(gained)} lb this offseason for his move to "
                                               f"{p.position} (now {p.weight} lb).", team.abbr)
        spring = {p.id: p.grade for p in lg.free_agents}
        for p in lg.free_agents:
            p.age += 1
            develop(p, None, last_season=last)
            _offseason_heal(p, lg, None)
            benching.new_season(p)
            fit.offseason_decay(p, last)
        for c in [t.coach for t in lg.teams.values()] + lg.coach_pool:
            c.age += 1
        coaching.offseason(lg)              # coaches learn on the job, or slow down with age
        coordinators.sync(lg)               # coordinators hired in the season put their systems in
        identity.offseason(lg)              # some coaches move to a new system for the roster they have
        # CPU staffs move players to new positions before camp
        fo.offseason_conversions(lg)
        bidding.camp_market(lg, spring)     # free agents who got a lot better over the summer
        # AI rosters must be legal
        for team in lg.teams.values():
            if team.abbr == lg.user_abbr:
                continue
            fa.ai_cutdown(lg, team, settings["roster_size"])
            fa.ai_fill_minimums(lg, team)
            fo.get_under_cap(lg, team)
        user = lg.user_team
        if user is not None:
            over = fa.active_count(user) - settings["roster_size"]
            if over > 0:
                before = {p.id for p in user.roster}
                fa.ai_cutdown(lg, user, settings["roster_size"])
                cut = [p for p in lg.free_agents if p.id in before]
                lg.add_news("Roster", f"Final cuts: released {', '.join(p.name for p in cut)} "
                                      f"to get down to {settings['roster_size']}.", user.abbr)
            fa.ai_fill_minimums(lg, user)
        lg.ps_build = True              # practice squads form when the cut-day waivers are settled (waivers.run)

    if lg.cap_year is None:
        lg.cap_year = lg.year
    for team in lg.teams.values():
        rr.clear_ir(team)
        for p in team.roster:
            p.season_stats = Counter()
            p.playoff_stats = Counter()
            p.game_log = []
            p.morale = int(p.morale * 0.6 + 65 * 0.4)
    for p in lg.free_agents:
        p.season_stats = Counter()
        p.playoff_stats = Counter()
        p.game_log = []

    # Camp: how fit each player reports (conditioning, injuries.roll_conditioning)
    for team in lg.teams.values():
        for p in team.roster:
            inj_mod.roll_conditioning(p)
    lg.reset_standings()
    lg.results = {}
    lg.playoff_results = {}
    lg.playoff_seeds = {}
    lg.playoff_alive = {}
    lg.playoff_round = 0
    lg.playoff_exit = {}
    lg.champion = None
    lg.awards_this_season = {}
    ranks = lg.last_ranks or {a: i % 4 for i, a in enumerate(lg.teams)}
    lg.schedule = build_schedule(lg.structure, lg.year, ranks)
    lg.week = 0
    lg.phase = "regular"
    lg.fa_wave = 0
    lg.expiring = []
    user = lg.user_team
    if user is not None and user.tactics is None:
        user.tactics = default_tactics()
    staff_mod.ensure_league(lg)
    fo.ensure(lg)
    fo.offseason_training(lg)
    fo.weekly_depth_all(lg, news=not first)
    locker_room.season_start(lg)        # captains, a new room, partnerships
    for team in lg.teams.values():
        team.interim_base = None
    coaching.season_start(lg)           # owners' expectations, buy-in and working relationships carry over
    if not first:
        for team in lg.teams.values():
            fit.training_camp(team, lg.year)
    staff_mod.set_expectation(lg)
    # Next spring's draft class plays its college season now; scouts watch it all year
    draft_mod.generate_class(lg)
    lg.add_news("League", f"The {lg.year} season is underway.")
    exp = lg.gm.get("expectation") if user is not None else None
    if exp:
        lg.add_news("Front Office", f"Owner {user.owner.name}'s goal for {lg.year}: "
                                    f"{exp['label'].lower()}.", user.abbr)


def _offseason_heal(p, lg=None, team=None):
    p.load = 0.0                            # the offseason takes the season's wear away
    inj_mod.fade_recurrence(p, offseason=True)
    if p.injury:
        p.injury.pop("play", None)
        p.injury["weeks"] = p.injury.get("weeks", 0) - 26
        if p.injury["weeks"] <= 0:
            clear_injury(lg, team, p, quiet=True)
    # the return period of an injury that ended last season carries over into camp


# ability (CA) another club's player needs before his offseason makes the news
NEWSWORTHY = {"late bloomer": 125, "leap": 145}


def _development_news(lg, p, team, old, new, note):
    from ratings import ovr_from_ca
    if team.abbr != lg.user_abbr and max(old, new) < NEWSWORTHY.get(note, 155):
        return
    o_old, o_new = ovr_from_ca(old, p.position), ovr_from_ca(new, p.position)
    if note == "breakout":
        lg.add_news("Development", f"{p.name} ({p.position}, {team.abbr}) had a breakout "
                                   f"offseason: {o_old} → {o_new} OVR", team.abbr)
    elif note == "late bloomer":
        lg.add_news("Development", f"{p.name} ({p.position}, {team.abbr}, {p.age}) is blooming late: "
                                   f"{o_old} → {o_new} OVR", team.abbr)
    elif note == "leap" and o_new - o_old >= 4:
        lg.add_news("Development", f"{p.name} ({p.position}, {team.abbr}, {p.age}) made a leap this "
                                   f"offseason: {o_old} → {o_new} OVR", team.abbr)
    elif note == "drop" and o_old - o_new >= 4:
        lg.add_news("Development", f"{p.name} ({p.position}, {team.abbr}, {p.age}) has dropped off: "
                                   f"{o_old} → {o_new} OVR", team.abbr)
    elif note == "bust" and team.abbr == lg.user_abbr:
        lg.add_news("Development", f"Scouts are worried {p.name} ({p.position}) has hit "
                                   f"his ceiling.", team.abbr)
    elif team.abbr == lg.user_abbr and abs(new - old) >= 8:
        verb = "improved" if new > old else "declined"
        lg.add_news("Development", f"{p.name} ({p.position}) {verb} in camp: "
                                   f"{o_old} → {o_new} OVR", team.abbr)


# ── Regular season ────────────────────────────────────────────────────────────

def _staff_args(lg, home, away):
    """What both staffs bring to a game: whose club is the user's, and each club's film this season."""
    return {"user_abbr": lg.user_abbr,
            "scouting": {abbr: lg.team_results(abbr) for abbr in (home, away)}}


def play_week(lg):
    if lg.phase != "regular" or lg.week >= len(lg.schedule):
        return []
    results = []
    waivers.run(lg)                     # claims and offers for practice-squad players, before the games
    fo.game_week_prep(lg, [a for g in lg.schedule[lg.week] for a in g])
    officials.ensure(lg)
    for home, away in lg.schedule[lg.week]:
        res = simulate_game(lg.teams[home], lg.teams[away], week=lg.week + 1, season=lg.year,
                            rules=lg.rules, diagrams=lg.user_abbr in (home, away), **_staff_args(lg, home, away),
                            venue=crowd.venue(lg, home, away), officials=officials.game(officials.crew_for(lg, home)))
        lg.record_game(res)
        _apply_game(lg, res, playoff=False)
        results.append(res)
    fo.end_gameday(lg, [a for g in lg.schedule[lg.week] for a in g])
    lg.results[lg.week] = results
    _post_week(lg, results)
    lg.week += 1
    if lg.week >= len(lg.schedule):
        begin_playoffs(lg)
    return results


def _apply_game(lg, res, playoff):
    rivalry.record(lg, res)
    officials.count(lg, res)
    for text in records_mod.update_game_records(lg, res)[:2]:
        lg.add_news("Performance", text, None)
    lookup = {}
    wear = res.wear or {}
    for abbr in (res.home, res.away):
        for p in lg.teams[abbr].roster:
            lookup[p.id] = p
            # Workload: a heavy game adds to it, a week without snaps takes most of it away
            w = wear.get(p.id)
            p.load = sub.update_load(p.load, w, p.position) if w is not None else sub.rest_load(p.load)
    res.wear = None                         # not kept in the saved results
    for abbr in (res.home, res.away):
        opp = res.opponent(abbr)
        mine, theirs = res.score_of(abbr), res.score_of(opp)
        outcome = "W" if mine > theirs else "L" if mine < theirs else "T"
        result = f"{outcome} {mine}-{theirs}" + (" OT" if res.overtime else "")
        wk = res.playoff or f"Wk {res.week}"
        for p in lg.teams[abbr].roster:
            line = res.player_stats.get(p.id)
            if line is None:
                continue
            merge(p.playoff_stats if playoff else p.season_stats, line)
            p.game_log.append((wk, opp, abbr == res.home, result, Counter(line)))
            benching.record(p, line)          # what his staff saw on tape
    for abbr, pid, rid in getattr(res, "benched", ()):
        p, r = lookup.get(pid), lookup.get(rid)
        if p is not None and r is not None:
            lg.add_news("Depth Chart", f"The {lg.teams[abbr].name} benched QB {p.name} during their game against "
                                       f"the {lg.teams[res.opponent(abbr)].name}; {r.name} finished it.", abbr)
    left = max(0, len(lg.schedule) - lg.week - 1) if not playoff else 0
    for pid, name, abbr, inj_name, weeks in res.injuries:
        p = lookup.get(pid)
        if p is None or p.injury is None:
            continue
        inj = p.injury
        inj["new"] = True
        inj["year"] = lg.year
        if weeks <= 0:
            continue                        # a knock: nothing to record
        inj["season_ending"] = inj.get("tier") == "season" or weeks > left + (4 if not playoff else 3)
        p.injury_history.append((lg.year, inj_name, weeks))
        inj_mod.add_recurrence(p, inj)
        if abbr == lg.user_abbr or p.ca >= 150:
            tier = inj_mod.TIER_LABEL.get(inj.get("tier"), "")
            lg.add_news("Injury", f"{p.name} ({p.position}, {abbr}): {inj_name.lower()} "
                                  f"({tier.lower()}), {inj_mod.estimate_text(inj)}", abbr)


def clear_injury(lg, team, p, quiet=False):
    """Medically cleared: the return period starts, and a serious injury may leave a mark."""
    inj = p.injury
    p.injury = None
    if not inj:
        return
    inj_mod.start_return(p, inj)
    changes = inj_mod.apply_lasting_damage(p, inj)
    if lg is None or team is None:
        return
    user = team.abbr == lg.user_abbr
    if changes and (user or p.ca >= 140):
        lg.add_news("Injury", f"{p.name} ({p.position}, {team.abbr}) is back from his "
                              f"{inj.get('name', 'injury').lower()}, but the medical staff fear it has "
                              f"cost him some of his athleticism for good.", team.abbr)
    elif user and p.ca >= 110 and not quiet:
        more = (" He will be eased back in." if p.recovery and p.recovery.get("limited") else "")
        lg.add_news("Injury", f"{p.name} ({p.position}) has been cleared to play.{more}", team.abbr)


def injury_week(lg, team, p):
    """One week for one player: the return period, recurrence fading, the injury clock."""
    inj_mod.week_passed(p)
    inj_mod.fade_recurrence(p)
    if not p.injury:
        return
    what = inj_mod.weekly_progress(p)
    if what == "cleared":
        clear_injury(lg, team, p)
    elif team is None:
        return
    elif what == "setback" and (team.abbr == lg.user_abbr or p.ca >= 150):
        lg.add_news("Injury", f"{p.name} ({p.position}, {team.abbr}) has suffered a setback in his "
                              f"recovery from a {p.injury['name'].lower()}: {p.injury['weeks']} more "
                              f"week{'s' if p.injury['weeks'] != 1 else ''}.", team.abbr)
    elif what == "ahead" and team.abbr == lg.user_abbr and p.ca >= 110:
        lg.add_news("Injury", f"{p.name} ({p.position}) is ahead of schedule in his recovery.", team.abbr)


def _post_week(lg, results):
    # Teams on a bye rest
    played = {a for r in results for a in (r.home, r.away)}
    for team in lg.teams.values():
        if team.abbr not in played:
            for p in team.roster:
                p.load = sub.rest_load(p.load)
    # Injury clock and return periods
    for team in lg.teams.values():
        for p in team.roster:
            injury_week(lg, team, p)
    for p in lg.free_agents:
        if p.injury or p.recovery:
            injury_week(lg, None, p)

    # Morale
    for res in results:
        for abbr in (res.home, res.away):
            won = res.winner == abbr
            lost = res.winner is not None and not won
            team = lg.teams[abbr]
            starters = res.starters
            away = getattr(res, "slot_snaps", None) or {}
            for p in team.roster:
                d = (2 if won else -2 if lost else 0)
                if p.id in starters:
                    d += 1
                elif p.ca >= 130 and not p.is_injured:
                    d -= 2          # good player not playing
                temper = p.hidden.get("temperament", 50)
                d *= 1.3 - temper / 100.0 * 0.6
                elsewhere = away.get(p.id)
                if elsewhere and sum(n for s, n in elsewhere.items() if s != p.position) >= 10:
                    d += fit.snaps_mood(p)          # how he feels about playing out of position
                p.morale = int(max(1, min(100, p.morale + d + (65 - p.morale) * 0.05)))

    _position_learning(lg, results)
    _performance_news(lg, results)
    rivalry.after_games(lg, results)
    records_mod.season_record_news(lg)
    season_form.weekly_news(lg)
    nego.weekly_holdouts(lg)
    potw = []
    for yr, wk, award, pid, name, pos, abbr, text in awards_mod.player_of_the_week(lg, results):
        potw.append(pid)
        if abbr == lg.user_abbr or award.startswith("Offensive"):
            lg.add_news("Awards", f"{award} (week {wk + 1}): {name} ({pos}, {abbr}) — {text}", abbr)
    reputation.weekly(lg, results, potw)          # fame from this week's games
    reputation.weekly_incidents(lg)
    locker_room.weekly(lg, results)               # the room's mood, lost jobs, events
    coaching.weekly(lg, results)                  # buy-in, coach and GM, job security, in-season firings
    if lg.week + 1 == 9:
        _midseason_development(lg)
    staff_mod.weekly_scouting(lg)
    if lg.user_abbr:
        mine = next((r for r in results if lg.user_abbr in (r.home, r.away)), None)
        staff_mod.weekly_confidence(lg, mine)
    fa.in_season_moves(lg)
    import market
    market.weekly(lg)
    for team in lg.teams.values():
        if not fo.staff_runs(lg, team):
            continue
        if fa.active_count(team) > settings["roster_size"]:
            fa.ai_cutdown(lg, team, settings["roster_size"])
        elif fa.active_count(team) < settings["roster_size"]:
            rr.fill_active_roster(lg, team)
    fo.weekly_depth_all(lg)


def _position_learning(lg, results, teams=None):
    """Players listed away from their own position learn it from the week's reps and snaps."""
    snaps = {}
    for res in results:
        for pid, d in (getattr(res, "slot_snaps", None) or {}).items():
            mine = snaps.setdefault(pid, {})
            for slot, n in d.items():
                mine[slot] = mine.get(slot, 0) + n
    for team in (teams if teams is not None else lg.teams.values()):
        fit.weekly_learning(team, snaps, lg.year)


def _performance_news(lg, results):
    items = []
    for res in results:
        for pid, line in res.player_stats.items():
            name, pos, abbr, _ = res.player_meta[pid]
            score = 0
            text = None
            if line["pass_yds"] >= 360 or line["pass_td"] >= 4:
                score = line["pass_yds"] / 4 + line["pass_td"] * 25
                text = f"{name} threw for {line['pass_yds']} yards and {line['pass_td']} TD"
            elif line["rush_yds"] >= 150:
                score = line["rush_yds"]
                text = f"{name} ran for {line['rush_yds']} yards"
            elif line["rec_yds"] >= 150:
                score = line["rec_yds"]
                text = f"{name} caught {line['rec']} passes for {line['rec_yds']} yards"
            elif line["sacks"] >= 3:
                score = line["sacks"] * 50
                text = f"{name} recorded {line['sacks']:g} sacks"
            elif line["def_int"] >= 2:
                score = line["def_int"] * 70
                text = f"{name} intercepted {line['def_int']} passes"
            if text:
                opp = res.opponent(abbr)
                items.append((score + (500 if abbr == lg.user_abbr else 0),
                              f"{text} ({abbr} vs {opp}, {res.summary()})", abbr))
    items.sort(reverse=True)
    for _, text, abbr in items[:4]:
        lg.add_news("Performance", text, abbr)


# ── Playoffs ──────────────────────────────────────────────────────────────────

def begin_playoffs(lg):
    waivers.run(lg)
    n = settings["playoff_teams"]
    lg.phase = "playoffs"
    lg.playoff_round = 0
    lg.playoff_rested = []
    lg.playoff_exit = {a: -1 for a in lg.teams}
    lg.playoff_seeds = {}
    lg.playoff_alive = {}
    for conf in lg.structure:
        seeds = lg.conference_seeds(conf, n)
        lg.playoff_seeds[conf] = seeds
        lg.playoff_alive[conf] = list(seeds)
        for a in seeds:
            lg.playoff_exit[a] = 0
            lg.teams[a].playoff_apps += 1
    user = lg.user_abbr
    if user:
        made = any(user in s for s in lg.playoff_seeds.values())
        seed = next((s.index(user) + 1 for s in lg.playoff_seeds.values() if user in s), None)
        lg.add_news("League", f"The playoff field is set." + (
            f" {lg.teams[user].full_name} are the #{seed} seed." if made else
            f" {lg.teams[user].full_name} missed the playoffs."), user)


def playoff_round_name(lg):
    alive = [len(v) for v in lg.playoff_alive.values()]
    if all(a <= 1 for a in alive):
        return "Championship Game"
    remaining = max(1, math.ceil(math.log2(max(alive))))
    names = {1: "Conference Championship", 2: "Divisional Round", 3: "Wild Card Round"}
    return names.get(remaining, "Wild Card Round")


def _seed_index(lg, abbr):
    for conf, seeds in lg.playoff_seeds.items():
        if abbr in seeds:
            return seeds.index(abbr)
    return 99


def playoff_pairs(lg):
    """[(home, away)] of the round about to be played, worked out as play_playoff_round does. Changes nothing."""
    if lg.phase != "playoffs":
        return []
    if playoff_round_name(lg) == "Championship Game":
        pair = [v[0] for v in lg.playoff_alive.values() if v][:2]
        if len(pair) < 2:
            return []
        pair.sort(key=lambda a: lg.standings[a].sort_key(), reverse=True)
        return [tuple(pair)]
    out = []
    for alive in lg.playoff_alive.values():
        alive = sorted(alive, key=lambda a: _seed_index(lg, a))
        count = len(alive)
        if count > 1:
            pow2 = 1 << (count.bit_length() - 1)
            playing = alive if count == pow2 else alive[count - 2 * (count - pow2):]
            out += [(playing[i], playing[-1 - i]) for i in range(len(playing) // 2)]
    return out


def play_playoff_round(lg):
    if lg.phase != "playoffs":
        return []
    name = playoff_round_name(lg)
    results = []
    if name == "Championship Game":
        finalists = [v[0] for v in lg.playoff_alive.values() if v]
        a, b = finalists[0], finalists[1]
        home, away = (a, b) if lg.standings[a].sort_key() >= lg.standings[b].sort_key() else (b, a)
        fo.game_week_prep(lg, [home, away], playoff=True)
        res = simulate_game(lg.teams[home], lg.teams[away], week=99, season=lg.year,
                            playoff=name, neutral=True, rules=lg.rules,
                            diagrams=lg.user_abbr in (home, away), **_staff_args(lg, home, away),
                            venue=crowd.venue(lg, home, away, playoff=True, neutral=True),
                            officials=officials.game(officials.playoff_crew(lg, final=True), playoff=True))
        _apply_game(lg, res, playoff=True)
        fo.end_gameday(lg, [home, away])
        results.append(res)
        lg.playoff_results[name] = results
        rivalry.after_games(lg, results)
        champ = res.winner
        runner = res.loser
        lg.champion = champ
        lg.playoff_exit[champ] = 9
        lg.playoff_exit[runner] = 8
        lg.teams[champ].titles += 1
        lg.teams[champ].coach.titles += 1
        lg.add_news("Championship", f"The {lg.teams[champ].full_name} are {lg.year} champions! "
                                    f"({res.summary()})", champ)
        for p in lg.teams[champ].roster:
            p.awards.append((lg.year, "Champion"))
            p.reputation = min(100, p.reputation + 3)
        end_season(lg)
        return results

    lg.playoff_round += 1
    fo.game_week_prep(lg, [a for alive in lg.playoff_alive.values() for a in alive], playoff=True)
    for conf, alive in lg.playoff_alive.items():
        alive.sort(key=lambda a: _seed_index(lg, a))
        count = len(alive)
        if count <= 1:
            continue
        pow2 = 1 << (count.bit_length() - 1)
        playing = alive if count == pow2 else alive[count - 2 * (count - pow2):]
        pairs = [(playing[i], playing[-1 - i]) for i in range(len(playing) // 2)]
        for hi, lo in pairs:
            res = simulate_game(lg.teams[hi], lg.teams[lo], week=90 + lg.playoff_round,
                                season=lg.year, playoff=name, rules=lg.rules,
                                diagrams=lg.user_abbr in (hi, lo), **_staff_args(lg, hi, lo),
                                venue=crowd.venue(lg, hi, lo, playoff=True),
                                officials=officials.game(officials.playoff_crew(lg), playoff=True))
            _apply_game(lg, res, playoff=True)
            results.append(res)
            loser = res.loser
            alive.remove(loser)
            lg.playoff_exit[loser] = lg.playoff_round
            if name == "Conference Championship":
                lg.teams[res.winner].conf_titles += 1
    fo.end_gameday(lg, list(lg.teams))
    played = {a for r in results for a in (r.home, r.away)}
    lg.playoff_rested = []                   # off a bye next round (crowd.rested)
    for alive in lg.playoff_alive.values():
        for a in alive:
            if a not in played:              # a first-round bye
                lg.playoff_rested.append(a)
                for p in lg.teams[a].roster:
                    p.load = sub.rest_load(p.load)
    _post_playoff_injuries(lg)              # once per round, not once per conference
    _position_learning(lg, results, [lg.teams[a] for r in results for a in (r.home, r.away)])
    lg.playoff_results[name] = results
    rivalry.after_games(lg, results)
    if lg.user_abbr:
        for res in results:
            if lg.user_abbr in (res.home, res.away):
                won = res.winner == lg.user_abbr
                lg.add_news("Playoffs", f"{name}: {res.summary()} — "
                                        f"{'advance!' if won else 'season over.'}", lg.user_abbr)
    return results


def _post_playoff_injuries(lg):
    for team in lg.teams.values():
        for p in team.roster:
            injury_week(lg, team, p)


# ── End of season ─────────────────────────────────────────────────────────────

def end_season(lg):
    year = lg.year
    regular = [g for w in sorted(lg.results) for g in lg.results[w]]
    avgs = eras.season_averages(regular)
    lg.season_trends[year] = avgs

    aw = awards_mod.compute(lg)
    awards_mod.apply(lg, aw)
    lg.awards_this_season = aw

    # Division titles & last-season ranks (for next year's schedule)
    for conf, divs in lg.structure.items():
        for div in divs:
            ds = lg.division_standings(conf, div)
            lg.teams[ds[0].abbr].division_titles += 1
            for i, r in enumerate(ds):
                lg.last_ranks[r.abbr] = i

    # League leaders for the history book
    leaders = {}
    players = [(p, t) for t in lg.teams.values() for p in t.roster]
    for key, label in [("pass_yds", "Passing Yards"), ("pass_td", "Passing TD"),
                       ("rush_yds", "Rushing Yards"), ("rush_td", "Rushing TD"),
                       ("rec", "Receptions"), ("rec_yds", "Receiving Yards"),
                       ("rec_td", "Receiving TD"), ("sacks", "Sacks"),
                       ("def_int", "Interceptions")]:
        if players:
            p, t = max(players, key=lambda pt: pt[0].season_stats[key])
            leaders[label] = (p.name, t.abbr, p.season_stats[key], p.id)

    best = max(lg.standings.values(), key=lambda r: r.sort_key())
    runner = next((a for a, v in lg.playoff_exit.items() if v == 8), None)
    entry = {
        "year": year,
        "champion": lg.champion,
        "runner_up": runner,
        "best_record": (best.abbr, best.wlt()),
        "awards": aw,
        "averages": avgs,
        "era": eras.era_label(avgs),
        "leaders": leaders,
        "standings": {a: (r.w, r.l, r.t, r.pf, r.pa) for a, r in lg.standings.items()},
        "pipeline": dict(lg.pipeline),
        "schemes": Counter(t.coach.off_scheme for t in lg.teams.values()),
    }
    lg.history.append(entry)
    identity.record_season(lg, regular)            # what each club was this season, and its traditions

    # Team & coach histories
    for team in lg.teams.values():
        rec = lg.standings[team.abbr]
        ex = lg.playoff_exit.get(team.abbr, -1)
        result = {-1: "Missed playoffs", 0: "Lost Wild Card", 1: "Lost Wild Card",
                  2: "Lost Divisional", 3: "Lost Conference", 8: "Lost Championship",
                  9: "Champions"}.get(ex, "Playoffs")
        if ex in (1, 2, 3):
            n_rounds = lg.playoff_round
            result = {n_rounds - 2: "Lost Wild Card", n_rounds - 1: "Lost Divisional",
                      n_rounds: "Lost Conference"}.get(ex, "Playoffs")
        team.history.append({"year": year, "w": rec.w, "l": rec.l, "t": rec.t,
                             "pf": rec.pf, "pa": rec.pa, "result": result,
                             "coach": team.coach.name, "exit": ex})
        c = team.coach
        w, l, t = coaching.credit_season(team, rec)     # an interim coach is credited with his own games
        c.career_wins += w
        c.career_losses += l
        c.career_ties += t
        c.seasons += 1
        c.team_seasons += 1
        c.history.append((year, team.abbr, w, l, t, result))
        pct = (w + 0.5 * t) / (w + l + t) if w + l + t else 0.5
        c.reputation = int(max(1, min(100, c.reputation + (pct - 0.5) * 12
                                      + (6 if ex >= 2 else 0) + (10 if ex == 9 else 0))))

    # Archive player seasons
    for team in lg.teams.values():
        for p in team.roster:
            _archive(lg, p, team.abbr)
    for p in lg.free_agents:
        if p.season_stats["gp"] or p.playoff_stats["gp"]:
            _archive(lg, p, "FA")
        p.last_season_gp = p.season_stats["gp"]
        p.last_season_gs = p.season_stats["gs"]
        p.last_season_snaps = p.season_stats["off_snaps"] + p.season_stats["def_snaps"]

    _update_reputations(lg)
    struggles = coaching.power_struggles(lg)        # broken coach-GM relationships reach the owner
    for text in officials.season_end(lg):
        lg.add_news("League", text, None)
    fo.review_trades(lg)                            # GMs look back on their trades
    for abbr, text in rivalry.season_end(lg):
        lg.add_news("Rivalry", text, abbr)
    fo.season_end(lg)
    _coaching_carousel(lg, struggles)
    coaching.power_shifts(lg)                       # the final say over the roster changes hands
    _user_coach_review(lg)

    _season_evaluations(lg)

    # Contracts tick down
    tenders.record_salaries(lg)
    revenue.close_year(lg)              # book the money, set next season's cap, roll unused room over
    lg.expiring = []
    for team in lg.teams.values():
        for p in team.roster:
            if p.contract:
                nego.tick(p.contract)
                tenders.clear(p)
                p.contract["years"] -= 1
                if p.contract["years"] <= 0:
                    lg.expiring.append(p.id)
                    p.contract_year = lg.year

    rr.season_end_ps(lg)
    for team in lg.teams.values():
        rr.clear_ir(team)
    rr.prune_old(lg)
    fo.update_plans(lg)
    eras.evolve(lg)
    committee.record_season_injuries(lg, regular)
    committee.review(lg)
    if not lg.draft_class:
        draft_mod.generate_class(lg)
    staff_mod.combine_bump(lg)
    homework.judge_arguments(lg)
    draft_mod.compute_order(lg)
    staff_mod.staff_offseason(lg)
    lg.gm_review = staff_mod.season_review(lg)
    import draft_classes
    draft_classes.judge(lg)             # how the classes of years ago have turned out
    lg.phase = "season_end"
    homework.combine_week(lg)           # CPU clubs draw up their lists of visits


def _season_evaluations(lg):
    """
    How well each player produced relative to his ability this season, as
    percentiles within his position. Feeds development (outplaying your
    rating builds confidence and earns reps; underperforming does the opposite).
    """
    from awards import off_score, def_score, position_score
    from stats import total_tackles  # noqa: F401  (kept for clarity of def_score inputs)
    team_ol = {}
    for t in lg.teams.values():
        ts = [g.team_stats[t.abbr] for g in lg.team_results(t.abbr)]
        att = sum(x["rush_att"] for x in ts) or 1
        drop = sum(x["pass_att"] + x["sacked"] for x in ts) or 1
        team_ol[t.abbr] = sum(x["rush_yds"] for x in ts) / att * 10 - sum(x["sacked"] for x in ts) / drop * 120
    groups = {}
    for t in lg.teams.values():
        for p in t.roster:
            s = p.season_stats
            if s["gp"] < 4:
                continue
            if p.position in ("OT", "IOL", "FB"):
                prod = team_ol[t.abbr] * (0.4 + 0.6 * min(1.0, s["gs"] / 12.0))
            elif p.position in ("K", "P"):
                prod = position_score(p, lg) - p.ca * 0.2
            elif p.position in ("DT", "EDGE", "LB", "CB", "S"):
                prod = def_score(s)
            else:
                prod = off_score(s, p.position)
            groups.setdefault(p.position, []).append((p, prod))
    for pos, items in groups.items():
        n = len(items)
        if n < 3:
            continue
        by_prod = sorted(items, key=lambda x: x[1])
        by_ca = sorted(items, key=lambda x: x[0].ca)
        rank_p = {id(x[0]): i / (n - 1) for i, x in enumerate(by_prod)}
        rank_c = {id(x[0]): i / (n - 1) for i, x in enumerate(by_ca)}
        for p, _ in items:
            p.season_eval = {"year": lg.year, "prod_pct": rank_p[id(p)], "ca_pct": rank_c[id(p)]}


def _midseason_development(lg):
    from development import midseason
    for team in lg.teams.values():
        for p in team.roster:
            d = midseason(p, team, lg.year)
            if d and team.abbr == lg.user_abbr and abs(d) >= 3:
                from ratings import ovr_from_ca
                verb = "has taken a step forward" if d > 0 else "has regressed"
                lg.add_news("Development", f"{p.name} ({p.position}) {verb} at mid-season "
                                           f"(now {p.ovr} OVR).", team.abbr)


def _archive(lg, p, abbr):
    s = p.season_stats
    p.career[lg.year] = {"team": abbr, "stats": Counter(s), "playoffs": Counter(p.playoff_stats),
                         "ca": p.ca, "age": p.age}
    p.ca_history[lg.year] = p.ca
    p.last_season_gp = s["gp"]
    p.last_season_gs = s["gs"]
    p.last_season_snaps = s["off_snaps"] + s["def_snaps"]
    p.years_pro += 1


def _update_reputations(lg):
    reputation.season_end(lg)
    reputation.fan_support_season(lg)
    for abbr, text in crowd.season_end(lg):     # home crowds follow what their fans have seen
        lg.add_news("League", text, abbr)


def _coaching_carousel(lg, struggles=()):
    hot = settings["coach_hot_seat"]
    # Recent success leaders: their trees supply new coaches
    def recent_pct(t):
        h = t.history[-3:]
        g = sum(x["w"] + x["l"] + x["t"] for x in h)
        return sum(x["w"] + 0.5 * x["t"] for x in h) / g if g else 0.5
    elite = sorted(lg.teams.values(), key=lambda t: -(recent_pct(t) + t.titles * 0.02))[:8]

    for team in lg.teams.values():
        if team.abbr == lg.user_abbr:
            continue
        c = team.coach
        rec = lg.standings[team.abbr]
        if getattr(c, "interim", False):
            # The interim coach's audition is over
            if coaching.interim_decision(lg, team):
                c.interim = False
                lg.add_news("Coaching", f"{team.full_name} keep interim head coach {c.name} "
                                        f"({c.record_str} in charge) as their permanent head coach.", team.abbr)
                continue
            lg.add_news("Coaching", f"{team.full_name} will not keep interim head coach {c.name}; "
                                    f"the search for a new coach begins.", team.abbr)
            c.team_seasons = 0
            c.interim = False
            coaching.note_departure(lg, team, c)
            hire_coach(lg, team, elite)
            if c.age < 64:                      # only now: a club doesn't rehire the man it just let go
                lg.coach_pool.append(c)
            continue
        recent_playoffs = sum(1 for h in team.history[-3:] if h["exit"] >= 0)
        known = min(3, len(team.history)) / 3.0      # a new league: how much of "three years without the playoffs" is known
        p_fire = 0.0
        if rec.pct < 0.30 and c.team_seasons >= 2:
            p_fire = 0.65
        elif rec.pct < 0.42 and c.team_seasons >= 3 and recent_playoffs == 0:
            p_fire = 0.45 * known
        elif rec.pct < 0.50 and c.team_seasons >= 5 and recent_playoffs == 0:
            p_fire = 0.30 * known
        p_fire *= hot * fo.owner_coach_patience(team, lg.year) * coaching.fire_chance_mult(lg, team)
        g = fo.gm_of(team)
        new_gm = g is not None and g.seasons == 0 and c.team_seasons >= 1 and random.random() < 0.30 * hot
        if new_gm:
            p_fire = 1.0                 # the new general manager brings in his own coach
        lost_struggle = team.abbr in struggles
        if lost_struggle:
            p_fire = 1.0
        retiring = c.age >= 68 or (c.age >= 63 and random.random() < 0.3)
        if not retiring and random.random() >= p_fire:
            continue
        if retiring:
            lg.add_news("Coaching", f"{team.full_name} head coach {c.name} retires "
                                    f"({c.record_str} career).", team.abbr)
        else:
            why = (f" New GM {g.name} wants his own man." if new_gm and not lost_struggle else
                   " He lost a power struggle with the front office." if lost_struggle else
                   " He had lost the locker room." if coaching.buy_in(team) < coaching.LOST_ROOM else "")
            lg.add_news("Coaching", f"{team.full_name} fire head coach {c.name} after a "
                                    f"{rec.wlt()} season.{why}", team.abbr)
            c.team_seasons = 0
            c.fired_year = lg.year
        coaching.note_departure(lg, team, c)
        hire_coach(lg, team, elite)
        if not retiring and c.age < 64:
            lg.coach_pool.append(c)

    lg.coach_pool = sorted(lg.coach_pool, key=lambda c: -c.overall)[:20]


def _user_coach_review(lg):
    """Your head coach decides whether he still wants to work for you."""
    name = coaching.user_coach_leaves(lg)
    if name is None:
        return
    team = lg.user_team
    c = team.coach
    c.team_seasons = 0
    coaching.note_departure(lg, team, c)
    hire_coach(lg, team)
    coaching.new_coach(lg, team, hired_by="club")       # not your pick: no credit for hiring him
    if c.age < 64:
        lg.coach_pool.append(c)
    lg.add_news("Coaching", f"Head coach {name} has stepped down, saying he and the front office no longer see "
                            f"the game the same way. The club has hired {team.coach.name} to replace him; "
                            f"you can change that under Staff.", team.abbr)


def innovator_coach(lg):
    """
    A coach whose ideas counter whatever the league is doing. When everyone
    throws, defenses go two-high and light boxes invite the run game back;
    when everyone runs, offenses that spread it out find space.
    """
    from coach import OFFENSIVE_SCHEMES, DEFENSIVE_SCHEMES
    coaches = [t.coach for t in lg.teams.values()]
    two_high = sum(c.tendencies.get("two_high", 0.5) for c in coaches) / len(coaches)
    last = lg.history[-1]["averages"] if lg.history and lg.history[-1].get("averages") else {}
    pass_rate = last.get("pass_rate", 57.0)
    off_w = {k: 1.0 for k in OFFENSIVE_SCHEMES}
    off_w.update({"Wing-T": 0.3, "Flexbone": 0.2})
    if two_high > 0.55:
        for k in ("Zone Run", "Power Run", "Pistol", "Wide Zone"):
            off_w[k] = 3.0
        off_w["Wing-T"], off_w["Flexbone"] = 0.8, 0.5
    elif two_high < 0.42:
        for k in ("Air Coryell", "Run and Shoot", "Air Raid", "Veer and Shoot"):
            off_w[k] = 2.5
    def_w = {k: 1.0 for k in DEFENSIVE_SCHEMES}
    if pass_rate > 59.5:
        for k in ("Two-High Match", "Tampa 2", "Cover 3", "Three-High", "Sim Pressure"):
            def_w[k] = 3.0
    elif pass_rate < 53:
        for k in ("46 Blitz", "4-3 Over", "Press Man", "Wide 9 Attack"):
            def_w[k] = 3.0
    c = generate_coach(quality=random.uniform(10, 15))
    c.age = random.randint(34, 48)
    c.off_scheme = random.choices(list(off_w), weights=list(off_w.values()))[0]
    c.def_scheme = random.choices(list(def_w), weights=list(def_w.values()))[0]
    c.set_tendencies()
    return c


def hire_coach(lg, team, elite=None):
    """
    The club interviews a slate of candidates - an up-and-coming innovator, a
    disciple of a winning coach (or a hot coordinator), a retread from the
    pool, a first-timer - and the GM picks the one who best fits his plan and
    philosophy (a rebuild wants a teacher who plays young players, a contender
    a proven game-day coach, an analytics GM an aggressive 4th-down caller).
    Puts the new man in charge and returns him.
    """
    if elite is None:
        elite = sorted(lg.teams.values(), key=lambda t: -lg.standings[t.abbr].pct)[:8]
    slate = []                       # (coach, how, prior, kind, extra)
    slate.append((innovator_coach(lg), "an up-and-coming innovator", 0.25, "innovator", None))
    src = random.choice([t for t in elite if t is not team] or elite)
    tree = hire_from_tree(src.coach, src.abbr)
    tree.tendencies["aggression"] = max(0.0, min(1.0, src.coach.tendencies.get(
        "aggression", 0.5) + random.gauss(0, 0.1)))
    slate.append((tree, f"from the {src.coach.name} coaching tree ({src.abbr}, {src.coach.off_scheme})",
                  0.22, "tree", None))
    if random.random() < 0.5:
        promo = staff_mod.peek_coordinator(lg, team)
        if promo is not None:
            psrc, m = promo
            pc = hire_from_tree(psrc.coach, psrc.abbr)
            pc.name, pc.age = m.name, m.age
            side = "offense" if m.role == "OC" else "defense"
            pc.ratings[side] = max(pc.ratings[side], m.r("tactics"))
            pc.ratings["development"] = m.r("teaching")
            pc.ratings["motivation"] = m.r("motivation")
            coordinators.promoted(pc, m)                    # he brings what he taught as a coordinator
            slate.append((pc, f"promoted from {psrc.abbr} {m.title.lower()} ({psrc.coach.off_scheme} tree)",
                          0.22, "promo", promo))
    if lg.coach_pool:
        best = max(lg.coach_pool, key=lambda c: c.overall + c.reputation / 10 + random.uniform(0, 3))
        slate.append((best, f"(previously {best.record_str})", 0.10, "pool", None))
    first = generate_coach(quality=random.uniform(8, 14))
    first.age = random.randint(35, 52)
    slate.append((first, "a first-time head coach", 0.12, "first", None))

    def score(entry):
        coach, _, prior, _, _ = entry
        return (fo.coach_fit(lg, team, coach) + prior * 10 + coaching.pendulum(team, coach)
                + identity.hire_appeal(team, coach) + random.gauss(0, 1.6))
    new, how, _, kind, extra = max(slate, key=score)
    if kind == "pool":
        lg.coach_pool.remove(new)
    elif kind == "promo":
        staff_mod.take_coordinator(lg, *extra)
    new.team_seasons = 0
    new.interim = False
    fo.coach_youth_trust(new)
    lg.add_news("Coaching", f"{team.full_name} hire {new.name} as head coach — {how}. "
                            f"Scheme: {new.off_scheme} / {new.def_scheme}. {fo.coach_style(new)}.", team.abbr)
    team.coach = new
    coaching.after_hire(lg, team)
    coaching.new_coach(lg, team)
    return new


# ── Offseason ─────────────────────────────────────────────────────────────────

def process_retirements(lg):
    retired_now = []
    for team in lg.teams.values():
        for p in list(team.roster):
            if p.id in lg.expiring and p.age >= 30:
                chance = retirement_chance(p) * 1.15
            else:
                chance = retirement_chance(p)
            if random.random() < chance:
                team.remove_player(p)
                _retire(lg, p, team.abbr)
                retired_now.append((p, team.abbr))
    for p in list(lg.free_agents):
        if random.random() < retirement_chance(p, unsigned=True):
            lg.free_agents.remove(p)
            _retire(lg, p, None)
            retired_now.append((p, None))
    lg.expiring = [pid for pid in lg.expiring if lg.find_player(pid) and
                   not lg.find_player(pid).retired]
    return retired_now


def hof_score(p):
    score = 0.0
    for yr, award in p.awards:
        score += {"MVP": 25, "Offensive Player of the Year": 12,
                  "Defensive Player of the Year": 12, "All-Pro": 8,
                  "Offensive Rookie of the Year": 3, "Defensive Rookie of the Year": 3,
                  "Champion": 2}.get(award, 0)
    tot = Counter()
    for season in p.career.values():
        tot.update(season["stats"])
    score += tot["pass_yds"] / 1000 * 1.0 + tot["pass_td"] * 0.15
    score += tot["rush_yds"] / 1000 * 3.0 + tot["rush_td"] * 0.3
    score += tot["rec_yds"] / 1000 * 2.6 + tot["rec_td"] * 0.3
    score += tot["sacks"] * 0.45 + tot["def_int"] * 0.8 + tot["ff"] * 0.4
    score += tot["fgm"] * 0.06
    return score


def _retire(lg, p, abbr):
    p.retired = True
    p.retired_year = lg.year
    p.contract = None
    p.team = None
    p.game_log = []
    p.injury = None
    games = sum(s["stats"]["gp"] for s in p.career.values())
    hof = hof_score(p)
    if hof >= 62:
        p.hall_of_fame = True
        lg.hall_of_fame.append((lg.year, p))
        lg.add_news("Hall of Fame", f"{p.name} ({p.position}) retires as a Hall of Famer "
                                    f"after {len(p.career)} seasons.", abbr)
    if games >= 24 or p.awards or p.hall_of_fame:
        lg.retired.append(p)
        if p.reputation >= 55 or abbr == lg.user_abbr:
            if not p.hall_of_fame:
                lg.add_news("Retirement", f"{p.name} ({p.position}{', ' + abbr if abbr else ''}) "
                                          f"retires after {len(p.career)} seasons.", abbr)
    if len(lg.retired) > 4000:
        lg.retired.sort(key=lambda x: -(hof_score(x) + len(x.career)))
        lg.retired = lg.retired[:3000]


def finalize_resign(lg):
    """End of the re-signing window: AI teams decide; unsigned players hit the market."""
    for team in lg.teams.values():
        if team.abbr == lg.user_abbr:
            for p in list(team.roster):
                if p.contract and p.contract["years"] <= 0:
                    team.remove_player(p)
                    p.contract = None
                    p.fa_origin = (team.abbr, lg.year)
                    rivalry.note_left(lg, team.abbr, p, "walk")
                    lg.free_agents.append(p)
                    lg.add_transaction(f"{p.position} {p.name} left {team.abbr} in free agency")
        else:
            fo.cut_casualties(lg, team)
            fo.make_room(lg, team)
            tenders.ai_tenders(lg, team)
            fa.ai_resign(lg, team)
            fa.ai_extensions(lg, team)
            tenders.ai_options(lg, team)
    lg.expiring = []


def _open_draft(lg):
    lg.phase = "draft"
    import market
    market.offseason(lg, "draft")
    homework.draft_day(lg)
    import draft_classes
    known = draft_classes.named_after(lg, lg.year + 1)
    lg.add_news("Draft", f"The {lg.year + 1} draft is about to begin"
                         + (f": {draft_classes._mid(known)}, as scouts call it." if known else "."))


def _open_camp(lg):
    """The last free agents find jobs, then training camp."""
    for team in lg.teams.values():
        if team.abbr != lg.user_abbr:
            fo.get_under_cap(lg, team)              # the draft class has to fit too
    bidding.late_market(lg)
    for team in lg.teams.values():
        if team.abbr != lg.user_abbr:
            fa.ai_fill_minimums(lg, team)
    tenders.camp_opens(lg)
    lg.phase = "preseason"
    lg.negotiations = {}
    held = nego.start_holdouts(lg)
    mine = [p for t, p in held if t.abbr == lg.user_abbr]
    return "Training camp opens" + (" — " + ", ".join(p.name for p in mine) + " is holding out for a new contract."
                                    if mine else ".")


# ── The Continue button ───────────────────────────────────────────────────────

def advance(lg):
    """Move the league forward one step. Returns a short description."""
    msg = _advance(lg)
    shortlist_alerts(lg)
    return msg


def _advance(lg):
    ph = lg.phase
    if ph == "regular":
        wk = lg.week + 1
        play_week(lg)
        return f"Week {wk} complete."
    if ph == "playoffs":
        name = playoff_round_name(lg)
        play_playoff_round(lg)
        return f"{name} complete."
    if ph == "season_end":
        retired = process_retirements(lg)
        lg.phase = "resign"
        import market
        market.offseason(lg, "resign")
        return f"{len(retired)} players retired. Re-signing window is open."
    if ph == "resign":
        finalize_resign(lg)
        lg.phase = "free_agency"
        bidding.open_market(lg)
        return "Re-signing window closed. Free agency is open."
    if ph == "free_agency":
        while bidding.is_open(lg):
            bidding.next_round(lg)
        if bidding.draft_done(lg):                  # a save from when the draft came first
            return "Free agency winds down. " + _open_camp(lg)
        _open_draft(lg)
        return "Free agency winds down. Draft day!"
    if ph == "draft":
        draft_mod.finish_draft(lg)
        if lg.market_year != lg.year:               # ...or one made on that draft day: the market comes now
            lg.phase = "free_agency"
            bidding.open_market(lg)
            return "Draft complete. Free agency is open."
        return "Draft complete. " + _open_camp(lg)
    if ph == "preseason":
        start_new_season(lg)
        return f"The {lg.year} season begins."
    return ""


# ── Quality of life: shortlist alerts and sim stop conditions ────────────────

def shortlist_alerts(lg):
    """News for the user when a shortlisted player changes team, hits free agency or gets hurt."""
    ids = getattr(lg, "shortlist", None) or []
    if not ids:
        return
    state = getattr(lg, "shortlist_state", None) or {}
    by_id = {p.id: p for p in lg.all_players(include_fa=True)}
    user = lg.user_abbr
    for pid in list(ids):
        p = by_id.get(pid)
        if p is None:
            ids.remove(pid)
            state.pop(pid, None)
            continue
        now = (p.team, bool(p.injury and p.injury.get("weeks", 0) >= 2))
        before = state.get(pid)
        if before is not None and before != now:
            if before[0] != now[0]:
                if now[0] is None:
                    lg.add_news("Shortlist", f"{p.position} {p.name} (OVR {p.ovr}) is now a free agent.", user)
                elif now[0] == user:
                    pass
                else:
                    lg.add_news("Shortlist", f"{p.position} {p.name} has moved to {lg.teams[now[0]].full_name}.",
                                user)
            elif now[1] and not before[1]:
                lg.add_news("Shortlist", f"{p.position} {p.name} is injured ({p.injury['name']}, "
                                         f"{p.injury['weeks']} weeks).", user)
        state[pid] = now
    lg.shortlist_state = state


def toggle_shortlist(lg, pid):
    ids = getattr(lg, "shortlist", None)
    if ids is None:
        ids = lg.shortlist = []
    if pid in ids:
        ids.remove(pid)
        return False
    ids.append(pid)
    shortlist_alerts(lg)
    return True


def sim_snapshot(lg):
    """What a multi-week sim watches so it can stop when something needs the user."""
    team = lg.user_team
    hurt = set()
    if team is not None:
        for pos, players in team.starters().items():
            hurt.update(p.id for p in players)
    return {"offers": len(getattr(lg, "trade_offers", []) or []), "starters": hurt}


def sim_stop_reason(lg, snap):
    """Text explaining why a multi-week sim should stop now, or None."""
    team = lg.user_team
    if team is None:
        return None
    import vacation
    if vacation.active(lg):
        # away: the choice made at the start of the sim decides offers, and the staff covers injuries
        why = vacation.after_step(lg)
        if why or lg.vacation.get("staff"):
            return why
    elif settings["sim_stop_offer"] and len(getattr(lg, "trade_offers", []) or []) > snap["offers"]:
        o = lg.trade_offers[-1]
        return f"Stopped: {lg.teams[o['from']].full_name} have made you a trade offer (see Trades)."
    if lg.ps_bids and settings["sim_stop_offer"] and not vacation.active(lg):
        b = lg.ps_bids[0]
        p = lg.find_player(b["pid"])
        if p is not None:
            return (f"Stopped: the {lg.teams[b['from']].name} want to sign {p.position} {p.name} off your practice "
                    "squad (see Inbox).")
    if settings["sim_stop_injury"]:
        for p in team.roster:
            if p.id in snap["starters"] and p.injury and p.injury.get("weeks", 0) >= 3:
                return f"Stopped: starter {p.position} {p.name} is out ({p.injury['name']}, {p.injury['weeks']} weeks)."
    return None


def sim_to(lg, target, callback=None):
    """
    target: 'week:N', 'end_regular', 'end_playoffs', 'draft', 'next_season'
    """
    guard = 0
    while guard < 200:
        guard += 1
        ph = lg.phase
        if target.startswith("week:") and ph == "regular" and lg.week >= int(target[5:]) - 1:
            break
        if target == "end_regular" and ph != "regular":
            break
        if target == "end_playoffs" and ph not in ("regular", "playoffs"):
            break
        if target == "draft" and ph == "draft":
            break
        if target == "next_season" and ph == "regular" and lg.week == 0 and guard > 1:
            break
        if ph == "draft" and target != "next_season":
            break
        advance(lg)
        if callback:
            callback(lg)
