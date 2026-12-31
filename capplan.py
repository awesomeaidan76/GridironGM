"""
capplan.py — the multi-year cap planner: committed money by season, dead money,
expiring players and "what if I extend him?". No UI code.

Contract years count the seasons still to be paid, starting with the current
season during the regular season and playoffs, and with next season once the
season has ended (contracts tick down at season end). Either way a player is
paid in planner column k while contract["years"] > k, so column 0 is the cap
year being managed now.
"""
from contracts import fmt_money, min_salary
import negotiation as nego
from settings import settings

IN_SEASON = ("regular", "playoffs")


def first_season(lg):
    """The season shown in column 0."""
    return lg.year if lg.phase in IN_SEASON else lg.year + 1


def projected_caps(lg, n):
    import revenue
    # A save from before the cap turned over with the season still owes this offseason's change
    lead = 1 if lg.cap_year and lg.cap_year < first_season(lg) else 0
    return revenue.project(lg, n + lead)[lead:]


def player_hits(p, n, what_if=None):
    """Cap hit for each of the next n seasons (0 once the deal has run out)."""
    if what_if and p.id in what_if:
        apy, years = what_if[p.id]
        return [apy if k < years else 0 for k in range(n)]
    return nego.yearly(p.contract, n)


def extension_estimate(lg, team, p):
    """What his agent would ask for an extension now: (apy, years)."""
    dem = nego.demands(lg, team, p, resign=True)
    return max(min_salary(lg.salary_cap), dem["apy"]), max(1, min(5, dem["years"]))


def season_part(lg):
    """The share of this season's salaries still to be paid."""
    return max(0.0, 1.0 - lg.week / max(1, len(lg.schedule))) if lg.phase in IN_SEASON else 1.0


def money_options(lg, team, p):
    """Restructuring or releasing a player, with what each does to the cap (the form of tenders.options)."""
    import free_agency as fa
    out = []
    first = first_season(lg)
    n = min(nego.RESTRUCTURE_YEARS, p.contract["years"]) if p.contract else 0
    most = nego.convertible(p.contract, lg.salary_cap, season_part(lg))
    for part, label in ((1.0, "Restructure"), (0.5, "Restructure Half")):
        x = int(most * part)
        if x >= lg.salary_cap * 0.004:
            out.append({"action": f"restructure:{x}", "label": label, "price": 0, "ok": True, "why": "",
                        "text": f"Pay {fmt_money(x)} of his salary now as a bonus. Frees {fmt_money(int(x - x / n))} this "
                                f"season and adds {fmt_money(int(x / n))} to his cap hit in each later season."})
    now, later = fa.release_cost(lg, team, p)
    hit = p.salary

    def cut(action, label, now, later, note=""):
        room = hit - now
        out.append({"action": action, "label": label, "price": 0, "ok": True, "why": "",
                    "text": f"{'Frees' if room >= 0 else 'Costs'} {fmt_money(abs(room))} in {first}. Dead money: "
                            f"{fmt_money(now)} in {first}" + (f" and {fmt_money(later)} in {first + 1}" if later else "")
                            + "." + note})
    cut("release:now", "Release", now, later)
    if fa.late_cut_open(lg, team):
        now2, later2 = fa.release_cost(lg, team, p, june1=True)
        if later2:
            left = fa.LATE_CUTS - team.june_cuts
            cut("release:june", "Release After June 1", now2, later2, f" You can do this {left} more "
                                                                     f"time{'s' if left > 1 else ''} this offseason.")
    return out


def run_option(lg, team, p, action):
    import free_agency as fa
    import front_office as fo
    what, arg = action.split(":")
    if what == "restructure":
        freed = fo.restructure(lg, team, p, int(arg))
        return True, f"{p.name}'s deal is restructured: {fmt_money(freed)} of cap room this season."
    fa.release(lg, team, p, june1=arg == "june")
    return True, f"{p.name} has been released."


def extension_dead_money(p):
    """Unamortised bonus from the old deal that an extension leaves on this year's books."""
    c = p.contract
    if not c or c.get("years", 0) <= 0 or "length" not in c:
        return 0
    return int(c.get("bonus", 0) / max(1, c["length"]) * max(0, c["years"] - 1))


def plan(lg, team, n=5, what_if=None):
    """
    The cap picture for the next n seasons.
    what_if: {pid: (apy, years)} extensions to preview in place of the current deals.
    Returns a dict with 'seasons', 'caps', 'committed', 'dead', 'space', 'counts',
    'expiring' (names whose deals end after each season) and 'players' (rows).
    """
    what_if = what_if or {}
    in_season = lg.phase in IN_SEASON
    seasons = [first_season(lg) + k for k in range(n)]
    caps = projected_caps(lg, n)
    caps[0] += team.cap_carry
    committed = [0] * n
    counts = [0] * n
    expiring = [[] for _ in range(n)]
    dead = [0] * n
    dead[0] = team.dead_cap + sum(extension_dead_money(p) for p in team.roster if p.id in what_if)
    if n > 1:
        dead[1] = team.dead_next
    rows = []
    for p in team.roster:
        hits = player_hits(p, n, what_if)
        if not any(hits):
            continue
        for k, h in enumerate(hits):
            if h:
                committed[k] += h
                counts[k] += 1
        last = max(k for k, h in enumerate(hits) if h)
        total = what_if[p.id][1] if p.id in what_if else p.contract["years"]
        if total - 1 < n:
            expiring[total - 1].append(p)
        cut_dead = nego.dead_money(p.contract, in_season) if p.contract else 0
        rows.append({"player": p, "hits": hits, "last": last, "preview": p.id in what_if,
                     "cut_dead": cut_dead, "cut_saves": hits[0] - cut_dead})
    rows.sort(key=lambda r: -sum(r["hits"]))
    space = [caps[k] - committed[k] - dead[k] for k in range(n)]
    return {"seasons": seasons, "caps": caps, "committed": committed, "dead": dead, "space": space,
            "counts": counts, "expiring": expiring, "players": rows}
