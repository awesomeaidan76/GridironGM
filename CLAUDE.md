# Gridiron GM — notes for working on this project

A Football Manager–style American football GM game. Python 3 + PyQt6 today; the
simulation will later be ported to C# inside Unity, so the sim must
stay UI-free (see `docs/ARCHITECTURE.md`).

## Running and testing
- Every quick test file at once, each in its own process: `python tools/run_tests.py` (`--all` adds the slow files,
  `--ui` the click-through, words pick files: `python tools/run_tests.py revenue tenders`).
  It runs them with PYTHONHASHSEED=0 (set orders are otherwise random each process, so league results vary);
  `tests/conftest.py` starts every test from default settings (never the player's settings.json) and the same random seed;
  GitHub > Actions > Tests runs `--all --ui` on every pull request.
- Saved leagues for each part of the year (week 6, re-signing, draft, free agency, training camp), BUF as the user:
  `python tools/make_test_leagues.py [folder] [--seed N]` (~35 s, writes `tests/leagues/*.gsav`, not committed: ~7 MB each).
- Play: `python main.py` (Windows users run `Play.bat`, which makes a venv and installs PyQt6).
- UI smoke test (no display needed, uses the strict fake PyQt6 in `tests/fakeqt`):
  `python tools/ui_test.py` — clicks through every screen over two seasons. Must pass before committing.
- Pictures of every screen (needs the real PyQt6, no display): `python tools/ui_shots.py OUT [--save league.pkl]
  [--size 1440x900] [--theme dark|light] [--only home,roster]`; also prints ms per screen, names cut off and stray
  windows (must be 0: a parentless widget shown flashes on Windows as a little box; remove widgets with hide() +
  deleteLater(), never setParent(None), and never setVisible(True) before a widget has a parent). Take
  before and after pictures for every interface change, and look at them.
- Settings (every one reaches the game, careers keep their own, the window only changes what was changed): `python -m pytest
  tests/test_settings.py` (~10 s). A new setting needs a line in `settings.SPEC` and a plain description in `glossary.SETTING_DESC`.
- Playoff field, byes, matchups and draft order (7 a conference by default): `python -m pytest tests/test_playoffs.py` (~20 s).
- Look checks (contrast in both themes, bundled fonts and icons, settings upgrade): `python -m pytest tests/test_theme.py`.
  Colors and spacing come from `ui_theme.py` only. Fonts are built by `tools/make_fonts.py`.
- Windows app: `python tools/build_app.py` on Windows (or `Build App.bat`, or GitHub > Actions > Windows app). Does this
  copy work (new league, every screen, save and load, ms per screen): `python main.py --check FOLDER`. Player files are
  found through `app_paths.HOME`, never `__file__`.
- Main menu summaries of saves (every phase, old and damaged files, no effect on the league):
  `python -m pytest tests/test_menu_summary.py` (~10 s). Icons are drawn by `python tools/make_icons.py`.
- Drawn faces (same person, same face; no effect on the sim's random numbers): `python -m pytest tests/test_faces.py`.
- Depth chart formations (eleven different men, injured men out, package lists): `python -m pytest tests/test_formation.py`.
- Running totals of the match view, read from the play-by-play text, and its box score at any play (`live_stats.box_at`):
  `python -m pytest tests/test_live_stats.py`.
- Match view draws the eleven men a side who are really on the field: `python -m pytest tests/test_match_view.py`.
- Benching on tape (CPU staffs' read on recent game grades, draft-pick investment, in-game QB pulls):
  `python -m pytest tests/test_benching.py`; starting jobs by years in the league against NFL snap counts, starters
  kept from season to season, QB pulls and tape job changes: `python tools/jobs_probe.py [seasons] [seed]` (~20 s a season).
- Reputation and fame (weekly buzz, season ranks, famous rookies, fan favourites, what a name buys on a CPU depth
  chart): `python -m pytest tests/test_reputation.py` (~25 s); how fame is spread over seasons:
  `python tools/rep_probe.py [seasons] [seed]` (~25 s a season).
- Locker rooms (chemistry spread and parts, events a season, captains, what form is worth with `--experiment`,
  partnership levels): `python tools/room_probe.py [seasons] [seed] [--experiment]` (~25 s a season); tests
  `python -m pytest tests/test_locker_room.py`.
- Waivers and players signed off other practice squads (moves a season against the NFL, who they are, whether they play):
  `python tools/wire_probe.py [seasons] [seed]` (~30 s a season; run seeds in parallel); tests `python -m pytest tests/test_waivers.py`.
- Pre-draft homework (visits, character and medical reads, scouts' arguments; each class drafted with and without it, against
  the NFL's slides): `python tools/homework_probe.py [classes] [seed]` (~70 s for 5; run seeds in parallel); tests
  `python -m pytest tests/test_homework.py`.
- Home crowds, rest and travel (home win rate against the NFL's, edge by atmosphere, byes and time zones adjusted for team
  strength): `python tools/crowd_probe.py [seasons] [seed] [--json f.json]` (~30 s a season; run seeds in parallel), then
  `--report f1.json f2.json` to pool leagues; tests `python -m pytest tests/test_crowd.py`.
- Rivalries, trades between division opponents, GMs' grudges, games against an old club: `python tools/rivalry_probe.py [seasons]
  [seed] [--save f.json]` (~25 s a season; run seeds in parallel), then `--report f1.json f2.json`; tests
  `python -m pytest tests/test_rivalry.py`. Nothing in it may touch results on the field. Pictures: `tools/ui_shots.py OUT --only home,rivals`.
- Officiating crews (true spread between crews by kind of flag against the NFL's, playoffs, home margin and points by crew):
  `python tools/officials_probe.py [seasons] [seed] [--save f.json]` (~25 s a season; run seeds in parallel), then `--report f1.json
  f2.json`; tests `python -m pytest tests/test_officials.py` (~25 s). Pictures: `tools/ui_shots.py OUT --only home,crews`.
- Coaches and executives (job security, in-season firings and interim coaches, buy-in, coach-GM working relationships,
  power struggles, coach growth, how long coaches and GMs stay, against NFL coaching changes): `python tools/coach_probe.py [seasons] [seed]
  [--save f.json]`, then `--report f1.json f2.json`
  (~22 s a season); tests `python -m pytest tests/test_coaching.py`.
- Team identities (what clubs are named for by season, traditions, coaches changing systems, league style):
  `python tools/identity_probe.py [seasons] [seed]` (~30 s a season; run seeds in parallel); tests `python -m pytest tests/test_identity.py`.
- Coordinators with systems of their own (who runs each side, system changes a season, against main):
  `python tools/coordinator_probe.py [seasons] [seed]` (~30 s a season); tests `python -m pytest tests/test_coordinators.py`.
- Vacation mode (the staff runs the user's club during multi-week sims: injuries, roster, trade offers, against the
  average CPU club): `python tools/vacation_probe.py [seeds] [first seed]` (~1 min for 4 seeds on 4 cores); tests
  `python -m pytest tests/test_vacation.py`.
- New leagues open at the settled talent level, payrolls under the cap, coaches and GMs with NFL-like stays (`tenures.py`): `python -m pytest tests/test_worldgen.py` (~5 s).
- Usage explorer (play lines against the box score, no effect on results, splits, staff read):
  `python -m pytest tests/test_player_usage.py` (~10 s); pictures: `tools/ui_shots.py OUT --weeks 12 --only usage`.
- Table columns and hover cards (every column for every kind of player, chooser, saved layouts):
  `python -m pytest tests/test_columns.py`; pictures: `tools/ui_shots.py OUT --only hover,columns,roster`.
- Search ranking (players, clubs, screens, glossary): `python -m pytest tests/test_search.py`.
- Glossary coverage (every table header, setting and slider reading explained): `python -m pytest tests/test_glossary.py`.
- Sim calibration vs NFL averages: `python tools/calibrate.py [games] [seed]`.
- Player-level distributions (carry/target shares, 1,000-yard seasons, leaders):
  `python tools/usage.py`.
- Stats against NFL history (full leaderboards, team usage, league rates vs `nfl_history.py`, NFL 1999-2025
  per 17 games): `python tools/stat_history.py [seasons] [seed]` (~20 s a season). Rebuild the reference from
  nflverse CSVs with `tools/nfl_history_build.py`. No stat caps: totals are never limited by season counts.
- Long-run stability / economy: `tools/longsim.py`, `tools/economy.py`.
- The 100-season test: `python tools/century.py 100 <seed>` (~27 min; writes one JSON line per season,
  then a decade-by-decade report including front-office plans, GM styles and firings and the MVP/OPOY
  spread; `--report file.jsonl` re-prints it). Run two seeds in parallel.
- Expected-points table refit (after big engine changes): `python tools/fit_ep.py`.
- Front-office AI checks (lopsided trade offers, fair swaps, a season of re-signings and payrolls):
  `python tools/fo_probe.py [seed] [--season]`.
- Development and potential over a few seasons (talent counts, POT-OVR by age, yearly change, how often
  young players reach their ceiling): `python tools/dev_probe.py [seasons] [seed]` (~25 s a season).
- Careers over many seasons (what potential says about a peak, outcomes against draft-day potential, development speeds,
  what drives growth, what clubs pay for potential): `python tools/career_probe.py [seasons] [seed] [--save f.pkl]`, then
  `--report f1.pkl f2.pkl` to pool leagues (~22 s a season; run seeds in parallel); tests `python -m pytest tests/test_development.py`.
- Rookies who become regular starters by draft round, against the NFL (rounds 5 to undrafted, sleepers, talent):
  `python tools/rookie_probe.py [seasons] [seed] [--save f.pkl]`, then `--report f1.pkl f2.pkl` (~20 s a season; run
  seeds in parallel); tests `python -m pytest tests/test_sleepers.py`.
- Draft class identities and draft eras (talent by position and identity against uniform classes, what the media call each):
  `python tools/class_probe.py [classes per identity] [seed] [--baseline]` (~30 s for 50); tests
  `python -m pytest tests/test_draft_classes.py`.
- Substitutions over one season (snap shares by depth place and coach rotation style, backup QB snaps,
  injuries and knocks, questionable players who played, workloads): `python tools/subs_probe.py [seed]` (~20 s).
- Game-day inactives (CPU choices, injuries, positional coverage, emergency QB, never on the field, old saves):
  `python tests/test_inactives.py` (~1 min).
- Injuries, three outcomes calibrated separately (frequency, severity, availability, roster responses):
  `python tools/injury_probe.py [seasons] [seed]` (~18 s a season); model tests `python tests/test_injuries.py`.
- Is a position locked high or low (90+ and 95+ players, top 25, strongest group by position): `python tools/talent_probe.py
  [seasons] [seed] [--save f.json]` (~30 s a season; run seeds in parallel), then `--report f1.json f2.json` to pool leagues or
  `--fit ...` to refit `ratings.OVR_ANCHORS`; tests `python -m pytest tests/test_rating_scale.py`.
- What skills read by position, and how different players of the same overall are (display scale in `skill_scale.py`,
  never read by the sim; screens use `Player.skill()`, never `attrs`): `python -m pytest tests/test_skill_scale.py`.
- Career years, interceptions and season-record news (`season_form.py`, `records.season_record_news`):
  `python -m pytest tests/test_season_form.py` (~20 s). Aim: league averages within a few percent of the NFL's, big seasons
  a little above it. Leagues differ a lot, so judge big seasons on 48+ seasons.
- Scheme overalls (fit spread by position, starting jobs fit decides, starters' fit by season, production vs fit):
  `python tools/scheme_probe.py [seasons] [seed]` (~25 s a season), or `--fit [leagues]` to refit `scheme_ovr.REF`
  after player creation or growth changes; tests `python -m pytest tests/test_scheme_ovr.py`.
- Offensive system identity (pass rate, depth, personnel, shotgun, QB runs, motion per system): `python tools/schemes.py`.
- Situational proficiency (strengths and weaknesses read from existing ratings, zero on average, small edges in the
  engine): `python -m pytest tests/test_proficiency.py` (~4 s); spread and examples, or a refit of `proficiency.REF`:
  `python tools/proficiency_probe.py [leagues] [seed] [--fit]` (~1 s a league).
- Play library (every play, system and call has its data, words and effects; each call forced through games):
  `python -m pytest tests/test_playbook.py` (~3 s). A new system needs a row in every table that test lists.
- Contract rules (tags, restricted free agents, offer sheets, fifth-year options, payrolls against the cap): `python tools/cap_probe.py
  [seasons] [seed]` (~30 s a season; run seeds in parallel); tests `python -m pytest tests/test_tenders.py`. Pictures of the tag
  window: `tools/ui_shots.py OUT --save LEAGUE_IN_THE_RESIGNING_WINDOW.pkl --only keep`.
- Free agency (rounds of bidding before the draft, `bidding.py`; what CPU clubs offer: `front_office.market_offers`): who reaches
  the market, prices against value, clubs overpaying for a big year, deal lengths against the NFL's, good players left unsigned or underpaid: `python
  tools/market_probe.py [seasons] [seed] [--save f.pkl]` (~20 s a season; run seeds in parallel), then `--report f1.pkl f2.pkl`; tests
  `python -m pytest tests/test_bidding.py tests/test_big_year.py`. A change to what CPU clubs spend must be checked on 1,000-yard receivers in 12+ leagues.
- League revenue and the cap it sets (`revenue.py`), rollover, restructures, post-June 1 releases, spending floor: `python
  tools/cap_probe.py --caps [seasons]` (the cap alone, seconds); tests `python -m pytest tests/test_revenue.py`. The cap year turns over
  when a season ends (`revenue.close_year`); compare payrolls with `Team.cap_limit(cap)`, never the bare cap.
- Check several calibrate seeds before trusting a change: league talent landscapes vary a lot.

## Design rules the owner has set
- Realism first, but outcomes must stay unpredictable and every attribute must matter.
  The base sim is fixed and refined; users can bend it only through settings sliders
  (per league, ZenGM-style, 1.0 = realistic baseline).
- Eras emerge naturally from what happens in each league (talent pipelines, coaching
  trends, rule changes by the competition committee). Never add era presets/options.
- Ratings: OVR/POT 1-99, position-relative; 77 = average starter, 84+ Pro Bowl, 90+ elite
  (roughly 40-60 players league-wide). Depth players read around 70, fringe players in the low 60s and below.
  CPU decisions use `Player.grade` (74 = average starter, before the shown rating is raised), never `Player.ovr` or `pot`
  (use `pot_grade`); formulas tuned on field results use `Player.play_grade`. No star ratings. A settled league has about
  1-3 players at 99 overall (some seasons none), more at 99 potential, and every position can reach 99. Every shown rating (overall, potential, skills, clubs) is colored 90-99 blue,
  84-89 aqua green, 76-83 green, 65-75 lime green, 64 and below red (`ui_theme.rating_color`), on the lines of the tier names
  (`ratings.OVR_TIERS`: Elite 90, Pro Bowl 84, Starter 76, Rotation 71, Backup 65); a 99 overall or potential is a
  rainbow badge (`overall_color`).
- Potential shows as one number, the highest his scouts think he can reach (`Player.shown_pot`), never a low-high
  range. The scouted range behind it is wider the younger the player, and it moves season to season.
- Veterans can make a leap or drop off in any offseason (`development.veteran_swing`); keep the two balanced.
  Growth/decline ages vary by player around position averages (QB/K late, RB early).
- Development breakdowns are shown but are the staff's (imperfect) opinion.
- Glossary must explain every rating, stat and call in plain football language.
- Holdouts: rare (0-3 a season). Playbooks encode real coaching concepts in our own data
  format; never copy third-party playbook files or diagrams into the game.
- The 22-man animated viewer and in-game play calling wait for the Unity version.
- End goal: deep enough that one week can take an hour, and still engaging over 100+ seasons.

## Conventions
- Code files live in `game/sim`, `game/league`, `game/business`, `game/ui` and `game/app` but import by plain
  name (`import league`): `app_paths` puts the folders on the path, and saves store the plain names. Tools and
  tests add the top folder to `sys.path`, then `import app_paths`. `main.py` and `app_paths.py` stay at the top.
- Plain data tables + small functions for anything the port will need (playbook.py,
  defense.py, specialteams.py, advanced.py, negotiation.py, front_office.py).
- CPU decisions (trades, draft, free agency, re-signing, hiring/firing) go through
  front_office.py: owner -> GM personality -> team plan -> one valuation. Add new AI behaviour
  there rather than as ad-hoc rules, and keep it visible to the user (Teams -> Front Offices, news).
- The port target is Unity (C#, UI Toolkit), after the "brains" are finished.
- QoL ideas from the sports-sim research live in docs/ROADMAP.md.
- New saved attributes need defaults for old saves (class attributes on Player/Team,
  `League.__init__` defaults are merged in `League.__setstate__`).
- Keep `docs/ARCHITECTURE.md` and the in-game glossary up to date with sim changes.
