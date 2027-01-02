"""
draft.py — draft class generation, draft order and draft-day AI.

Class strength varies year to year, and each position group's depth follows
the league's talent pipelines (see eras.py). Every team sees prospects
through its own scouting department, so boards differ and steals happen.
"""
import random
import zlib

from contracts import rookie_salary, make_contract
from eras import POS_GROUP
from player import DEV_GAP, generate_player, random_profile, youth_gap
from ratings import FIELD_ANCHORS, POSITION_VALUE
from settings import settings

PA_MEAN = 106.5
PA_SD = 25.0
# Positions where teams need more top-end talent than the raw draft supplies
PA_POS_OFFSET = {"QB": 16, "RB": 14, "FB": -20, "WR": 6, "TE": 3, "OT": 5, "IOL": 1,
                 "DT": 6, "EDGE": 10, "LB": 8, "CB": 7, "S": 3, "K": 11, "P": 6}
# How far below his ceiling a prospect enters the league (CA), times player.youth_gap:
# about 18 OVR points at 21 for most positions
AGE_GAP = {21: 31, 22: 25, 23: 19, 24: 13}
GAP_SPREAD = 0.60          # spread of that gap (share of its mean): prospects with one rating differ widely
CEILING_GAP = 0.20         # extra gap per CA point of ceiling: the highest ceilings are the furthest away

# The far end of a class. The draft pool proper is DRAFTABLE players; CAMP_BODIES more fill out the
# undrafted group, most of them short of the league. SLEEPERS more are the ones everybody gets wrong:
# future starters (some of them good ones) whose ceiling the whole league underrates by
# SLEEPER_MISS CA points on draft day (Player.overlooked), so they go late or not at all.
DRAFTABLE = 7 * 32 + 90
CAMP_BODIES = 140
CAMP_PA = (84.0, 11.0)       # ceiling: mean, spread
SLEEPERS = 70
SLEEPER_PA = (-0.1, 0.3)    # ceiling against an average starter at his position: mean, spread (in starter SDs)
SLEEPER_GAP = (20.0, 6.0)    # how far below it he enters the league
SLEEPER_MISS = (35.0, 80.0)

ELITE_CHANCE = 0.035        # a draftable prospect with an elite ceiling, scattered (see draft_classes for the rest)

DRAFT_POS_DIST = {"QB": 4, "RB": 7, "FB": 1, "WR": 14, "TE": 6, "OT": 8, "IOL": 9,
                  "DT": 9, "EDGE": 9, "LB": 9, "CB": 12, "S": 8, "K": 1.5, "P": 1.5}

# Media board: first-round jobs a position usually has, and the points each man beyond that loses
FIRST_ROUND_JOBS = {"QB": 3, "RB": 2, "WR": 5, "TE": 1, "OT": 4, "IOL": 2, "DT": 3, "EDGE": 5, "LB": 2,
                    "CB": 4, "S": 2}
CROWD = {"QB": (5.0, 45.0)}        # points a man, and at most (a club starts one quarterback)
CROWD_ANY = (2.0, 14.0)


def draft_rounds():
    return 7


def combine_numbers(p):
    """Combine results from attributes, scaled to real NFL combine averages by position."""
    a = p.attrs
    forty = 4.48 + (77 - a["speed"]) * 0.019 + (76 - a["acceleration"]) * 0.006 + random.gauss(0, 0.03)
    bench = int(max(4, min(45, 14 + (a["strength"] - 36) * 0.32 + random.gauss(0, 2))))
    vert = round(max(20.0, min(45.0, 35.5 + (a["jumping"] - 66) * 0.27 + random.gauss(0, 1.2))), 1)
    cone = round(6.95 + (74 - a["agility"]) * 0.018 + random.gauss(0, 0.05), 2)
    return {"forty": round(forty, 2), "bench": bench, "vertical": vert, "cone": cone}


