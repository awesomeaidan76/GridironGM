# Roadmap: quality-of-life and depth features

This list comes from researching what players praise, and what they ask for, in Football Manager,
Out of the Park Baseball, Front Office Football, ZenGM (Football and Basketball GM), Madden
Franchise, NBA 2K MyLeague/MyGM, Draft Day Sports, Pro Strategy Football and Motorsport Manager
(October 2026). Status: ✅ done · 🔜 next · 💡 later (most belong in the Unity port's UI).

## Done in version 7
- ✅ **Shortlist.** Star a player from his profile. The Players screen has a "My shortlist" filter, and
  you get news alerts when a shortlisted player changes team, becomes a free agent or gets hurt
  (as in OOTP and FM watch lists).
- ✅ **Player comparison.** Two players side by side: ratings, contract, season line, grade and every
  attribute his position uses (as in ZenGM's Compare Players and FM's comparison view).
- ✅ **Sim stop conditions.** Multi-week sims stop when one of your starters is hurt for 3+ weeks or a
  club makes you an offer. Both can be switched off in Settings. There is also a new "Sim to the
  trade deadline" option (as in OOTP's alert-and-stop sim and ZenGM's "until" targets).
- ✅ **Visible CPU front offices.** Every club's plan, GM, owner and coach style can be seen, with
  news that explains why moves happen. Players' most common complaint about football GM games is
  CPU rosters that don't make sense.

## Next (Python, small)
- ✅ **Actionable inbox / to-do.** A new Inbox screen (with a count in the sidebar and a
  "Needs a Decision" card on Home) groups trade offers, holdouts, expiring deals, extension
  candidates, injured-reserve candidates, positions short of healthy starters, roster and cap
  limits and draft picks apart from news, with buttons to act on each inline (as in FM27's inbox
  redesign). Logic lives in `inbox.py`.
- ✅ **Persistent table state.** Every table keeps its sort order between sessions and its scroll
  position when it refreshes; filter chips (Roster, Finances, Standings, Stats, News, Draft, Free
  Agency) are remembered too (`ui_state.json`). Back and forward buttons in the top bar, or
  Alt+Left / Alt+Right, step through the screens you visited (the top complaints about FM26).
- ✅ **Trading block.** Put players and picks on the block (Recruitment → Trading Block), ask every
  club for offers made of anything, players only or picks only, then accept one or open it in Trades
  to haggle. The Trades screen has a "What would make this work?" button that finds the smallest
  addition from your side the other GM would accept (ZenGM). Logic in `market.py`.
- ✅ **Multi-year cap planner.** My Club → Cap Planner: projected cap, committed money, dead money,
  cap space and deals ending for the next five seasons, every contract year by year with what a cut
  would save, and "what if I extend him?" previews priced from his agent's ask (OOTP, FOF8).
  Logic in `capplan.py`.
- ✅ **Glossary hover tooltips.** Every column header the glossary knows explains itself on hover
  (stats, ratings, attribute and position abbreviations, front-office, award and history columns),
  and a header that means something different in one table says so there (Coverage "Yds" is yards
  allowed, a defense's "Sacks" are sacks made, the box score's "T" is the final score). Every setting
  has a plain-English explanation, and each measurable match-engine slider shows what it currently
  produces in this league next to the NFL figure (the 1999-2025 averages from `nfl_history.py`, with
  the range of seasons on hover), including upsets (favourites' win rate) and injury
  length; before any games it shows the NFL figure alone (BBGM reviews). The player profile's
  ratings and tiles use the same wording. The Glossary screen lists every column (aliases together,
  stat-group meanings separately) and every setting with its tab and current reading.
  Checked by `tests/test_glossary.py`, which fails if a new table header has no explanation.

## Potential and development (December 2026)
- ✅ **Ceilings that differ.** Prospects with the same rating have very different potential: a 60 with room for 90 and a
  60 with room for 65 both exist (Football GM, EA Sports FC).
- ✅ **Development speed.** Slow, Steady, Quick or Rapid, a trait seen through your staff's eyes, shaped by work ethic
  and by how he plays (Madden's development traits, without in-game powers).
- ✅ **Careers that can fail or surprise.** Growth no longer catches up on schedule: talent that sits, gets hurt or is
  badly coached falls short for good. Breakouts, busts, stalled years and late bloomers.
- ✅ **Clubs act on it.** Draft boards, trade values, early extensions, cuts and contract asks all use the peak a club
  expects from the potential and speed its scouts see.
- ✅ **Presentation.** Rating-and-potential bar, projection chart, Speed and Trend columns (Roster, Players, Free Agency,
  Draft, team view), how each offseason moved the scouted range.
- 💡 Individual development plans: pick a few young players for extra coaching time (Football Manager), for the CPU too.
- 💡 Work ethic and interview grades in pre-draft scouting reports.

## Depth charts and positions
The owner set the order of this work in October 2026.
- ✅ **Anyone at any slot.** Every depth slot (14 positions plus KR and PR) takes any player, rated
  with that slot's formula on his own attributes, a soft size penalty and a familiarity penalty
  that shrinks with practice reps and game snaps (Madden-style slot OVR plus FM-style familiarity).
  Slot POT, a fit breakdown, an "Everyone" toggle, drag and drop, locks, "keep sorted" and a
  position matrix. The engine plays the slot ratings, and unfamiliar players blow assignments and
  draw more flags. CPU clubs start an out-of-position player when he is far better (news explains it).
- ✅ **Permanent position changes** from the profile and by right-click in the depth chart (he keeps
  learning the new position, with conditioning toward its build), CPU conversions with news, a
  second-position training focus, a Staff Position Report, coach trust in conversions, a mild morale
  effect that depends on personality, CPU two-way use of multi-role stars.
- ✅ **Package slots** with their own depth lists (third-down back, power back, slot receivers,
  jumbo tight end, pass-rush ends and tackles, sub linebackers, nickel and dime backs, third safety),
  rated by their role formula; 13, 20 and 23 personnel; defensive packages matched to the offense's
  personnel (base, nickel, big nickel, dime, quarter, goal line).
- ✅ **Playbook depth:** pre-snap motion (jet, orbit, across, shift) with a Pre-Snap Motion slider;
  duo, split zone, pin and pull, crack toss, QB counter/power and wildcat runs; Spider 2 Y Banana,
  Leak, Scissors, Hoss, Jailbreak Screen and Pop Pass; Palms, Cover 7/8/9, Cover 2 Invert and
  three-high coverages, the Penny front, corner and edge zone blitzes, Amoeba, Double Mug and green
  dogs; the Wide Zone and Three-High systems; custom coverages and motion in playbook JSON.
- ✅ **Special teams** depth: the dynamic kickoff as a competition-committee rule (landing zone,
  touchback at the 30 then 35, declared onsides; adopted when returns die out), named fakes (up-back,
  punter and holder runs and passes, the swinging gate), return to the field, throwback, hold-up
  return, coffin-corner punts, quick kicks, the fair catch kick and the safety free kick.
- ✅ **CPU AI, game day**: film study (situational tendencies, coverage and pressure mix), weekly offensive
  and defensive game plans (coverage-beater concepts, matchups, run side, tendency reads and breaks),
  series and halftime adjustments, injury re-plans, tempo against a tired front (one fixed level for
  every league: no difficulty setting, so a staff is only as sharp as its coaches).
- ✅ **CPU AI, front office**: trade values on the draft-pick scale (stars worth far more than starters),
  packages judged by what they add to the roster, scouting fog on potential, re-signing by priority within
  a cap plan, early extensions for the young core, priorities and the GM hot seat that change behaviour,
  CPU training focus and upside-based playing time.
- ✅ **CPU AI, substitutions**: rotation identity per coach (styles, leverage-aware rotation, protectiveness),
  blowout subs in the final minute only, workload that carries over between games, knocks, questionable
  players playing through injuries, IR shutdowns for clubs out of the race, snap-based development credit.
- ✅ **Game-day inactives** (48 of 53): 47 unless eight linemen dress, the emergency third quarterback,
  hurt and holdout players inactive first, CPU healthy scratches by role, depth, special teams and the
  head coach's habits, the user's own list on the Depth Chart's Game Day tab (or the head coach's),
  inactives in the box score, news and Inbox; inactive players can't take the field in any way.
- 💡 The rest of the depth chart GUI ideas: a game-day preview of who takes the field in each
  personnel group after injuries and rotation; depth warnings fed into the Inbox; "compare at
  slot" for two players; a staff recommendation with its reason, and delegating the depth chart
  to the head coach.

## Later (mostly the Unity port)
- 💡 Delegation per task: let staff handle the depth chart, re-signings, the practice squad or the
  draft (OOTP, FM). Delegation has to be trustworthy, or it forces players to micromanage.
- 💡 Commissioner mode: edit players, teams, schedule and rules. Expansion, relocation and
  realignment; custom draft classes (ZenGM God Mode, Pro Strategy Football).
- 💡 League export and import as plain JSON, real-player import and historical seasons (OOTP,
  ZenGM). A JSON export already exists and is the basis for this.
- 💡 Mock drafts, a deeper combine, scout disagreement and confidence levels in scouting reports.
- 💡 Injury recovery shown as a range, and load-management choices (Madden 26's Wear & Tear).
- ✅ **Coach and executive dynamics**: job security, in-season firings with interim coaches, players' buy-in, coach-GM
  working relationships and power struggles, your coach's trust in you, coaches who learn and age (`coaching.py`).
- ✅ **Vacation mode**: your staff runs the club during a multi-week sim, handles trade offers the way you choose and
  tells you what changed (`vacation.py`).
- ✅ **Officiating crews**: seventeen crews with habits and records of their own, as far apart as the NFL's (`officials.py`).
- ✅ **Rivalries and memory**: rivalries that grow from close games and playoff meetings, first games against an old club, GMs
  who hold grudges over trades, few trades inside a division (`rivalry.py`, `front_office.deal_ask`).
- 💡 Emergent storylines: coaching trees, a weekly recap show.
- 💡 Roles beyond GM: play as head coach or coordinator; apply for jobs; coordinators leaving for
  head-coaching jobs (this already happens for the CPU).
- 💡 Achievements and scenarios ("rebuild this club in 3 years"), owner directives.
- 💡 Accessibility: remappable shortcuts, UI scaling, a density setting.
- 💡 UI patterns for the port:
  - full panels instead of pop-ups;
  - menus that land on content;
  - bookmarks;
  - context action strips;
  - right-click actions on every player name;
  - multi-row bulk actions;
  - swappable dashboard tiles;
  - desktop-first density.

## CPU front offices: further ideas
- Contract structures by GM: front-loading, back-loading, void years.
- A free-agent bidding market (clubs submit offers, the player chooses), and CPU cap casualties that
  weigh dead money.
- Goal-driven CPU-to-CPU trades (a contender whose QB is hurt calls the clubs holding one).
- An empirical draft-pick value chart fitted from the league's own draft history, which each GM
  blends with the "market" chart according to his analytics and risk traits.
- Positional value fitted from the engine itself (wins added per OVR point at each position),
  re-estimated as rules change.
- Practice-squad poaching and waiver claims driven by GM style.
