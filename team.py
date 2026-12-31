"""
team.py — teams, depth charts, team ratings and game plans.
"""
import math
import random

from ratings import (POSITIONS, ROSTER_TEMPLATE, ROSTER_MINIMUM, POSITION_VALUE,
                     stars_for)
from coach import Coach, motion_tendency
from position_fit import STARTERS, RETURN_SLOTS
import injuries as inj_mod
import packages
import scheme_ovr
from ratings import OVR_ANCHORS, OVR_SPREAD
import substitutions as sub
import benching
import reputation
import coaching
from packages import PACKAGE_SLOTS

# Auto sort's preference for a player's own position (CA points): someone out of
# position only goes ahead of a natural player when he is clearly better there
NATURAL_BONUS = 8.0
LEGS_DEPTH = 1.5        # depth points per form point of tired or fresh legs late in the season (legs.py)
SCHEME_DEPTH = 0.5      # share of a player's scheme OVR edge a CPU coach counts when ordering the depth chart
PASS_BASE = 0.553         # planned pass rate of a neutral coach
PASS_LEAN_SPREAD = 0.108  # pass-rate points per unit of the coach's pass lean (-1 run heavy .. +1 pass heavy)

# When a position runs dry (injuries), who can fill in
FALLBACK = {
    "QB": ["RB", "WR"], "RB": ["FB", "WR"], "FB": ["RB", "TE"],
    "WR": ["TE", "RB", "CB"], "TE": ["FB", "OT", "WR"], "OT": ["IOL", "DT"],
    "IOL": ["OT", "DT"], "DT": ["EDGE", "IOL"], "EDGE": ["DT", "LB"],
    "LB": ["EDGE", "S"], "CB": ["S", "WR"], "S": ["CB", "LB"],
    "K": ["P"], "P": ["K"],
}

# User tactic sliders (0-100, 50 = follow the coach's natural tendency)
TACTIC_SLIDERS = {
    "pass_run":     ("Run  ◄  Play Balance  ►  Pass",
                     "Shifts how often you throw on neutral downs"),
    "deep_short":   ("Short  ◄  Passing Depth  ►  Deep",
                     "Quick game vs. shots downfield"),
    "run_direction": ("Inside  ◄  Run Style  ►  Outside",
                      "Power/gap runs vs. outside zone and sweeps"),
    "tempo":        ("Slow  ◄  Tempo  ►  Hurry-up",
                     "Time between snaps (more or fewer plays per game)"),
    "rb_usage":     ("Bell-cow  ◄  Backfield  ►  Committee",
                     "Ride your lead back or rotate running backs"),
    "play_action":  ("Rarely  ◄  Play-Action & RPO  ►  Often",
                     "Fakes off the run game: play-action shots and run-pass options"),
    "trickery":     ("Never  ◄  Trick Plays  ►  Often",
                     "Flea-flickers, reverses, fake punts and fake field goals"),
    "aggression":   ("Conservative  ◄  4th Down / 2-pt  ►  Aggressive",
                     "Going for it on 4th down and two-point tries"),
    "qb_runs":      ("Never  ◄  Designed QB Runs  ►  Often",
                     "Option and designed quarterback runs"),
    "screens":      ("Rarely  ◄  Screen Game  ►  Often",
                     "Screens to backs and receivers"),
    "motion":       ("Rarely  ◄  Pre-Snap Motion  ►  Often",
                     "Jet, orbit and across motion and shifts: help the quarterback read the coverage "
                     "and set up jet sweeps and screens, at a small risk of illegal-motion flags"),
    "blitz":        ("Coverage  ◄  Blitz Rate  ►  Pressure",
                     "Sending extra rushers"),
    "coverage":     ("Man  ◄  Coverage  ►  Zone",
                     "Man-to-man vs. zone coverage"),
    "safeties":     ("Single-High  ◄  Shell  ►  Two-High",
                     "Two deep safeties limit big plays but soften run defense"),
}


def _active(p):
    """Available to take the field: on the 53, not holding out, and dressed for today's game."""
    return not p.ps and not p.ir and not p.holdout and not p.inactive