def _prospect(lg, pos, age, ca, pa, prof, archetype=None, styles=None):
    p = generate_player(pos, age, ca, pa=pa, archetype=archetype,
                        archetype_weights=(styles or lg.archetype_weights).get(pos))
    p.set_profile(prof)
    p.years_pro = 0
    p.reputation = int(max(1, min(60, (p.ca - 60) * 0.35 + random.gauss(0, 6))))
    p.combine = combine_numbers(p)
    p.contract = None
    p.team = None
    p.draft = None
    return p


def sleepers(lg, strength=0.0, share=1.0, styles=None):
    """The prospects the whole league misjudges: ordinary on film today, future starters underneath."""
    positions = [p for p in DRAFT_POS_DIST if p not in ("K", "P", "FB")]
    weights = [DRAFT_POS_DIST[p] for p in positions]
    scale = settings["draft_class_strength"]
    out = []
    for _ in range(int(round(SLEEPERS * share * random.uniform(0.75, 1.25)))):
        pos = random.choices(positions, weights=weights, k=1)[0]
        mu, sd = FIELD_ANCHORS[pos]
        pa = mu + sd * random.gauss(*SLEEPER_PA) + strength * 0.5
        pa = int(max(60, min(200, 100 + (pa - 100) * scale)))
        ca = int(max(45, pa - max(8.0, random.gauss(*SLEEPER_GAP))))
        age = random.choices([21, 22, 23, 24], weights=[15, 45, 30, 10], k=1)[0]
        p = _prospect(lg, pos, age, ca, pa, random_profile(), styles=styles)
        p.overlooked = int(random.uniform(*SLEEPER_MISS))
        out.append(p)
    return out


