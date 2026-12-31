"""
contracts.py — salaries, market value and rookie scale.

All money is in whole dollars. Salaries scale with the salary cap so the
economy stays consistent if the cap grows or is changed in settings.
"""
import random

# Top-of-market salary at each position as a fraction of the cap
POSITION_MAX_SHARE = {
    "QB": 0.215, "EDGE": 0.140, "WR": 0.135, "DT": 0.120, "OT": 0.110,
    "CB": 0.100, "S": 0.080, "LB": 0.080, "IOL": 0.080, "TE": 0.070,
    "RB": 0.060, "FB": 0.016, "K": 0.022, "P": 0.014,
}
MIN_SHARE = 0.0036          # league minimum (~$0.9m on a $255m cap)


def min_salary(cap):
    return int(cap * MIN_SHARE)


UPSIDE_PAY = 0.25      # share of the growth still expected of a young player that his next deal pays for
PROVE_IT = 18          # expected growth (CA points) from which a young player prefers a shorter deal


def expected_growth(player):
    """
    CA points the league still expects a young player to add: the middle of his scouted potential
    range at an ordinary development speed (what everyone can see, never the hidden ceiling).
    """
    if player.years_to_peak() <= 0 or player.age > 28:
        return 0.0
    from development import projected_peak
    lo, hi = player.scouted_pa_range(10)
    return max(0.0, projected_peak(player, pa=(lo + hi) / 2.0, rate=1.0) - player.ca)


def market_value(player, cap):
    """What a player would command on the open market, per season."""
    lo = MIN_SHARE
    hi = POSITION_MAX_SHARE.get(player.position, 0.06)
    # a young player on the rise is paid partly for what he is about to be
    worth = player.ca + expected_growth(player) * UPSIDE_PAY
    x = max(0.0, min(1.0, (worth - 95) / 100.0))
    share = lo + (hi - lo) * (x ** 1.35)
    # Age: teams pay less for players about to decline
    if player.age >= 30:
        share *= max(0.45, 1.0 - 0.08 * (player.age - 29))
    # Fame adds a premium
    share *= 1.0 + player.reputation / 100.0 * 0.15
    return max(min_salary(cap), int(cap * share))


def asking_salary(player, cap, mood=1.0):
    """What a free agent asks for (ambitious players ask for more)."""
    amb = player.hidden.get("ambition", 50)
    ask = market_value(player, cap) * (1.0 + (amb - 50) / 300.0) * mood
    return max(min_salary(cap), int(ask))


def contract_length(player):
    if player.age <= 25 and expected_growth(player) >= PROVE_IT and player.hidden.get("ambition", 50) >= 50:
        return random.randint(2, 3)        # he bets on himself: another deal once he has arrived
    if player.age <= 25:
        return random.randint(3, 5)
    if player.age <= 28:
        return random.randint(2, 4)
    if player.age <= 31:
        return random.randint(1, 3)
    return random.randint(1, 2)


# Free-agent deals: average years by yearly pay as a share of the cap (NFL signings 2021-2025: 3.7 at the top,
# 3.4, 2.7, 2.3, 2.2 and 1.5 for $2-5M a year). Under the last line: a year at a time.
DEAL_YEARS = [(0.075, 3.7), (0.056, 3.4), (0.038, 2.7), (0.028, 2.3), (0.019, 2.2), (0.008, 1.5), (0.0, 1.15)]


def deal_length(player, cap):
    """Years on a free agent's deal: better players get longer ones, older players shorter ones."""
    share = market_value(player, cap) / cap
    years = next(y for s, y in DEAL_YEARS if share >= s)
    years += 0.5 if player.age <= 26 else 0.2 if player.age <= 28 else -0.3 if player.age <= 30 else -0.9
    if player.age <= 25 and expected_growth(player) >= PROVE_IT and player.hidden.get("ambition", 50) >= 50:
        years = min(years, 2.5)              # he bets on himself: another deal once he has arrived
    return max(1, min(5, int(years + random.random())))


def rookie_salary(pick, cap):
    """Rookie wage scale by overall pick number (1 = first overall)."""
    import math
    lo = MIN_SHARE
    share = lo + (0.040 - lo) * math.exp(-(pick - 1) / 22.0)
    return int(cap * share)


def make_contract(salary, years, season):
    return {"salary": int(salary), "years": int(years), "signed": season}


def fmt_money(amount):
    if amount >= 1_000_000:
        return f"${amount / 1_000_000:.1f}M"
    if amount >= 1_000:
        return f"${amount / 1_000:.0f}K"
    return f"${amount}"
