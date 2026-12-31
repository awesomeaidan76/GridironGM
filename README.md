<div align="center">

# 🏈 Gridiron GM

**A deep, Football Manager–style American football general manager game.**

Run a franchise for one season or a hundred: scout and draft, negotiate contracts, build a locker room,
set depth charts, tactics and weekly game plans, then watch a play-by-play simulation built to behave like
real NFL football.

![Version](https://img.shields.io/badge/version-8-1f7a3a)
![Python](https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/UI-PyQt6-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-555)

<img src="docs/screenshots/home.png" alt="The Home screen of a career: next match, division, last result, inbox and league news" width="900">

[Features](#features) · [Screenshots](#screenshots) · [Getting started](#getting-started) ·
[What's new in Version 8](#whats-new-in-version-8) · [Controls](#controls) · [For developers](#for-developers)

</div>

---

## Features

| | |
|---|---|
| **A living league** | 32 clubs, each with an owner, a general manager and a head coach who have personalities, plans and job security. Front offices trade, draft, sign and fire on their own, and the news explains why. |
| **Real football under the hood** | Every snap is simulated with real concepts: personnel groups, formations, pre-snap motion, protections, coverages, blitzes and situational play calling. League stats are measured against NFL history from 1999 to 2025. |
| **Players who are people** | Ratings by position and by scheme, development speed, potential that can be missed, veteran leaps and drop-offs, injuries with staged recovery, reputation and fame, morale and character. |
| **Locker rooms and coaches** | Team chemistry, captains, partnerships between a quarterback and his receivers, coach buy-in, coach-GM relationships and power struggles. |
| **Every tool a GM needs** | An inbox of decisions, a trading block, a five-year cap planner, a depth chart drawn on the field, game-day inactives, scouting and a full draft. |
| **Built for long careers** | Eras emerge on their own from talent waves, coaching trends and rule changes. The game is tested over 100-season runs. |
| **One fair experience** | No difficulty levels. Everyone plays the same league; realism sliders in Settings let you bend it if you wish. |

## Screenshots

<table>
<tr>
<td width="50%"><img src="docs/screenshots/main-menu.png" alt="Main menu"><br><b>Main menu.</b> News, scores, leaders and the next match of your latest career, one click away.</td>
<td width="50%"><img src="docs/screenshots/match.png" alt="Live match view"><br><b>Live match.</b> Follow every play on the field with the play call, the drive and running totals.</td>
</tr>
<tr>
<td><img src="docs/screenshots/depth-chart.png" alt="Depth chart"><br><b>Depth chart.</b> Your lineup on the field for every personnel group, with any player at any slot.</td>
<td><img src="docs/screenshots/player.png" alt="Player profile"><br><b>Player profile.</b> Overall, scheme overall and potential, attributes, ratings history and season form.</td>
</tr>
<tr>
<td><img src="docs/screenshots/roster.png" alt="Roster"><br><b>Roster.</b> Overall, scheme overall, potential, best role, morale and form for the whole squad.</td>
<td><img src="docs/screenshots/draft.png" alt="Draft board"><br><b>Draft board.</b> Scouted estimates, development speed, hype and college honours.</td>
</tr>
<tr>
<td><img src="docs/screenshots/usage.png" alt="Usage tab of a receiver"><br><b>Usage.</b> How a player is used: the staff's read, game-by-game production and splits against the league.</td>
<td><img src="docs/screenshots/league-money.png" alt="League Money screen"><br><b>League Money.</b> What the league earns, how the clubs share it and the salary cap it pays for.</td>
</tr>
<tr>
<td><img src="docs/screenshots/locker-room.png" alt="Locker room"><br><b>Locker room.</b> Chemistry and what drives it, captains, room roles and partnerships.</td>
<td><img src="docs/screenshots/home-dark.png" alt="Home screen in the dark theme"><br><b>Light and dark themes.</b> Plus a color-blind friendly palette in Settings.</td>
</tr>
</table>

## Getting started

### Windows (recommended)
1. Install Python 3 from [python.org](https://www.python.org/downloads/) and tick **Add python.exe to PATH**.
2. Download this repository (**Code → Download ZIP**) and unzip it into a new folder.
3. Double-click `Play.bat`. The first launch installs PyQt6, which takes about a minute.
4. For a desktop icon, choose **Add desktop icon** in the main menu. From then on, double-click the icon to
   play, with no console window.

### Windows app, without Python
On GitHub open **Actions → Windows app**, press **Run workflow**, wait for the green tick, open that run and
download **Gridiron GM for Windows** at the bottom (you must be signed in). Unzip it anywhere and double-click
`Gridiron GM`. You can also double-click `Build App.bat` to build the same app yourself in `dist`.

### macOS and Linux
```
pip install PyQt6
python main.py
```

### Bringing your careers over
Choose **Bring my careers over** on the start menu and pick your old game folder (nothing in it changes), or copy
the `saves` folder from your previous version. Copy `settings.json` and `ui_state.json` too if you want the same
settings and table layouts. Saves from earlier versions load in Version 8.

## What's new in Version 8

Version 8 is the biggest update so far: a completely redesigned interface, a Windows app, and a new layer of
people and personalities on top of a simulation that is now checked against 27 years of NFL history.

### A new look
- **Redesigned interface** on every screen, with light and dark themes, new fonts and clearer tables.
- **Main menu** that shows the news, scores, leaders and next match of your latest career, plus new
  **New Career** and **Load Game** screens and a game icon.
- **Sidebar navigation** with back and forward, a club header on every team screen, and **search for anything**
  with Ctrl+K (players, clubs, coaches, screens and glossary terms; `wr buf` works too).
- **New Home screen** with the next match, the last result, team leaders, an injury report and decisions
  waiting on you.
- **Drawn faces** for every player and coach, and your own pictures through the `graphics/` folder.
- **Depth chart on the field** and a **new match view** with the play call, the drive and running totals.
  The win probability graph is gone. A redesigned **Game Center** has the box score, snaps and grades of any played game.
- **Customize window**: club names, colors and logos, your own game logo and main menu picture.
- **Color-blind friendly colors**: blue to orange instead of green to red.
- **Clear rating colors**: 90-99 blue (Elite), 84-89 aqua (Pro Bowl), 76-83 green (Starter),
  65-75 lime, 64 and below red, and a rainbow badge for a 99.
- **Hover help** on every table header, setting and slider, explained in plain football language.
- **Tables your way**: pick, move and widen columns, and hover over a player for a quick card.
- **Live box score**: open the box score as it stands at any point of a match you are watching.
- **Settings** fixed, regrouped and explained in plain words.
- **A Windows app** that runs without Python, and a desktop icon.

### New management tools
- **Inbox**: trade offers, holdouts, expiring deals, extension candidates, injuries and roster limits, most
  urgent first, with buttons to act on them right there.
- **Trading block**: put players and picks on the block and collect offers from every club, plus a
  **"What would make this work?"** button on the Trades screen.
- **Cap planner**: five seasons of cap space, dead money and contracts, with a preview of any extension.
- **Any player at any slot** on the depth chart, rated at that slot, with a position matrix, drag and drop,
  locks and auto sort.
- **Position changes and second-position training**, and CPU clubs that use two-way stars.
- **Package slots**: third-down and power backs, slot receivers, pass rushers, nickel and dime backs, and
  13, 20 and 23 personnel.
- **Game-day inactives**: up to 48 of 53 dress each week, with an emergency third quarterback.
- **Usage tab** on every player's page: his production split by situation, a comparison with his position, the
  staff's read on whether he is misused or underperforming, and a film room listing every play.
- **Tags, tenders and options**: franchise and transition tags, restricted free agents, offer sheets both ways and
  the fifth-year option.
- **A real salary cap**: league revenue sets it. Unused room rolls over, deals can be restructured, dead money can
  be split, and clubs have a spending floor. The new **League Money** screen shows where the money comes from.
- **Vacation mode**: during multi-week sims your staff can run the club (depth chart, injuries, injured reserve,
  roster limit), and you choose whether trade offers stop the sim, are turned down or are left to the staff.
  A summary shows what changed.

### Players and ratings
- **Scheme overalls**: a player's rating in each club's system. An elusive receiving back rates lower in a
  power-run offense than in one that throws to him.
- **Potential and development overhaul**: every player develops at his own speed, and coaching, playing time,
  work ethic and health decide how much of his ceiling he reaches. Late bloomers, busts and stalled careers
  all happen.
- **Potential is one number**, the highest his scouts think he can reach. The scouted range behind it narrows
  as he gets older.
- **Veteran leaps and drop-offs** in any offseason.
- **A rating scale that reads like the NFL**: 77 is an average starter, 84 and up a Pro Bowler, 90 and up elite.
  A settled league has one to three 99 overalls, any position can reach 99, and the best quarterbacks stand out.
- **Skills that fit the position**: skills read on a scale of the player's position, and two players with the same
  overall can be very different. Overalls are balanced so any position can rise to the top.
- **Situational strengths and weaknesses**, read from a player's existing ratings and used on the field.
- **Draft classes with an identity**: 29 kinds of class, from quarterback classes to weak ones with a few
  franchise talents, plus draft eras that come and go. Each class is judged again four seasons later.
- **College careers** for every prospect: programs, conferences, schedules, awards and box scores, with production
  that clubs weigh in their own way.
- **Late-round finds**: sleepers the whole league underrates and a full undrafted pool, so rounds 5 to undrafted
  produce regular starters nearly as often as in the NFL.

### People and personalities
- **Reputation and fame** that grow with performance and team success. Some rookies arrive famous, fan
  favourites earn loyalty, and fame fades with a long slump.
- **Locker rooms**: team chemistry built from morale, leadership, continuity, results and friction. Captains,
  room events, and partnerships between a quarterback and his receivers and along the offensive line.
  Name your own captains.
- **Coach and executive dynamics**: job security, player buy-in, coach-GM working relationships, power
  struggles, in-season firings with interim coaches, and coaches who grow and age.
- **Benching on tape**: CPU staffs move players up and down the depth chart on recent game grades, give high
  draft picks a chance and may pull a struggling quarterback during a game. How much a coach trusts the tape,
  a star's name or a fan favourite depends on the coach.
- **Team identities that evolve**: season identities, club traditions and coaches who change systems.
- **Substitutions by coach style**: rotation habits, workloads that carry over, knocks, questionable players and
  clubs out of the race playing their kids.

### The simulation
- **Stats grounded in NFL history**: leaderboards, team usage and league rates are checked against NFL seasons
  from 1999 to 2025, and there are no stat caps. A few players each season have a career year, and
  the news follows season records as they are chased, tied and broken.
- **A new injury model**: risk comes from the plays a player is actually in, durability is separate from injury
  history, severity is graded on its own, recovery is staged with temporary penalties, and only some serious
  injuries leave lasting damage.
- **CPU game day**: film study, weekly game plans, tendency reads and in-game learning.
- **More football**: pre-snap motion on more than half of all snaps, new runs, passes and coverages, and new
  offensive and defensive systems. Running offenses look for mobile quarterbacks.
- **Smarter front offices**: trade values on the draft-pick chart's scale, packages judged by what they add,
  scouting fog on other clubs' young players, and realistic re-signing and payrolls.
- **A free agency that fights back**: the market opens before the draft and runs in five rounds. Clubs bid against each
  other and against you, players pick the offer that suits them best, and if you're outbid you get one chance to raise.
- **Leagues that start ready**: new leagues open at the talent level they settle at, with seven playoff teams per
  conference by default, as in today's NFL.
- **One fixed experience**: the difficulty setting and the "owner can fire you" switch are gone. Every owner can
  fire you. The realism sliders (trade willingness, free-agent aggression, holdouts, firing frequency) stay.

## Controls

| Action | Shortcut |
|---|---|
| Continue | Ctrl+Space |
| Save | Ctrl+S |
| Search players, clubs, coaches, screens and glossary terms | Ctrl+K |
| Back / Forward | Alt+Left / Alt+Right |
| Shrink or widen the sidebar | Ctrl+B |
| Full screen on or off | F11 |
| Leave a player or club page | Escape |

- The **Sim** menu jumps further ahead: to the trade deadline, the end of the season and more.
- Tables remember how you sorted them, and filter chips remember your choice.
- **Game → Main Menu** returns to the main menu; **Game → Customize** changes names, colors and pictures.
- **Settings → Display → Good and bad colors** switches to the color-blind friendly palette.
- The **Game** menu also has Save As, Load, Export League to JSON and Settings.

## Previous versions

<details>
<summary><b>Version 7</b>: CPU front offices with personalities, team plans, raw and polished prospects</summary>

- **CPU front offices with personalities.** Every CPU club has an owner, a general manager and a head coach.
  Owner types include Win-at-All-Costs, Patient Steward, Penny-Pincher, Meddler, Showman and Trigger-Happy.
  Twelve GM styles, from Analytics Disruptor to Quarterback Whisperer, each with his own twist, plus coach
  styles and power structures (GM-led, Coach-led, Owner-run).
- **Team plans.** Each club picks a plan every offseason and reviews it at the trade deadline: All-In, Contend,
  Last Dance, Playoff Push, Stay the Course, Retool, Youth Movement, Rebuild, Tank or Cap Reset. The plan drives
  trades, the draft board, free agency, re-signings, who plays and which coach gets hired. GMs learn from their
  draft hits and misses, owners fire GMs and coaches who miss the mark, and front-office fashions spread when
  they win titles.
- **Potential.** About one in six young players is *Raw* and breaks out or busts more often; *Polished* players
  are easier to project.
- **Development speed.** Every player develops at his own pace (Slow, Steady, Quick or Rapid).
- **Awards.** The MVP is judged against each position's starters, and Offensive Player of the Year is spread
  across positions.
- **Slow era drift.** Generational talent waves at each position, and a league football culture that drifts
  with what keeps working.
- **Quality of life.** A shortlist with alerts, a player comparison view, sims that stop when a starter is hurt
  or an offer arrives, and "Sim to the trade deadline".
</details>

<details>
<summary><b>Version 6</b>: line play, game grades, situational football, offensive identities</summary>

- **Line play.** Every pass rusher is matched against the blocker assigned to him (double teams, chips, blitz
  pickups); the blocker he beats is charged with the pressure or sack. New stats: pressures and sacks allowed,
  pass-rush win rate, double-team rate, run-block win rate, pancakes, yards before and after contact.
- **Game grades (0-100)** for every player every game, with season grades that drive the All-Pro team and awards.
- **Situational football.** 4th-down and 2-point calls based on win probability and each coach's
  aggressiveness, two- and four-minute offense, smarter timeouts, spikes, icing the kicker, onside timing and
  last-play laterals.
- **Offense.** Each coordinator has his own situational habits, systems look clearly different, and quarterbacks
  work through progressions, spot blitzes and check down or force throws depending on who they are.
</details>

<details>
<summary><b>Version 5</b>: fatigue and rotation, snap counts, defensive game plans, per-league settings</summary>
</details>

## Project layout

| Folder | What is in it |
|---|---|
| `saves/` | Careers, autosaves and JSON exports (created on first run) |
| `graphics/` | Your own club logos and player or coach photos (Game → Open Graphics Folder explains how) |
| `playbooks/` | Your custom plays in JSON; see [`docs/PLAYBOOK_FORMAT.md`](docs/PLAYBOOK_FORMAT.md) |
| `docs/` | [`ARCHITECTURE.md`](docs/ARCHITECTURE.md) (how the sim works), [`ROADMAP.md`](docs/ROADMAP.md) and screenshots |
| `tools/` | Calibration scripts that compare the sim with NFL numbers, probes and the UI test |
| `tests/` | Automated checks, and a strict fake PyQt6 in `tests/fakeqt/` used by the UI test |
| `assets/` | Fonts, icons and the parts for drawn faces (from facesjs, Apache 2.0) |

## For developers

The simulation is plain Python with no interface code, so it can later be ported to C# in Unity. The interface
is PyQt6. Read [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) before changing the sim, and
[`CLAUDE.md`](CLAUDE.md) for the full list of checks and probes.

```
python tools/ui_test.py              # clicks through every screen over two seasons (no display needed)
python tools/ui_shots.py OUT         # renders every screen to PNG (needs the real PyQt6)
python tools/run_tests.py            # quick test files at once (--all adds the slow ones, --ui the click-through)
python tools/make_test_leagues.py    # saved leagues for five parts of the year, for testing
python tools/calibrate.py            # league averages against the NFL
python tools/stat_history.py         # leaderboards and rates against NFL 1999-2025
python tools/century.py 100 <seed>   # the 100-season stability test
```

The full set of tests also runs on GitHub for every pull request.