def generate_class(lg):
    import draft_classes
    draft_classes.step_era(lg)
    ident = draft_classes.roll(lg)
    styles = draft_classes.archetype_weights(lg, ident)
    lg.class_identity = ident
    strength = random.gauss(0, ident["noise"]) + ident["strength"]
    lg.class_strength = strength
    scale = settings["draft_class_strength"]
    positions = list(DRAFT_POS_DIST)
    weights = [DRAFT_POS_DIST[p] * ident["depth"].get(p, 1.0) for p in positions]
    out = []

    def make(pos, pa, age=None):
        age = age or random.choices([21, 22, 23, 24], weights=ident["ages"] or [30, 45, 20, 5], k=1)[0]
        pa = 100 + (pa - 100) * scale
        pa = int(max(60, min(200, pa)))
        k = youth_gap(pos)
        # What he is now says little about what he could be: a polished prospect may already be
        # most of the player he will ever be, a raw one with the same rating may have it all ahead
        prof = draft_classes.profile(ident)
        mean = AGE_GAP[age] * k * DEV_GAP[prof] + (pa - 100) * CEILING_GAP
        gap = max(3.0, random.gauss(mean, AGE_GAP[age] * k * GAP_SPREAD))
        ca = int(max(45, min(pa, pa - gap)))
        return age, ca, pa, prof

    # The class's headline prospects: ceilings far above the rest, of different kinds at one position
    by_pos = {}
    for pos, lift in ident["stars"]:
        by_pos.setdefault(pos, []).append(lift)
    for pos, lifts in by_pos.items():
        for lift, arch in zip(lifts, draft_classes.star_archetypes(styles, pos, len(lifts))):
            pipe = lg.pipeline.get(POS_GROUP[pos], 0.0)
            pa = PA_MEAN + PA_POS_OFFSET[pos] + pipe + lift + random.gauss(0, 6)
            age, ca, pa, prof = make(pos, pa, random.choices([21, 22, 23], weights=[45, 45, 10], k=1)[0])
            out.append(_prospect(lg, pos, age, ca, pa, prof, archetype=arch))
    for i in range(len(out), DRAFTABLE + CAMP_BODIES):
        pos = random.choices(positions, weights=weights, k=1)[0]
        pipe = lg.pipeline.get(POS_GROUP[pos], 0.0)
        if i >= DRAFTABLE:
            pa = random.gauss(CAMP_PA[0] + PA_POS_OFFSET[pos], CAMP_PA[1])
        else:
            pa = random.gauss(PA_MEAN + PA_POS_OFFSET[pos] + strength + pipe + ident["lift"].get(pos, 0.0),
                              PA_SD * ident["spread"])
            if random.random() < ELITE_CHANCE * ident["elite"].get(pos, 1.0):
                pa += random.uniform(22, 45)      # elite ceiling
        age, ca, pa, prof = make(pos, pa)
        out.append(_prospect(lg, pos, age, ca, pa, prof, styles=styles))
    out += sleepers(lg, strength, ident["sleepers"], styles)
    import college
    college.build_class(lg, out)                   # where each played and what he did there (own random numbers)
    import homework
    homework.build_class(lg, out)                  # trouble in college, injuries that never healed (its own too)
    import staff as staff_mod
    # Media consensus big board (with noise) -> projected round
    def consensus(p):
        return sum(staff_mod.draft_view(p)) * 0.5 + POSITION_VALUE[p.position] * 18 \
            + random.gauss(0, 9) - (p.age - 21) * 2 + college.media_points(p) + homework.media_points(p) \
            - {"K": 22, "P": 22, "FB": 12}.get(p.position, 0)      # as every club's board does
    score = {p: consensus(p) for p in out}
    # Only so many jobs open at a position: the more prospects already ahead of him there, the later he is
    # projected. Without this a deep quarterback class would put ten of them in the first round.
    ahead = {}
    for p in sorted(out, key=score.get, reverse=True):
        n = ahead[p.position] = ahead.get(p.position, 0) + 1
        each, most = CROWD.get(p.position, CROWD_ANY)
        score[p] -= min(most, each * max(0, n - FIRST_ROUND_JOBS.get(p.position, 32)))
    ranked = sorted(out, key=score.get, reverse=True)
    for i, p in enumerate(ranked):
        p.proj_rank = i + 1
        p.proj_round = min(8, i // 32 + 1)
    import reputation
    reputation.prospect_hype(lg, ranked)           # draft-board talk and college stars
    lg.draft_class = ranked
    draft_classes.record(lg, ranked, ident)        # the media name the class
    draft_classes.notice_eras(lg)
    staff_mod.reset_scouting(lg)
    return ranked


def compute_order(lg):
    """
    Worst record picks first; playoff teams ordered by how far they went.
    Traded picks go to their new owners, and compensatory picks for last
    year's free-agent losses are added at the end of rounds 3-7.
    lg.draft_order holds (round, overall pick, owner); lg.draft_orig the
    original team for each slot and lg.draft_comp the comp-pick slots.
    """
    import roster_rules as rr
    exit_round = getattr(lg, "playoff_exit", {})

    def key(abbr):
        rec = lg.standings[abbr]
        return (exit_round.get(abbr, -1), rec.pct, rec.diff, random.random())
    order = sorted(lg.teams, key=key)
    year = lg.year + 1
    comp = rr.compensatory_picks(lg, lg.year - 1)
    lg.draft_order, lg.draft_orig, lg.draft_comp = [], [], set()
    pick = 1
    for rnd in range(1, draft_rounds() + 1):
        for abbr in order:
            lg.draft_order.append((rnd, pick, rr.pick_owner(lg, year, rnd, abbr)))
            lg.draft_orig.append(abbr)
            pick += 1
        for c_rnd, abbr, _apy, _name in comp:
            if c_rnd == rnd:
                lg.draft_comp.add(pick)
                lg.draft_order.append((rnd, pick, abbr))
                lg.draft_orig.append(abbr)
                pick += 1
    lg.comp_awards = comp
    for c_rnd, abbr, apy, name in comp:
        if abbr == lg.user_abbr:
            lg.add_news("Draft", f"You were awarded a round {c_rnd} compensatory pick for losing "
                                 f"{name} in free agency.", abbr)
    lg.draft_index = 0
    lg.draft_log = []


def _seed(abbr, pid):
    return zlib.crc32(f"{abbr}:{pid}".encode())


def scouted_values(lg, team, p):
    """What this team's scouts believe: (est CA, est PA). See staff.estimate."""
    import staff as staff_mod
    est_ca, est_pa, _, _ = staff_mod.estimate(lg, team, p)
    return est_ca, est_pa


def board_value(lg, team, p, needs):
    est_ca, est_pa = scouted_values(lg, team, p)
    import college
    import homework
    shift = college.board_shift(lg, team, p, est_ca)     # what his college career adds to the film
    est_ca, est_pa = est_ca + shift, est_pa + shift * 0.5
    if getattr(team, "gm", None) is not None:
        import front_office as fo
        return fo.board_value(lg, team, p, needs, est_ca, est_pa) + homework.board_points(lg, team, p)
    v = est_ca * 0.45 + est_pa * 0.55 + POSITION_VALUE[p.position] * 22 - (p.age - 21) * 2.0
    v += needs.get(p.position, 0) * 9
    if p.position in ("K", "P"):
        v -= 22
    if p.position == "FB":
        v -= 12
    return v


def current_pick(lg):
    if lg.draft_index >= len(lg.draft_order):
        return None
    return lg.draft_order[lg.draft_index]


def make_pick(lg, abbr, player):
    rnd, pick, _ = lg.draft_order[lg.draft_index]
    team = lg.teams[abbr]
    if abbr == lg.user_abbr:
        import homework
        player.draft_report = homework.report(lg, team, player)
    lg.draft_class.remove(player)
    player.draft = {"year": lg.year + 1, "round": rnd, "pick": pick, "team": abbr}
    if pick not in lg.draft_comp and lg.draft_index < len(lg.draft_orig):
        player.draft["orig"] = lg.draft_orig[lg.draft_index]       # whose pick it was first (front_office.review_trades)
    player.contract = make_contract(rookie_salary(pick, lg.salary_cap), 4, lg.year)
    player.on_rookie_deal = True
    team.add_player(player)
    lg.draft_log.append((rnd, pick, abbr, player.id, player.name, player.position))
    import front_office as fo
    fo.record_pick(lg, team, player, rnd, pick)
    import draft_classes
    draft_classes.note_pick(lg, player, pick)
    lg.draft_index += 1
    if rnd == 1 or abbr == lg.user_abbr:
        lg.add_news("Draft", f"Pick {pick} (Rd {rnd}): {team.full_name} select "
                             f"{player.position} {player.name}, {player.college}", abbr)
    return player


def ai_pick(lg):
    import market
    import front_office as fo
    market.draft_day_trade(lg)
    rnd, pick, abbr = lg.draft_order[lg.draft_index]
    team = lg.teams[abbr]
    needs = fo.needs(team)
    pool = lg.draft_class[:90] if len(lg.draft_class) > 90 else lg.draft_class
    best = max(pool, key=lambda p: board_value(lg, team, p, needs))
    return make_pick(lg, abbr, best)


def sim_until_user(lg):
    """AI picks until it's the user's turn or the draft ends."""
    made = []
    while lg.draft_index < len(lg.draft_order) and lg.draft_class:
        _, _, abbr = lg.draft_order[lg.draft_index]
        if abbr == lg.user_abbr:
            break
        made.append(ai_pick(lg))
    return made


def auto_pick_for_user(lg):
    rnd, pick, abbr = lg.draft_order[lg.draft_index]
    return ai_pick(lg)


def finish_draft(lg):
    while lg.draft_index < len(lg.draft_order) and lg.draft_class:
        ai_pick(lg)
    # Undrafted prospects become free agents
    for p in lg.draft_class:
        p.draft = None
        lg.free_agents.append(p)
    lg.draft_class = []