class Team:
    cap_carry = 0            # unused cap room rolled over into this season (revenue.py)
    dead_next = 0            # dead money already booked for next season
    june_cuts = 0            # post-June 1 releases used this offseason
    spending = ()            # [(spent on players, cap)] by season, for the spending floor
    income = None            # last season's money by stream (revenue.split)
    tag_year = None          # season the franchise tag was last used
    rotation = None          # {"DL": "heavy", ...} how freely each group substitutes (None/"coach" = head coach's style)
    injury_policy = None     # the user's call on hurt players: None (head coach decides), "ride" or "protect"
    def_gameplan = None      # the user's defensive game-plan choices (defense.GAMEPLAN_OPTIONS)
    ir_returns = (None, 0)   # (season, players activated from IR)
    gm = None                # CPU general manager (front_office.GM); None for the user's club
    plan = None              # the front office's current plan (front_office.PLANS)
    power = None             # who controls the roster: "GM-led", "Coach-led" or "Owner-run"
    youth_boost = 0.0        # extra depth-chart credit for young players (rebuilding clubs play the kids)
    depth_auto = False       # keep every depth chart slot auto sorted (locked players stay where they are)
    depth_locks = None       # {slot: [player ids]} players auto sort never moves
    fan_base = None          # the market's own fan support, set the first time support moves (reputation.py)
    crowd = None             # home atmosphere, 0-100: rises and fades with results (crowd.py)
    crowd_tradition = None   # the stadium's own long-run atmosphere (hidden), which a long run moves slowly
    cpu_starters = None      # {slot: [player ids]} a CPU staff's starters at the last weekly look (benching.py)
    cpu_oop = None           # {slot: [player ids]} players a CPU staff has chosen to start out of position
    cpu_role = None          # {slot: [player id, place]} a CPU star's part-time second role (two-way players)
    resting = False          # its starters sit out the last week's game (legs.rest_starters)
    sat_out = None           # (year, ids) starters its staff sat in the last week of that season
    rest_plan = None         # the user's answer: (year, "rest" or "play")
    inactive_plan = None     # the user's game-day inactives: None (head coach picks) or {"ids": [...], "eqb": id}
    emergency_qb = None      # this game's emergency third quarterback (roster_rules.set_inactives)
    inactive_week = None     # the game the current inactive list is for
    inactive_last = None     # the last game's inactive ids (news only when the list changes)
    eqb_last = None
    chemistry = None         # the locker room's chemistry, 0-100 (locker_room.py)
    captains = None          # [player ids] wearing the captain's patch
    user_captains = False    # the user named his own captains
    vacation = False         # the user is away (vacation.py): his staff runs the depth chart and roster moves
    vac_places = None        # ...{slot: [player ids]} his own lists then, which keep his locked players in place
    room_log = None          # [(season, week, kind, text, effect, player id)] recent locker room events
    room_shock = 0.0         # chemistry points from recent events, fading week by week
    room_form = 0.0          # game-day form from the room (read by the engine)
    room_quit = False        # out of the race and no longer playing for the coach
    room_starters = None     # last game's starters (who lost a job)
    room_meeting = None      # season of the last players-only meeting
    rapport_seeded = False   # partnerships started from years together (locker_room.seed_rapport)
    buy_in = None            # the players' trust in the head coach, 0-100 (coaching.py)
    working = None           # head coach and GM working relationship (yours: his trust in you), 0-100
    coach_heat = None        # the owner's view of his head coach's job, 0 secure - 100 on the brink
    staff_shock = 0.0        # buy-in points from recent events, fading week by week
    office_shock = 0.0       # working relationship points from recent moves, fading week by week
    staff_log = None         # [(season, week label, kind, text)] recent coaching and front office events
    last_coach = None        # what the owner remembers about the last coach to leave (the next hire)
    interim_base = None      # (w, l, t) when an interim head coach took over this season
    lost_room_year = None
    backed_year = None
    identity_history = None  # [{year, off, def, off_scheme, def_scheme, coach, pct}] (identity.record_season)
    tradition = None         # {identity: strength} what the club is known for (identity.py)
    installed = None         # {"off"/"def": coordinator whose system is in place} (coordinators.py)
    system_ask = None        # your coach's request to change systems (identity.offseason), answered in the inbox
    force_gm_out = False     # an owner who sided with his coach in a power struggle lets the GM go

    def __init__(self, abbr, city, name, conference, division, colors):
        self.abbr = abbr
        self.city = city
        self.name = name
        self.conference = conference
        self.division = division
        self.colors = colors                  # (primary hex, secondary hex)
        self.roster = []
        self.coach = Coach()
        self.facilities = random.randint(6, 18)    # 1-20 training facilities
        self.scouting = random.randint(6, 18)      # 1-20 scouting department
        self.fan_support = random.randint(40, 90)  # 1-100
        self.depth_overrides = {}             # pos -> [player ids] (user order)
        self.tactics = None                   # user sliders dict or None (AI)
        self.history = []                     # season summaries
        self.titles = 0
        self.conf_titles = 0
        self.playoff_apps = 0
        self.division_titles = 0
        self.dead_cap = 0                     # this season only

    # ── Identity ─────────────────────────────────────────────────────────────

    @property
    def full_name(self):
        return f"{self.city} {self.name}"

    def __repr__(self):
        return f"<Team {self.abbr}>"

    # ── Roster ───────────────────────────────────────────────────────────────

    def players_at(self, pos, healthy_only=False, include_inactive=False):
        return [p for p in self.roster if p.position == pos
                and (include_inactive or _active(p))
                and (not healthy_only or not p.is_injured)]

    def players_at_any(self):
        return list(self.roster)

    def get_player(self, pid):
        for p in self.roster:
            if p.id == pid:
                return p
        return None

    def add_player(self, player):
        player.team = self.abbr
        taken = {p.jersey for p in self.roster}
        if player.jersey == 0 or player.jersey in taken:
            from player import jersey_for
            player.jersey = jersey_for(player.position, taken)
        self.roster.append(player)

    def remove_player(self, player):
        if player in self.roster:
            self.roster.remove(player)
        for groups in (self.depth_overrides, self.depth_locks or {}, self.cpu_oop or {}):
            for ids in groups.values():
                if player.id in ids:
                    ids.remove(player.id)
        if self.cpu_role:
            for slot in [s for s, v in self.cpu_role.items() if v[0] == player.id]:
                del self.cpu_role[slot]
        player.team = None

    @property
    def payroll(self):
        return sum(p.salary for p in self.roster) + self.dead_cap

    def cap_limit(self, cap):
        """What this club may spend: the cap plus what it rolled over from last season."""
        return cap + self.cap_carry

    def cap_space(self, cap):
        return self.cap_limit(cap) - self.payroll

    def position_counts(self, include_inactive=False):
        counts = {pos: 0 for pos in POSITIONS}
        for p in self.roster:
            if include_inactive or _active(p):
                counts[p.position] += 1
        return counts

    def needs(self):
        """Positions ranked by how badly the team needs help (higher = more)."""
        out = {}
        counts = self.position_counts()
        for pos in POSITIONS:
            want = ROSTER_TEMPLATE[pos]
            have = counts[pos]
            group = sorted((p.ca for p in self.players_at(pos)), reverse=True)
            starters_needed = {"WR": 3, "OT": 2, "IOL": 3, "DT": 2, "EDGE": 2,
                               "LB": 3, "CB": 3, "S": 2}.get(pos, 1)
            starter_q = (sum(group[:starters_needed]) / starters_needed
                         if len(group) >= starters_needed else
                         (sum(group) / starters_needed if group else 0))
            quality_need = max(0.0, (140 - starter_q) / 60.0)
            count_need = max(0, ROSTER_MINIMUM[pos] - have) * 0.6 \
                + max(0, want - have) * 0.15
            out[pos] = (quality_need + count_need) * (0.5 + POSITION_VALUE[pos])
        return out

    # ── Depth chart ──────────────────────────────────────────────────────────
    # Any player can be listed at any slot. A slot's pool is the players whose
    # own position it is plus anyone the user (or a CPU staff) has put there;
    # the list order is the user's, with unlisted players after them by rating.

    @property
    def staff_run(self):
        """A CPU club, or the user's club while he is away: the staff sets the depth chart."""
        return self.tactics is None or self.vacation

    def depth_score(self, p, slot):
        """How auto sort ranks a player at a slot: his rating there, a small bonus at his own position."""
        v = p.rating_at(slot)
        if p.position == packages.base_of(slot):
            v += NATURAL_BONUS
        if self.staff_run:
            # a coach at odds with his GM gives a rebuild's kids fewer snaps; one coaching for his job fewer still
            boost = self.youth_boost * coaching.plan_follow(self) - coaching.youth_pressure(self)
            yt = getattr(self.coach, "youth_trust", None)
            if yt is not None:
                boost += (yt - 0.5) * 4.0          # the head coach's trust in young players
            if boost and p.age <= 24:
                # the reps go to the kids with real upside, not to any young player
                v += boost * min(1.5, max(0.25, (p.pa - p.ca) / 15.0))
            if slot == p.position:
                # the coach's eye for how a player's game suits his system (scheme_ovr.py)
                v += SCHEME_DEPTH * scheme_ovr.delta(p, self) * OVR_ANCHORS[p.position][1] / OVR_SPREAD
            # a name or a fan favourite gets the nod in a close call (how much depends on the coach and
            # owner, and less as his tape turns against him)
            v += reputation.depth_credit(self, p)
            # what the staff has seen on tape lately, a high pick's investment, last week's starters
            v += benching.depth_credit(self, p, slot)
            v += p.legs * LEGS_DEPTH                # tired legs late in the season
            if p.recovery:
                v -= inj_mod.ease_points(p)        # eased back in after a long injury
        return v

    def _listed(self, slot):
        ids = list(self.depth_overrides.get(slot, []))
        if self.staff_run and self.cpu_oop:
            ids += [pid for pid in self.cpu_oop.get(slot, []) if pid not in ids]
        return ids

    def _role(self, slot):
        """(player id, place) of a CPU two-way player's role at this slot, or None."""
        if self.staff_run and self.cpu_role:
            return self.cpu_role.get(slot)
        return None

    def slot_pool(self, slot):
        """Everyone who belongs on a slot's list (practice squad aside)."""
        byid = {p.id: p for p in self.roster}
        if slot in PACKAGE_SLOTS:
            pool = [p for p in self.roster if packages.in_pool(p, slot) and not p.ps]
        else:
            pool = [p for p in self.roster if p.position == slot and not p.ps]
        seen = {p.id for p in pool}
        role = self._role(slot)
        for pid in self._listed(slot) + ([role[0]] if role else []):
            p = byid.get(pid)
            if p is not None and not p.ps and pid not in seen:
                pool.append(p)
                seen.add(pid)
        return pool

    def _locked_order(self, slot, auto):
        """Put locked players back at their places in the current list; the rest fill around them."""
        locks = (self.depth_locks or {}).get(slot)
        if not locks:
            return auto
        cur = ((self.vac_places if self.vacation else self.depth_overrides) or {}).get(slot, [])
        ids = {p.id for p in auto}
        fixed = {}
        for pid in locks:
            if pid in cur and pid in ids:
                fixed[min(cur.index(pid), len(auto) - 1)] = pid
        if not fixed:
            return auto
        byid = {p.id: p for p in auto}
        rest = iter([p for p in auto if p.id not in fixed.values()])
        out = []
        for i in range(len(auto)):
            if i in fixed and byid[fixed[i]] not in out:
                out.append(byid[fixed[i]])
            else:
                nxt = next(rest, None)
                if nxt is not None:
                    out.append(nxt)
        out += list(rest)
        return out

    def full_depth(self, slot):
        """A slot's whole list, injured players included, in game-day order."""
        pool = self.slot_pool(slot)
        if self.depth_auto and not self.staff_run:
            auto = self._package_last(slot, sorted(pool, key=lambda p: -self.depth_score(p, slot)))
            return self._locked_order(slot, auto)
        rank = {pid: i for i, pid in enumerate(self._listed(slot))}
        out = sorted(pool, key=lambda p: (rank.get(p.id, 999), -self.depth_score(p, slot)))
        if not rank:
            out = self._package_last(slot, out)
        role = self._role(slot)
        if role:
            p = next((q for q in out if q.id == role[0]), None)
            if p is not None:
                out.remove(p)
                out.insert(min(role[1], len(out)), p)
        if self.vacation and self.vac_places:
            out = self._locked_order(slot, out)       # the staff leaves the user's locked players alone
        return out

    def _package_last(self, slot, order):
        """An "adds" package (slot receivers, nickel backs...) lists the base starters last."""
        pk = PACKAGE_SLOTS.get(slot)
        if not pk or not pk[3]:
            return order
        on = {p.id for p in self.depth(pk[0])[:packages.BASE_STARTERS[slot]]}
        return [p for p in order if p.id not in on] + [p for p in order if p.id in on]

    def depth(self, pos, include_injured=False):
        """Players at a slot in depth order (the user's order first)."""
        out = self.full_depth(pos)
        if include_injured:
            return out
        ready = [p for p in out if not p.sidelined and not p.ir and not p.holdout and not p.inactive]
        if self.resting:                                 # starters sitting out come in only when nobody else is left
            ready = [p for p in ready if not p.rested] + [p for p in ready if p.rested]
        if pos == "QB" and self.emergency_qb is not None:
            # the emergency third quarterback comes in only once no dressed quarterback can play
            if not any(p.position == "QB" for p in ready):
                q = self.get_player(self.emergency_qb)
                if q is not None and not q.sidelined:
                    ready.insert(0, q)
        return ready

    def starter_ids(self, exclude=None):
        """Players starting at any slot (optionally ignoring one slot)."""
        out = set()
        for slot, n in STARTERS.items():
            if slot in RETURN_SLOTS or slot == exclude:
                continue
            out.update(p.id for p in self.depth(slot)[:n])
        return out

    def auto_order(self, slot, margin=NATURAL_BONUS, busy=None):
        """
        The best order for a slot: everyone already on it plus anyone out of position
        who is clearly better there than a natural starter (by `margin`), and not
        starting somewhere else. Locked players keep their places.
        """
        pool = self.slot_pool(slot)
        if slot in PACKAGE_SLOTS:
            auto = self._package_last(slot, sorted(pool, key=lambda p: -self.depth_score(p, slot)))
            return self._locked_order(slot, auto)
        n = STARTERS.get(slot, 1)
        busy = self.starter_ids(exclude=slot) if busy is None else busy
        natural = sorted((p for p in pool if p.position == slot and _active(p) and not p.is_injured),
                         key=lambda p: -p.rating_at(slot))
        bar = natural[n - 1].rating_at(slot) if len(natural) >= n else 0
        seen = {p.id for p in pool}
        for p in self.roster:
            if p.id in seen or p.ps or p.id in busy or not _active(p) or p.is_injured:
                continue
            if p.rating_at(slot) >= bar + margin:
                pool.append(p)
        auto = sorted(pool, key=lambda p: -self.depth_score(p, slot))
        # drop out-of-position players who would not start there (unless the user listed them)
        listed = set(self.depth_overrides.get(slot, []))
        keep = []
        for i, p in enumerate(auto):
            if p.position != slot and p.id not in listed and i >= n:
                continue
            keep.append(p)
        return self._locked_order(slot, keep)

    def auto_sort(self, slot):
        """Write the auto order into a slot's list (the depth chart's Auto Sort button)."""
        self.depth_overrides[slot] = [p.id for p in self.auto_order(slot)]

    def auto_sort_all(self):
        for slot in POSITIONS + packages.PACKAGE_ORDER:
            self.auto_sort(slot)

    def two_slot_starters(self):
        """{player id: [slots]} for players listed as a starter at more than one slot."""
        seen = {}
        for slot, n in STARTERS.items():
            if slot in RETURN_SLOTS:
                continue
            for p in self.depth(slot)[:n]:
                seen.setdefault(p.id, []).append(slot)
        return {pid: s for pid, s in seen.items() if len(s) > 1}

    def lineup(self, pos, n):
        """n healthy players for a position, borrowing from others if short."""
        out = self.depth(pos)[:n]
        if pos in PACKAGE_SLOTS:
            return out                      # a short package list falls back to the base list in the engine
        if len(out) < n:
            used = {p.id for p in out}
            pool = []
            for alt in FALLBACK.get(pos, []):
                pool += [p for p in self.depth(alt) if p.id not in used and p not in pool]
            pool.sort(key=lambda p: -p.rating_at(pos))
            out += pool[:n - len(out)]
        if len(out) < n:
            used = {p.id for p in out}
            rest = sorted((p for p in self.roster
                           if not p.sidelined and _active(p) and p.id not in used),
                          key=lambda p: -p.rating_at(pos))
            out += rest[:n - len(out)]
        return out

    def return_score(self, p):
        """How keen the club is to have him return kicks: teams avoid using their stars."""
        if p.ca >= 160:
            return p.return_rating - 12
        # a CPU staff gives a known return man the job in a close call
        return p.return_rating + (sub.REP_RETURN * sub.rep_edge(p.reputation) if self.staff_run else 0.0)

    def returner(self, kind="KR"):
        key = kind
        order = self.depth_overrides.get(key)
        if order:
            for pid in order:
                p = self.get_player(pid)
                if p and not p.is_injured and _active(p) and not p.rested:
                    return p
        cands = [p for p in self.roster if not p.is_injured and _active(p) and not p.rested
                 and p.position in ("RB", "WR", "CB", "S")]
        if not cands:
            cands = [p for p in self.roster if not p.is_injured and _active(p)]
        cands.sort(key=self.return_score, reverse=True)
        if kind == "PR" and len(cands) > 1:
            return cands[1] if cands[1].return_rating >= cands[0].return_rating - 3 \
                else cands[0]
        return cands[0] if cands else None

    def starters(self):
        """The base lineup used for display and team ratings."""
        return {
            "QB": self.lineup("QB", 1), "RB": self.lineup("RB", 1),
            "WR": self.lineup("WR", 3), "TE": self.lineup("TE", 1),
            "OT": self.lineup("OT", 2), "IOL": self.lineup("IOL", 3),
            "DT": self.lineup("DT", 2), "EDGE": self.lineup("EDGE", 2),
            "LB": self.lineup("LB", 3), "CB": self.lineup("CB", 3),
            "S": self.lineup("S", 2), "K": self.lineup("K", 1),
            "P": self.lineup("P", 1),
        }

    # ── Ratings ──────────────────────────────────────────────────────────────

    def unit_ratings(self):
        s = self.starters()

        def avg(players, pos):
            return sum(p.rating_at(pos) for p in players) / len(players) if players else 50

        qb = avg(s["QB"], "QB")
        rb = avg(s["RB"], "RB")
        wr = avg(s["WR"], "WR")
        te = avg(s["TE"], "TE")
        ol = (avg(s["OT"], "OT") * 2 + avg(s["IOL"], "IOL") * 3) / 5
        dl = (avg(s["DT"], "DT") + avg(s["EDGE"], "EDGE") * 1.2) / 2.2
        lb = avg(s["LB"], "LB")
        db = (avg(s["CB"], "CB") * 3 + avg(s["S"], "S") * 2) / 5
        st = (avg(s["K"], "K") + avg(s["P"], "P")) / 2
        offense = qb * 0.34 + rb * 0.08 + wr * 0.20 + te * 0.08 + ol * 0.30
        defense = dl * 0.38 + lb * 0.22 + db * 0.40
        overall = offense * 0.50 + defense * 0.44 + st * 0.06
        return {"QB": qb, "RB": rb, "WR": wr, "TE": te, "OL": ol, "DL": dl,
                "LB": lb, "DB": db, "ST": st, "OFF": offense, "DEF": defense,
                "OVR": overall}

    @property
    def overall(self):
        return int(round(self.unit_ratings()["OVR"]))

    @property
    def stars(self):
        return stars_for(self.overall)

    # ── Game plan ────────────────────────────────────────────────────────────

    def gameplan(self):
        """
        Translate coach philosophy + roster strengths (+ user tactics) into
        the numbers the match engine reads.
        """
        c = self.coach
        t = c.tendencies
        u = self.unit_ratings()

        # Smart coaches lean into what their roster does well
        adapt = 0.4 + c.r("adaptability") / 20.0 * 0.6
        # Compare each unit to a league-normal baseline so the lean reflects
        # genuine strengths (a great QB, a weak backfield), not position scale.
        pass_score = (u["QB"] - 146) * 0.6 + ((u["WR"] - 131) * 0.7 + (u["TE"] - 128) * 0.3) * 0.4
        run_score = (u["RB"] - 128) * 0.55 + (u["OL"] - 131) * 0.45
        roster_lean = 0.07 * math.tanh((pass_score - run_score) / 150.0 / 0.07) * adapt

        plan = {
            # Coach philosophy moves the planned pass rate about 10 points either way; his
            # situational habits and the score widen that on the field
            "pass_rate": PASS_BASE + PASS_LEAN_SPREAD * t["pass_lean"] + roster_lean,
            "deep": t["deep"],
            "outside": t["outside"],
            "qb_run": t["qb_run"],
            "heavy": t["heavy"],
            "tempo": t["tempo"],
            "screen": t["screen"],
            "aggression": t["aggression"],
            "blitz": t["blitz"],
            "zone": t["zone"],
            "two_high": t["two_high"],
            "front": t["front"],
            "committee": t.get("committee", 0.45),
            "play_action": t.get("play_action", 0.45),
            "rpo": t.get("rpo", 0.30),
            "trick": t.get("trick", 0.35),
            "motion": motion_tendency(c),
        }
        # Mobile quarterbacks get more designed runs if the coach adapts
        qbs = self.lineup("QB", 1)
        if qbs:
            mob = (qbs[0].a("speed") - 70) / 30.0
            plan["qb_run"] = max(0.0, min(1.0, plan["qb_run"] + mob * 0.35 * adapt))

        if self.tactics:
            tac = self.tactics
            plan["pass_rate"] += (tac.get("pass_run", 50) - 50) / 50.0 * 0.16
            plan["deep"] += (tac.get("deep_short", 50) - 50) / 50.0 * 0.8
            plan["outside"] += (tac.get("run_direction", 50) - 50) / 50.0 * 0.45
            plan["tempo"] += (tac.get("tempo", 50) - 50) / 50.0 * 0.5
            plan["aggression"] += (tac.get("aggression", 50) - 50) / 50.0 * 0.5
            plan["qb_run"] += (tac.get("qb_runs", 50) - 50) / 50.0 * 0.5
            plan["screen"] += (tac.get("screens", 50) - 50) / 50.0 * 0.5
            plan["blitz"] += (tac.get("blitz", 50) - 50) / 50.0 * 0.45
            plan["zone"] += (tac.get("coverage", 50) - 50) / 50.0 * 0.5
            plan["two_high"] += (tac.get("safeties", 50) - 50) / 50.0 * 0.5
            plan["committee"] += (tac.get("rb_usage", 50) - 50) / 50.0 * 0.5
            plan["play_action"] += (tac.get("play_action", 50) - 50) / 50.0 * 0.45
            plan["rpo"] += (tac.get("play_action", 50) - 50) / 50.0 * 0.35
            plan["trick"] += (tac.get("trickery", 50) - 50) / 50.0 * 0.6
            plan["motion"] += (tac.get("motion", 50) - 50) / 50.0 * 0.5

        # smooth limits: a plan can lean hard either way, but never to all-run or all-pass
        x = plan["pass_rate"]
        plan["pass_rate"] = 0.51 + 0.27 * math.tanh((x - 0.51) / 0.27)
        plan["deep"] = max(-1.0, min(1.0, plan["deep"]))
        for k in ("outside", "qb_run", "heavy", "tempo", "screen", "aggression",
                  "blitz", "zone", "two_high", "committee", "play_action", "rpo", "trick", "motion"):
            plan[k] = max(0.0, min(1.0, plan[k]))
        return plan

    # ── Morale & chemistry ───────────────────────────────────────────────────

    @property
    def team_morale(self):
        if not self.roster:
            return 50
        top = sorted(self.roster, key=lambda p: -p.ca)[:30]
        base = sum(p.morale for p in top) / len(top)
        # Respected leaders keep the room together when things go wrong
        lead = sorted((p.attrs.get("leadership", 40) for p in top), reverse=True)[:3]
        lead = sum(lead) / max(1, len(lead))
        return base + (60 - base) * max(0.0, (lead - 70) / 100.0)

    @property
    def discipline(self):
        """0-100, drives penalty rates."""
        top = sorted(self.roster, key=lambda p: -p.ca)[:30]
        temper = sum(p.hidden.get("temperament", 50) for p in top) / max(1, len(top))
        chem = self.chemistry if self.chemistry is not None else 55.0
        return temper * 0.6 + self.coach.r("discipline") * 2.0 + (chem - 55.0) * 0.12   # locker_room.DISCIPLINE_W
