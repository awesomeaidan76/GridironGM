# Gridiron GM — architecture and porting notes

This document explains how the game is put together, so that the simulation
can later be rebuilt in C# inside Unity. The Python code is the
working design prototype. Every rule below already exists and is tested
there, so porting is a matter of translating it, not inventing it.

## Where the files are
The game's code is sorted into folders only to be easier to find: `game/sim` (the match engine), `game/league`
(players, teams, seasons, the draft, coaches, records), `game/business` (front offices, trades, free agency, contracts,
the cap), `game/ui` (every screen) and `game/app` (saving, settings, the app check, the desktop icon). `main.py` and
`app_paths.py` stay in the top folder. Importing `app_paths` puts the folders on the import path, so every file keeps its
plain name (`import league`, never `game.league`): saves store those names. A tool or test adds the top folder to
`sys.path`, then imports `app_paths`; tests that read the source use `app_paths.code_files()` / `code_file(name)`.
New files go in the folder that fits; `gridiron.spec` already searches every folder.

## 1. Layers

```
┌──────────────────────────────────────────────────────────────┐
│ UI (PyQt6 today, Unity UI Toolkit later)                     │
│   ui_main.py, ui_shell.py, ui_home.py, ui_screens_*.py,      │
│   ui_profile.py, ui_dialogs.py, ui_live.py, ui_menu.py,      │
│   ui_depth.py, ui_tactics.py, ui_card.py, ui_art.py,         │
│   ui_customize.py, ui_locker.py, ui_widgets.py,              │
│   ui_columns.py, ui_hover.py,                                │
│   ui_theme.py, ui_stats.py, ui_usage.py                      │
├──────────────────────────────────────────────────────────────┤
│ Game flow (no UI code at all)                                │
│   season.py   — the Continue button: weeks, playoffs, phases │
│   vacation.py — the staff runs the user's club during a sim  │
│   inbox.py    — decisions waiting on the user (to-do list)   │
│   save_manager.py — save / load / JSON export                │
│   menu_summary.py — what the main menu shows about a save    │
├──────────────────────────────────────────────────────────────┤
│ League systems                                               │
│   free_agency.py, trades.py, market.py, draft.py,            │
│   draft_classes.py, college.py,                              │
│   roster_rules.py, staff.py, development.py, awards.py,      │
│   records.py, eras.py, committee.py, schedule.py,            │
│   contracts.py, negotiation.py, capplan.py, glossary.py,     │
│   reputation.py, benching.py, locker_room.py, coaching.py,   │
│   player_usage.py                                            │
├──────────────────────────────────────────────────────────────┤
│ Match engine                                                 │
│   engine.py (+ playbook.py, defense.py, specialteams.py,     │
│   advanced.py, weather.py, injuries.py)                      │
├──────────────────────────────────────────────────────────────┤
│ Data model                                                   │
│   player.py, team.py, coach.py, league.py, ratings.py,       │
│   stats.py, settings.py, names.py, worldgen.py, tenures.py   │
└──────────────────────────────────────────────────────────────┘
```

Rule of thumb: nothing below the UI line imports PyQt. In Unity, the
bottom four layers become a plain C# assembly (an assembly definition with no
`UnityEngine` references, so it also builds and tests outside the editor).
A thin `MonoBehaviour` or service owns the league; UI Toolkit screens read
from it and call its commands.

**The look.** `ui_theme.py` holds every color, the spacing constants (`PAGE`, `ROW`, `GAP`, `PAD`) and the
stylesheet; screens never write their own color or gap numbers. Two palettes, dark (default) and light, share
the same keys. All text is at least 4.5:1 against the panels (`tests/test_theme.py`). Fonts are bundled in
`assets/fonts` (Gridiron Text, built from Archivo with equal-width Libre Franklin digits, for reading; Gridiron Display, the
same design set wider, for titles; built by `tools/make_fonts.py`, under the Open Font License) and small icons in `assets/icons`.
Tables go through `ui_widgets.DataTable`: name columns are never narrower than their longest name (the table
scrolls sideways instead), headers line up with the values under them, and overall ratings are drawn as colored
chips. `settings.LOOK_VERSION` moves people who never changed the old look to the new one and leaves their own
choices alone. `tools/ui_shots.py` draws every screen to pictures.
Ratings from 1 to 99 take their color from `rating_color` (floors 90/84/76/65, the lines of the tier names in `ratings.OVR_TIERS`; a 99 overall or
potential is a rainbow badge, `overall_color`); levels that are not ratings
(coaches, facilities, the owner) from `scale_color`.

**The window frame.** `ui_shell.py` holds what surrounds every page: the sidebar (`NAV` lists the five groups of
screens; Ctrl+B shrinks it to icons), the band in the club's colors with the group's tabs, and the search box
(Ctrl+K). A screen's `set_subtitle` text appears beside the tabs. Search itself is `search.py`, which has no UI code.
`ui_main.py` keeps the history as `(screen, about)` pairs, so Back also returns to a player or club page.
`ui_profile.py` holds those pages (`PlayerPage`, `TeamPage`): `MainWindow.open_player(id)` and `open_team(abbr)`
open them from anywhere. Tasks that end in a decision (contract offers, position changes) stay dialogs.

**Home and the player page.** `ui_home.py` is the first page: next match (or what the phase asks of you), division,
last result, leaders, decisions, injuries and news. It only reads the league. The player page opens on an Overview
tab: skills, ratings history with the staff's projection, this season, career and a profile column.

**The player card.** `ui_card.py` is the summary beside the Players, Free Agency and Draft tables: it follows the
table's selection and carries that screen's buttons. A prospect's card shows only what your scouts believe, never his
real skills. On draft day nobody is selected until you click, so a refilled board can't put the wrong man on the button.

**Table columns.** The user can drag any table's headers to move columns, drag their edges to widen them and
right-click a header to hide, show or reset them; `DataTable.remember(key)` keeps it all in `ui_state.json`, by column
label. `ui_columns.py` lists every column a player table can show; a screen gives its table a chooser with
`ColumnSet(...).connect(...)`. A new player column goes in `COLUMNS` with a glossary entry (`COLUMN_DESC`). Spare width
is shared between columns unless the wide one holds longer text (`DataTable.spread`).

**The hover card.** `ui_hover.attach(table, main)` opens a card (season, career, top ratings) when the mouse rests on a
name. It follows the player card's rules: a prospect shows only what your scouts believe.

**The match view.** `ui_live.py` replays the recorded snaps: the play on the field, both sides' calls, the drive, the
feed and running team totals. The engine keeps only final totals, so `live_stats.py` (no UI) adds them up from the
play-by-play text; a few games drift by a play or two (a fumbled sack's yards are not in the text), and the official
totals replace them at the final whistle. Games without play diagrams (CPU games, old saves) show the whole field.
The play is drawn at true scale (one yard is the same length across and up the field; a man's token is about
a yard and a half wide): the camera holds the formation sideline to sideline and moves up with the ball. Only the man with the ball (or the pass's target) moves; the rest hold their spots. Every man
shows his position and jersey number, and "On the field" under it lists all 22. The engine adds the passer, the line
and the defense to each play diagram (`_diag_people`, no random numbers); older diagrams show positions only.
If the wording of a play changes in the engine, check `live_stats.py` and `tests/test_live_stats.py`.
In watched games (the user's, the ones with diagrams) the engine also writes `GameResult.stat_tape`: one line
(play-by-play index, player id or club, stat, value after) each time a box-score stat changes, through `st`/`ts`, a
penalty that wipes out a play and the end of a red-zone touchdown drive. It takes no random numbers. `live_stats.box_at(res,
shown)` rebuilds the player and team box score after the first `shown` lines (snaps and grades left out); with every
line shown it equals the official box score. The Box Score button opens that box score over a waiting match
(`LiveBoxDialog`); Final, or a match played to its end, goes on to the Game Center for that game (`show_box`, read by
the main window after the dialog closes). CPU games and old saves have no tape: there the button plays the match out.

**The depth chart.** `ui_depth.py` draws the lineup on a field the width of the screen (`Field`), each starter (`Spot`)
with his backups in smaller lines under him (`formation.backups`). Two boxes in the open grass show how each group rates
(`formation.group_ratings`) and what a coach would point at (`formation.notes`). The strip below holds the slot you
clicked: its men as cards (`ManCard`) beside their key skills, or its full list with every button. Which men stand where
is data in `formation.py` (no UI code): personnel groups and defensive packages, together covering every slot, filled in
the order the engine uses (one spot per man, package lists set by hand first). Each unit stands in two bands, by the line
of scrimmage and behind it. On offense nobody stands past the line and seven men are on it; the defense faces it from the
other side. `Field._place` picks the largest faces that fit. Dropping a player on a spot, from the list, a card or
another spot, starts him there (`_put_on_field`).

**Faces and badges.** `faces.py` (no UI code) draws a person as SVG from their id with its own dice, so a face is
always the same, needs nothing in the save and never disturbs the simulation. The parts in `assets/faces/` come from
facesjs (Apache 2.0). `ui_art.py` turns faces and club badges into pictures, caches them, and uses your own files
first when they exist: `graphics/logos/NOL.png`, `graphics/players/<name>.png`, `graphics/coaches/<name>.png`
(Game > Open Graphics Folder, then Reload Graphics).

**Customize.** `ui_customize.py` (Game > Customize) changes a club's city, nickname and two colors, which are saved
on its `Team`, and its logo, the game's logo and the main menu's picture, which are copied into `graphics/`. It is
looks only: nothing in the simulation reads them. A club's three letters are its key everywhere, so they can never
be changed. Pictures that are replaced move to `graphics/replaced/`. The originals come from `league.TEAM_DATA`.

**Where files are.** `app_paths.py`: CODE holds the game's own files, HOME the player's (saves, settings, graphics,
playbooks, error log). From source they are the same folder; in the Windows app HOME is the folder with the .exe.
Never build a path to a player's file from `__file__`. The app is made by `tools/build_app.py` (PyInstaller,
`gridiron.spec`); `.github/workflows/windows-app.yml` builds it on Windows and runs `app_check.py` in it.

**Before a career is open.** `ui_menu.py` holds the main menu, New Career and Load Game. Every save writes a small
JSON file next to itself (`career.gsav.json`, built by `menu_summary.build`) with the club, latest scores,
headlines, leaders and division table, so the menu and the Load screen never have to open the league. The file
is a display copy: it is rebuilt when missing or out of date, a failure to write it never stops a save, and
building it leaves the league and the random numbers untouched. `shortcut.py` makes the Windows desktop icon.
People in it carry what a drawn face needs (`menu_summary.person`). `save_manager.bring_over` copies saves, pictures
and playbooks from another game folder without replacing anything.

## 2. Data model

| Object | Key fields |
|---|---|
| **Player** | `attrs` (≈60 raw attributes, 1-99; shown through `skill()`), `hidden` traits (consistency, work_rate, temperament, adaptability, ambition, big_game), `pa`, cached `_ca` (1-200), position, archetype, age, `curve_shift` (personal growth/decline ages), contract `{salary, years, signed, length, bonus, guaranteed, guar_left}`, injury `{name, region, tier, weeks, total, est, season_ending, lasting}`, `recovery` (return period), `recur` (recurrence by region), `cond` (conditioning), `inj_clock`, `lasting`, morale, reputation, `season_stats`/`playoff_stats` (counters), `career` {year: stats}, flags `ps` (practice squad), `ir` (injured reserve), `holdout`, `inactive` (game day only), `potw` |
| **Team** | roster (list of Player; PS and IR players stay in it with flags), `depth_overrides`, `tactics` (user sliders 0-100), coach, `staff` {role: StaffMember}, `scouts`, `owner`, facilities, scouting, dead_cap, history |
| **Coach** | ratings 1-20 (offense, defense, development, motivation, game_management, adaptability, discipline), offensive and defensive scheme, `tendencies` (pass_lean, deep, outside, qb_run, heavy, tempo, screen, committee, play_action, rpo, trick, blitz, zone, two_high, aggression) |
| **League** | teams, structure (conference → division → teams), phase, week, schedule, results, standings, draft class and order (`draft_order` (round, pick, owner), `draft_orig`, `draft_comp`), `pick_owner`, free_agents, history, news, `pipeline` (talent per position group), `archetype_weights`, `rules` (competition committee), `gm` (owner confidence, reputation, history), `game_records`, `weekly_awards`, `negotiations` |

**Ratings.** `ca = (weighted_avg(attrs, position) - 20) * 2.6`, clamped to
1-200. The rating built from it (the grade) is position-relative:
`74 + 8.7 * (ca - mean_pos) / sd_pos`, softened above 86. Each position is
anchored to the distribution of its starters (`ratings.OVR_ANCHORS`).

*Even across positions.* `OVR_ANCHORS` are fitted on settled leagues (8 leagues, 88 seasons) so that the average
starter reads the same everywhere and players at 90+ go with starting jobs to the power 0.35: about three to four a
season at a one-starter position, five to six where a club starts two, six to seven where it starts three. The first anchors,
measured on new leagues, had running backs and linebackers reading high and tackles, edge rushers and tight ends low
in every league. The anchors are fixed numbers, never recomputed from the league: that is what lets a position have a
golden age or a drought. `FIELD_ANCHORS` keep the first numbers for whatever was tuned on results or decides who
enters the league (`play_grade`, sleepers, `eras._scarcity`), so a refit changes ratings and the club decisions that read
them, not the games. Refit with `tools/talent_probe.py --fit` (at least eight leagues), then update
`draft_classes.BOARD_NORM`.

*The top of the scale.* Above 86 (`TOP_KNEE`) the grade bends toward 103 (`TOP_SCALE`), so 99 is rare but
reachable; it used to bend toward 99 and nobody could get there. A position whose best possible player (CA 200)
would fall short is stretched above 86 until he reads 99 (`TOP_REACH`). Quarterbacks above a grade of 80
(`QB_KNEE`, about the league's top eight to ten) are spread further apart (`QB_STRETCH`), because the best of them
read lower than the best at other positions; the rest read as before. Attributes and ability are untouched, and
the formulas tuned on how players perform (target shares, expected game grades, the odds a star drops off) read
`Player.play_grade`, the scale without the raised top, so only club decisions that read the grade can move. `TOP_SCALE` sets how often 99s appear, in overall and potential alike.

Two scales come from that number. `Player.grade` is what clubs decide by (trade value, cuts, re-signings,
inactives, target shares): 74 is an average starter, and below 62 it falls 0.62 points per point. `Player.ovr` is
what the user reads: 90 takes a grade of 91.5 (`ELITE_GRADE`, so a settled league has about 45 to 60 players at 90 or
more; at a grade of 90 it had 57 to 80), above that a grade of 94.5 reads 95 and 99 reads 99 (`SHOWN_ELITE`), below it a straight line
from 90 down to 74 at a grade of 70 (`SHOWN_KNEE`), then `SHOWN_LOW` (0.47) points
per point of ability. Grades of 95, 92, 82, 74, 64 and 55 read 95, 91, 83, 77, 71 and 65. It was set by comparing whole 53-man
rosters, rank by rank, with published NFL player ratings, which run higher in
the middle and at the bottom. Order never changes. New CPU rules must use `grade`, so the look of the scale can never
move the sim. Team ratings are not raised (74 is still the average club).

**What the skills read** (`skill_scale.py`). The engine plays raw `attrs`. A raw 70 does not mean the same at every
position (receivers and corners are so fast that an average starter's technique sits in the high 60s), so the screens,
hover cards and the JSON export show `Player.skill(key)`: `SKILL_SCALE` holds, per position and skill, the raw number of an
average starter and what it should read next to the rest of the league (receivers' hands 83, tight ends 79, backs 68,
corners 60). 99 stays 99, the order never changes, below the average starter a raw point reads as 0.8. A converting
player moves from his old position's scale to the new one as his familiarity grows. Nothing in the sim may read this
file, so a reading can be moved without changing a result; new screens must use `skill()`, never `attrs`.

**Same rating, different player.** `generate_player` gives every man his own strength or weakness in each group of
related skills at his position (`player.PROFILE_GROUPS`, `PROFILE_SD`, `PROFILE_SD_BODY` for the body, and for half of
them a `QUIRK`: one skill far above and one far below the rest), on top of the archetype, then moves everything together until
the ability is on target. A 92 receiver's hands read anywhere from the high 70s to 99. Players already in a save keep
what they have; new leagues and new draft classes have the variety.

**A new league** (`worldgen.py`) opens at the talent level leagues settle at after about five seasons (mean shown
overall 71, about 44 players at 90+, one or two at 99), so the first season plays like the tenth. `SLOT_MEANS` (by
place in a club's depth), `SLOT_SD` and `AGE_EDGE` (players of 26 and up are better than their slot, younger ones a
little worse) were fitted to settled leagues rank by rank; 300 free agents are on the market. Payrolls start at about
89% of the cap; a club with a cheap roster opens with slightly generous deals and dead money (`OPENING_*`), or its empty room
would roll over year after year. Refit them if draft classes or growth change where leagues settle.

**Team ratings.** `Team.unit_ratings()` averages the starters' slot ratings into units (QB, RB, WR, TE,
OL, DL, LB, DB, ST) and OFF, DEF and OVR. The 1-99 team rating is the club's standing in its own league:
`League.unit_scale()` (cached like `strength_order`) holds each unit's league mean and a spread that blends
this league's (variance) with a typical league's (`ratings.UNIT_SPREAD`, `UNIT_SPREAD_BLEND` 0.5), and
`ratings.unit_ovr(value, unit, scale)` = `74 + 6.5 × (value − mean) / spread`, softened like player OVR.
`League.team_rating(team, unit)` is what screens show. Without a scale, `unit_ovr` falls back to the fixed
`UNIT_ANCHORS` of a freshly generated league.

**Role ratings** re-weight a position's attribute weights with the
archetype's modifiers (`ratings._role_weights`).

## 2b. Depth charts and playing out of position: `position_fit.py`, `team.py`

**Slots.** The depth chart has the 14 positions plus KR and PR
(`position_fit.DEPTH_SLOTS`, starters per slot in `STARTERS`, how deep the
engine reads each list in `GAME_DEPTH`). Any player can be listed at any slot.
A slot's pool is the players whose own position it is plus anyone listed there
(`Team.depth_overrides[slot]`, the user's order) or chosen by a CPU staff
(`Team.cpu_oop`). `Team.depth(slot)` returns the pool in order: listed players
first, then the rest by `depth_score` (rating at the slot, `NATURAL_BONUS` = 8
CA at his own position, plus for CPU clubs the youth boost and a name credit,
`reputation.depth_credit`: `substitutions.REP_DEPTH` (4 CA) × `name_weight`, at most 10 CA; see §2f).
`Team.depth_auto` keeps every slot sorted by that score; `depth_locks[slot]`
holds players at their place whenever a slot is sorted. `auto_order` adds a
player from another position only when he beats the weakest natural starter by
the bonus and doesn't start anywhere else.

**Slot rating.** `Player.rating_at(slot)` is the player's own CA at his
position, and elsewhere `position_fit.slot_ca`: the slot's formula
(`ratings.compute_ca`) on his attributes plus `slot_deltas(p, slot)`:

- *Size fit.* Weight beyond the slot's normal range (`player.SIZE` mean ±
  `SIZE_TOL` = 1.25 sd), in sd, softly capped at `SIZE_CAP` = 4: every
  non-mental attribute the slot weights loses `FRAME` (2.2) per sd, plus
  `UNDER_ATTRS` (strength, blocking, shedding, run stopping, tackle-breaking,
  balance, hit power, tackling) when light, or `OVER_ATTRS` (speed,
  acceleration, agility, jumping, stamina) when heavy. QB, K and P ignore size.
- *Familiarity* (0-100; 100 at his own position). `Player.familiarity`
  {slot: value} holds what he has learned; otherwise he starts at
  `RELATED[own][slot]` (`DEFAULT_START` = 5). The penalty is
  `FAM_MAX (18) × ((100 - f) / 100) ^ 1.35` attribute points: mental attributes
  in full, techniques his own position never uses (or any slot he knows at 90+)
  at `NEW_TECH` (0.7), the ones it does at `KNOWN_TECH` (0.3). Physical
  attributes are never affected.

The match engine adds the same `slot_deltas` to his attributes on every snap he
plays at that slot, so the rating and the sim agree. Natural ratings never
change. POT at a slot (`slot_pot_ca`, `Player.pot_range_at`) is the rating at
full familiarity plus his remaining growth × the share of the slot's formula
his own position's weights cover (`coverage`). Results are cached per player
(`_fit_cache`, cleared by `recalc` and familiarity changes, never saved).

**Learning** (`weekly_learning`, called from `season._post_week` and after
each playoff round): a player on a slot's list who isn't natural there gains
`learn_rate × PRACTICE_SHARE (0.5) × reps` a week (reps 1.0 for starters, 0.6
for the next man, 0.3 for the one after him), plus `learn_rate × 0.5 × min(1, snaps/45)`
from the snaps he played there (`GameResult.slot_snaps`). `learn_rate =
(3 + 0.12 × starting familiarity) × max(0.4, 0.55 + 0.9 × adaptability/100 +
(awareness - 60)/200)` (adaptability is a hidden trait): about four weeks for tackle to guard, more than a season for
receiver to corner. Each offseason (`offseason_decay`) a player keeps 90% of
what he learned above his starting point at a slot he played last season, 65%
otherwise.

**CPU clubs** (`front_office.weekly_depth`, weekly and at season start): any
non-starter who rates at least `oop_margin` CA above the weakest natural
starter at a slot starts there (`OOP_MARGIN` 17, minus up to 6 for reputation
over 50, minus 0.4 per point of the head coach's adaptability over 10, at
least 7). One move per slot, one slot per player; news on each new move.
Injury cover on game day stays in `Team.lineup` (`FALLBACK` positions, then
the whole roster, by rating at the slot).

**Game-day inactives** (`front_office.gameday_inactives`, called from
`game_week_prep` after the play-hurt calls; rules in `roster_rules`): of the
active roster (not PS or IR) `roster_size - GAMEDAY_INACTIVE` (48 of 53) dress,
one fewer unless `GAMEDAY_OL` (8) of them are tackles and guards. Sidelined and
holdout players are inactive first. `choose_inactives` (pure, so the Game Day
tab previews it) never sits a starter at any slot, a package starter or a
returner, and sits the healthy players with the lowest `scratch_value`: OVR,
+12 inside `GAME_DEPTH` at his position (+4 for the next man), +6 as a package's
first backup, special-teams value `(st_value - 60) × 0.30 × (0.6 + STC/25)` at
the coverage positions, `(group_rotation - 1) × 10` for the head coach's
rotation style, and a youth credit for prospects (youth boost, coach youth
trust, the plan's `kids`, less when the stakes are high), while keeping
`GAMEDAY_MIN` at every position (relaxed only if it can't be met). A third
healthy quarterback is the emergency QB (`Team.emergency_qb`): inactive, not
counted, and `Team.depth("QB")` lists him only when no dressed quarterback can
play. The user's `Team.inactive_plan` {"ids", "eqb"} is followed (None = the head
coach picks); if it dresses too many the staff sits the rest. `p.inactive` is
set by `roster_rules.set_inactives` and cleared by `front_office.end_gameday`
after the games, so it only exists while games are played; `team._active` and
`Team.depth` skip it, which keeps inactives out of every lineup, rotation,
injury cover, special-teams unit, return and package. `GameResult.inactives`
{abbr: [(id, name, pos)]} and `emergency_qb` are kept for the box score.

**Two-way roles** (`front_office._two_way`, in the same weekly pass, stored in
`Team.cpu_role` {slot: [player id, place]}): at most one per club. A healthy
starter with stamina 70+, OVR 85+ or reputation 70+, not a QB, K, P or lineman,
who rates 78+ OVR at one of `TWO_WAY_SLOTS`, is no more than `TWO_WAY_NEAR` (2)
CA below that slot's weakest starter and at least `two_way_margin` (12, minus
up to 4 for reputation, minus 0.4 per point of coach adaptability over 10, at
least 3; 3 less to keep last week's role) above its first backup, is listed at
that place (`STARTERS[slot]`, the first backup) by `Team.full_depth`. Moves
whose starting familiarity is 50+ (corner and safety, edge and linebacker) are
left to game-day cover.

**Permanent position changes** (`position_fit.move`, `change_position` for a
club's move: morale, depth lists, transaction). The new slot becomes
`p.position`; `p.converted_from` holds the position he came up at
(`home(p)`), `p.base_weight` his weight at the move and `p.position_history`
[(year, old, new)] every move. `natural(p, slot)` is true only at a position
he isn't converting to, so while converting `p.ca` (`converted_ca`) is the
slot formula plus `slot_deltas` at his listed position: OVR, contract value
(Q20a) and development all follow the new position, with the penalty.
`Player.recalc` rebuilds it; `development._apply_ca_change` shifts its targets
by the same offset. `p.pa` is reset to `slot_pot_ca` at the move; a converting
veteran's POT is his conditioned, learned rating there. Moving back to
`converted_from` clears the conversion. A converting player gets at least
`TRAIN_REPS` (0.6) practice reps a week at his listed position, training
camp (`training_camp`, `CAMP_WEEKS` = 3 weeks of reps at season start) counts,
and `coaching_mult` (0.85 + position-coach development/20 × 0.3) scales all
learning. Each offseason `offseason_conditioning` moves his weight toward
`target_weight` (the slot's range, at most `CONDITION_MAX` = 25 lb from
`base_weight`, 14/10/6 lb a year by age): each lb gained costs 0.08 speed and
acceleration and 0.06 agility and adds 0.08 strength; each lb lost costs 0.08
strength and adds 0.04 acceleration and agility. `settle` makes him a natural
once familiarity is `SETTLED` (99.5) and his size gap is at most `SETTLE_SIZE`
(0.25 sd); his old position keeps its familiarity.

**Second position** (`p.train_pos`, user only): `weekly_learning` gives at
least `TRAIN_REPS` there, and when he grows `development._weights_for_change`
also spreads points over that slot's skills his own position doesn't use (35%
of the slot's weights; athletic attributes excluded). Those points don't count
toward his CA change; the development factor `second_position` (× 0.93) is the
cost.

**CPU conversions** (`front_office.offseason_conversions`, each offseason before
camp, seeded per club and year): `conversion_options` lists "start" moves
(projected learned and conditioned CA at the slot beats its weakest starter by
`convert_margin`: 15, minus 0.4 per point of coach adaptability and 0.2 of
development over 10, minus up to 3 for a risk-taking GM, at least 5, and the
gain × position value beats what the club loses at his old spot) and "depth"
moves (a backup who projects 0.6 × margin better there and at least as good as
its first backup). Skipped: QB, K, P, practice squad, IR, holdouts, players
already converting or moved in the last `CONVERT_COOLDOWN` (2) seasons, moves
that break the roster minimum, unrelated moves (starting familiarity under 15)
after 24, and starters the club would only start back at their old spot
(`oop_margin`). Each option passes with 25% + 3% per point of coach
adaptability over 10 (10-70%), at most `MAX_CONVERSIONS` (2) a club and one per
destination. News ("Position Change") with his reaction.

**Morale** (`move_mood`): ±(adaptability − 50)/12, minus up to 8 × (0.5 +
ambition) for a move to a position with a lower `contracts.POSITION_MAX_SHARE`
(a little plus for a higher one), +4 for becoming a starter, −5 for losing a
start, minus (reputation − 60)/10 for a star moved off his spot, × (1.3 − 0.6
× temperament), clamped −12..+8. Weekly, a player with 10+ snaps away from his
listed position gets `snaps_mood` (adaptability helps, ambitious stars mind).

**Staff Position Report** (`staff_report`): per slot today, learned
(conditioned), slot POT, familiarity, weeks to learn, size note and a verdict,
each rating with a fixed-per-season error of max(0.5, (20 − position coach
development)/20 × 5).

## 2c. Package slots and personnel: `packages.py`

**Package slots** are extra depth lists (`PACKAGE_SLOTS`: slot → base
position, role formulas, players on the field, adds-or-replaces, label):
3DRB and PWRB (RB), SLOT (WR), JTE (TE), RE (EDGE), RDT (DT), SUBLB (LB), NCB
(CB) and S3 (S). They are in `position_fit.DEPTH_SLOTS`, so the user's
overrides, locks and auto sort work on them. A package plays its base
position: `base_of(slot)` maps it before every familiarity, size, deltas and
learning call, and the engine labels its players with the base position.
`package_ca` is the best of its `ratings.role_ca` formulas on his attributes
with that base position's `slot_deltas` (`Player.rating_at` / `ovr_at` use
it); a package's POT is the base position's POT shifted by (package OVR − base
OVR). The natural pool is `POOL` (PWRB also takes fullbacks).
`weekly_learning` gives package reps at the base position, only above what
the base list already gave.

"Adds" packages (SLOT, JTE, NCB, S3) put men on beside the base starters
(`BASE_STARTERS` = 2 of the base list). Auto order (`Team._package_last`)
lists the base starters last, so a package left alone adds the next best men
and the CPU plays as before. When the user has set the list
(`Side.pk_set`), `GameSim._adds` picks the package players first and the base
list fills around them. `_fill` tops a short package list up from its base
position. "Replace" packages: `_backfield` takes the third-down and power
backs from 3DRB/PWRB (the user's list as set; a CPU staff only when the
package rating beats the lead back's); on passing downs
(`_passing_down`: 3rd and 7+, 2nd and 12+, 4th and 5+, hurry-up) the defense plays its
RDT and RE lists; nickel, big nickel, dime and quarter take their linebackers
from SUBLB.

**Personnel** codes are backs then tight ends (`personnel_counts`; receivers
are the rest of five). `_personnel` weights 11/12/21/22/10 plus 13 (0.02 +
0.07 × heavy, if the club has three tight ends or a JTE list; +0.12 in short
yardage), 20 (0.012 + 0.02 × tempo with two backs; Pistol and Spread Option
+0.02) and 23 (goal line at the 3 or closer with a fullback and three tight
ends). `playbook.PERSONNEL_SLOTS` has the slots for each (TE3 for the third
tight end; in 20 the FB slot is the second back) and `playbook.route_for`
gives TE3 the SL or Z route when a play has none for him.

**Defensive packages** (`DEF_PACKAGES`: DT, EDGE, LB, CB, S counts) are picked
by `choose_def_package` from the offense's personnel, never its play: Quarter
late and long, Goal Line at the 2 or in short yardage against heavy sets, Dime
against four or more receivers, Nickel against three (Big Nickel 4-20% of the
time), Big Nickel against two or three tight ends by the coordinator's lean
(`_big_nickel_lean`: two-high coverage tendency and the third safety's
rating, +0.35 for a Three-High system, which also turns half its Nickel snaps
into Big Nickel), Nickel on 3rd and 7+ against two receivers (55%), otherwise Base or
3-4 Base. A no-huddle snap keeps the last package. Team stats count `pers|`
and `dpkg|` snaps.

## 2d. Scheme overalls: `scheme_ovr.py`

A player's OVR rates him against the usual mix of jobs at his position. His scheme OVR is the same
attributes judged by what one club's system asks for:

- `development.SCHEME_FIT` lists, per offensive and defensive system, the roles (archetypes) it gets the most
  out of (`+`) and the ones it wastes (`-`). Every system in `coach.OFFENSIVE_SCHEMES` and `DEFENSIVE_SCHEMES` has an entry.
- `scheme_ovr.demand` turns that into a weight per role at a position: the role's usual frequency
  (`player.ARCHETYPES`) times `WANT` (3.0) for wanted roles and `WASTE` (0.2) for wasted ones.
- `weights` mixes the role weight vectors (`ratings._role_weights`) by that demand, and by the usual frequencies
  for comparison. His edge is the difference of the two weight vectors applied to his attributes measured
  from what is usual for a man of his ability at the position (`REF`: a level and a rise per point of CA for every attribute,
  fitted on new and settled leagues by `tools/scheme_probe.py --fit`), in CA, times `STRENGTH` (7.0), converted to OVR points and softly limited (`tanh`, about
  +6 / -10); `scheme_ovr(p, team) = OVR + edge` (the edge is added to the grade, then shown on the OVR scale). A good receiving back reads about 4 lower in Power Run and
  6 higher in Air Raid; about one player in ten is 4+ below his OVR in his own club's system.
- Positions a system names no roles at, and K/P, read their OVR. The edge is cached per scheme in
  `Player._fit_cache` (cleared by `recalc`), so it is cheap to call every week.
- Fit says what kind of player he is, never how good: measured from a flat level it marked down nine starting backs
  in ten in the systems that lean on speed (Flexbone, Veer and Shoot), because good backs stand out by skill, not speed.
- On the field (`engine.GameSim._fit_edges`, added in `e()`): a share of the edge goes into the skills the system asks for
  and no others (`scheme_ovr.focus`: the attributes its weights lean on more than the usual ones), `FIT_FORM` 0.25
  attribute points per point of edge times each skill's share (at most `FOCUS_CAP` 2.5), times the
  `scheme_fit_strength` setting (0 turns it off). Since every play reads its own attributes, fit shows on the plays
  that suit him: a receiving back in an Air Raid gains as a receiver and not on inside runs. The system is whoever runs that side (`scheme_for` reads
  `Coach.off_scheme` / `def_scheme`, the coordinator's system where the head coach hands it over). Starters' fit
  averages near zero (about +0.3), so league rates barely move: over 36 paired seasons against the version that lifted every
  skill alike, points were 1% lower, sacks 2% higher and every other rate within 1%.
  No familiarity or learning-the-system effect (that is separate). It also feeds:
  CPU depth charts (`Team.depth_score`, `SCHEME_DEPTH` 0.5 of the edge at his own position, CPU clubs only),
  trade value (`front_office.player_mult`), free-agent shortlists (`front_office.market_offers`) and the
  draft board (`front_office.board_value`), all through `front_office.fit_ca` / `scheme_weight`
  (`FIT_WEIGHT` 0.5, doubled at coach-led clubs). A club whose offense wants a running quarterback
  (`front_office.wants_mobile_qb`: Spread Option, Pistol, Flexbone, Veer and Shoot) weighs a quarterback's fit at least
  `MOBILE_QB_WEIGHT` 0.75, still below his full edge, so a clearly better passer wins out.
  Those clubs also start a new league with more runners at quarterback (`worldgen.MOBILE_QB_MIX`), about half.
- UI: "Sch OVR" (his club's system) and "Your Sch" (the user's system) columns, and lines in the player profile.
- Later systems (performance-based benching, reputation) should read `scheme_ovr.scheme_ovr` / `delta` as
  "how good the staff expect him to be here".

## 2e. Benching on tape: `benching.py`

CPU staffs judge what they see. Plain tables and small functions:

- **The tape.** After every game (`season._apply_game`) `benching.record` compares the game grade (`grades.py`)
  with `expected(p)`, what a player of his `Player.grade` usually grades at his position (`EXPECT`: per position
  mean rating, mean game grade, slope; fitted with `research/benching/fit_expect.py`). The gap is kept as a
  snap-weighted running sum (`Player.tape_s`, weights `tape_w`, both decay `TAPE_DECAY` 0.8 a game; a game counts
  fully at `FULL_GAME` 45 graded snaps). `tape(p) = tape_s / (tape_w + TAPE_PRIOR)`: shrunk toward zero until he
  has a few full games behind him. Camp keeps `TAPE_CAMP` 0.3 of last season's read (`new_season`).
- **Depth credit** (`depth_credit`, added in `Team.depth_score` for CPU clubs only): tape times `TAPE_CA` (1.0 CA
  point per grade point) times the coach's `tape_mult` (0.3-1.7 from `coach_tape_trust`, a hidden 0-1 trait seeded
  from his name like `youth_trust`), softly capped at `TAPE_MAX` 12 CA; plus `INCUMBENT` 2 CA for last week's
  starters (`Team.cpu_starters`, written by `front_office.tape_jobs` after each week); plus `invest_credit` for
  high picks on their first contract (`INVEST` 10 CA at pick 1, falling by e every 60 picks, by years in the
  league 1.0/0.75/0.45/0.2, 0.6 if he was traded for; Keefer 2017 found cap value buys starts beyond performance).
- **Stars.** The reputation edge (`substitutions.REP_DEPTH`) is multiplied by `star_mult(team)`: twice the coach's
  `coach_star_lean` (0-1, mean 0.5) plus an owner push (`STAR_OWNERS`: Showman, Meddler up; Win-at-All-Costs down).
  `reputation.name_weight` builds on it (fan favourites, the coach's loyalty, patience; §2f) and the in-game pull
  reads the same weight.
- **News.** `front_office.tape_jobs` reports a healthy starter who lost his job since last week when, without the
  tape, he would still be starting (`changes`): always at QB, otherwise when either man rates `TAPE_NEWS_OVR`+.
- **In-game.** `GameSim._pull_check` runs at the end of every drive for a CPU offense: `pull_chance(qb, backup,
  line, quarter, diff, coach, star)` compares his live game grade with `expected`, less patience for a big gap
  to the backup, a big name or a lead, more when trailing or at a coach who goes by the tape; never in the first
  quarter, the playoffs before the fourth, or a blowout's final minute. A pulled player goes behind his
  replacement for the rest of the game (`Side.pulled`), listed in `GameResult.benched` and the news.
- Calibration (`tools/jobs_probe.py`, NFL reference in `research/benching/` of the shared folder): about 10 in-game QB
  pulls and 75 job changes on tape a season (5 at QB; NFL about 5 performance QB changes). The extra snaps for young
  players would raise league talent through growth from playing time, so `development.PT_BASE` (0.73, was 0.76) and
  `PT_DRIFT_MID` (0.45, was 0.40) were re-centred: 90+ players 55 before, 56 after (6 seeds, 8 seasons).

## 2f. Reputation and fame: `reputation.py`

`Player.reputation` (0-100) is national fame; `reputation.label` names the bands (Household name 85+, Star 70+, Well
known 55+, Known around the league 40+, Known to his fans 25+, Little known). Read by contracts (`contracts.py`, up
to +15% pay), free agency, trades, the talent pipeline (`eras.measure_prestige`) and small playing-time edges
(`substitutions.REP_*`, `engine.RUSH_HELP`).

- **Weekly** (`weekly`, from `season._post_week` after Player of the Week): every player with 15+ graded snaps gets
  `BUZZ` (0.5) × `VISIBILITY[pos]` × (game grade − `GAME_PAR` 66) / 15 × his share of a full game; rises shrink as
  fame grows (× 1.6 × (1 − rep/120)); a Player of the Week adds `POTW` (2) × visibility. Fractions build up in
  `Player.rep_carry`. `VISIBILITY`: QB 1.15, RB/WR 1.05, EDGE 1.0, CB 0.97, TE 0.95, LB/S 0.92, DT 0.9, OT 0.85,
  IOL 0.78, K 0.72, FB 0.7, P 0.62.
- **Season end** (`season_end`, from `season._update_reputations` after the awards): players are ranked at their
  position by `awards.position_score`. `season_target(rank, n, pos)` = visibility × min(`TARGET_CAP` 90,
  12 − 19 ln((rank − 0.5)/n)): the best few ~90, the top 8% ~60, the median ~25. Starters (8+ GS) add visibility ×
  (10 × (win% − 0.5) + 2 per playoff win + 4 for the title). Fame moves `UP_RATE` 0.5 of the way up, `DOWN_RATE`
  0.22 down, plus `SLUMP_RATE` 0.12 for each earlier season in a row that ended 8+ under his fame
  (`Player.rep_slump`), at most 0.6. Honours leave a floor (`HONOUR_FLOOR`: All-Pro 6, MVP 12, OPOY/DPOY 9 each,
  at most 65). Fewer than 4 games: × 0.92; free agents × 0.85. Award bumps (`awards.REPUTATION_BUMP`) and the
  champion's +3 come first.
- **Prospects** (`prospect_hype`, from `draft.generate_class` after the consensus board): media fame visibility ×
  (45 − 0.33 per board place), at most 60; then 5-9 college stars are chosen by `COLLEGE_POS` weight (QB 6, RB 3,
  WR 2, others 0.02-0.5) × exp((POT grade − 75)/7 + N(0, 1)) from the top 160: the first is the College Player of
  the Year (70-84), the rest All-Americans (52-72), kept in `Player.college_honour`. A Showman or Meddler owner's
  draft board adds `board_hype` (24 × owner push × the reputation edge). Uses its own random numbers (seeded by
  the year), so the class itself is the same as without it.
- **Off the field** (`weekly_incidents`): a player with temperament under 45 has a weekly chance of
  0.0008 × ((45 − temperament)/15)² (× 1.5 at morale under 40) of an incident: − (3 + 10% of his fame)
  reputation, − 4 morale, `Player.incidents`, news. Own random numbers.
- **Fans** (`tenure`, `fan_standing`, `fan_favourite`): tenure is the unbroken run of archived seasons with his
  current club plus the current one (new leagues: `Player.club_before`, set by `seed_league`). Fan standing =
  0.6 × reputation + 5 per season (up to 8) + 8 if drafted there (2+ seasons) + 6 per title there (up to 2).
  Fan favourite: 4+ seasons and standing 65+.
- **Depth chart** (`name_weight`, × `REP_DEPTH` in `Team.depth_score` for CPU clubs, and the in-game QB pull's
  patience `benching.PULL_REP`): rep_edge × `star_mult` (coach star lean, owner push `benching.STAR_OWNERS`, which
  grows by up to half when `fan_support` is under 60) + `FAV_DEPTH` 0.75 × fan edge (standing over 50) ×
  `loyal_mult` (twice `coach_loyalty`, a hidden 0-1 trait seeded from his name, scaled by the seasons the coach has
  had him, up to 4; owner `FAV_OWNERS`: Meddler +0.25, Traditionalist +0.1). Capped at `NAME_MAX` 2.5 (10 CA,
  about 5 OVR) and multiplied by `patience` = 1 / (1 + (bad tape / `PATIENCE` 3)²), so the benefit of the doubt
  runs out as his recent games turn against him.
- **Fan support** (`fan_support_season`, after the season's fame update): each club moves 30% of the way toward
  its market (`Team.fan_base`, the starting value) + 40 × (three-season win% − 0.5) + 3 for the playoffs + 2 per
  playoff win + 4 for the title + 0.2 × (its top three names' fame − 70).
- **Trades:** an Owner-run club or a Meddler owner values a star (75+) or a fan favourite of its own at 1.3×.
- **New leagues** (`seed_league`): fame from rank by CA at the position × (0.35 + 0.13 a season in the league), 65%
  of it with 35% of the generator's value.
- Check with `tools/rep_probe.py [seasons] [seed]` (players at each band, by position group, rookies, age, rating,
  winning and losing clubs, the top names) and `tests/test_reputation.py`.

## 2g. Locker rooms and partnerships: `locker_room.py`

Every club has a room. State on `Team`: `chemistry` (0-100), `captains` (ids), `user_captains`, `room_log` (last 30
events: season, week, kind, text, effect, player id), `room_shock` (chemistry points from recent events, × `SHOCK_FADE`
0.75 a week), `room_form` (read by the engine), `room_quit`, `room_starters` (last game's), `room_meeting` (season),
`rapport_seeded`. On `Player`: `rapport` {teammate id: games together}, `mood_carry`, `wants_out` (season), `room_flag`.
`ensure(lg)` fills all of it for old saves and new leagues. Own random numbers (seeded by season and week).

- **Voice** (`voice`): 0.3 + 0.9 × leadership/100 + 0.05 a season in the league (up to 10) + 0.9 × fame/100, + 0.5 for a
  starter, + 0.6 for a captain, × 0.3 on the practice squad. Shown as Loud (2.4+), Heard (1.6+), Quiet.
- **Friction** (`friction`): 0 at temperament 42+, else (42 − temperament)/42 × mood (1.25 under 35 morale, 1.0 under
  55, 0.7 above) × ego (0.6 + 0.6 × ambition/100 + 0.5 × fame/100).
- **Target** (`factors`, `target`): 55 + mood ((voice-weighted morale − 66) × 0.45) + leadership ((three loudest
  voices' leadership − 63.5) × 0.55) + continuity ((share of starters with 2+ seasons at the club − the league's
  share this week) × 30) + results ((last four games' win share − 0.5) × 7 + (season win% − 0.5) × 5; last season's
  × 0.8 in the summer) + coach ((motivation − 11) × 0.45) − friction ((Σ friction × voice × cushion − 2.6) × 4.5, cushion
  1 − 0.035 × (discipline − 10) − 0.012 × (leadership − 70)⁺, 0.45-1.3) + `room_shock`; 5-97.
- **Weekly** (`weekly`, from `season._post_week` after reputation): partnerships from the game, lost jobs, shocks
  fade, chemistry += 30% of the gap to the target, morale drift (0.02 × (chemistry − 55) for everyone, +0.6 for a group
  with a happy leader of 80+ leadership, −0.8 for a group with a loud unhappy troublemaker), events. Summer
  (`season_start`, after the depth charts): captains named again (the user's own kept), shocks cleared, chemistry =
  45% of last season's + 55% of the new target.
- **Events.** Lost job (a healthy starter who did not start): −(3 + fame/25 + ambition/50 − temperament/50) morale; a
  troublemaker (friction 0.3+, fame 40+) makes a fuss once a season: −(1.5 + fame/30) × cushion. Speaks out (morale under
  30, fame 45+, temperament under 50; 25% a week, once a season): `wants_out`, −(2 + fame/20) × cushion. Players-only
  meeting (3+ defeats in a row, chemistry under 60, a captain with 75+ leadership; 35%, once a season): +3 morale for
  all, +3.5 + 0.15 × (leadership − 75). Incident (`on_incident`, from `reputation.weekly_incidents`): −(1.5 + 0.05 ×
  fame) × cushion. Departure (`on_departure`, from `trades.execute` and `free_agency.release`, before he leaves): a
  captain, or a 72+ leadership veteran of 4+ seasons in season: −(1.5 + (leadership − 60)⁺/12 + 1.5 if captain), × 0.35
  in the summer (captains only); his position group −3 morale (−1 in summer); a new captain is named.
  `cushion` = 1 − 0.03 × (discipline − 10) − 0.01 × (best captain's leadership − 70)⁺, 0.5-1.2.
- **Captains** (`name_captains`): 2 offense, 2 defense, 1 special teams (kickers, and backups at LB, S, CB, TE, RB, FB,
  WR), by leadership + 2 × seasons (up to 10) + 0.2 × fame + 15 for a starter − 30 × friction. At most 6.
- **Effects.** Game-day form `room_form` = (chemistry − 55)/45 × 0.55 attribute points for every player, − (38 −
  chemistry)/38 × 0.9 more for a club out of the race (`front_office.eliminated`) under 38 (`room_quit`, set in
  `front_office.game_week_prep`). ±0.55 form is worth about ±1.7 points a game (`tools/room_probe.py --experiment`;
  `form_points` uses 3.1 points per form point). Momentum sensitivity: steadiness + (chemistry − 55)/300.
  `Team.discipline` + 0.12 × (chemistry − 55). Development (`development` → the "culture" factor): × (1 + (chemistry −
  55)/45 × 0.025), half for players over 25. Free agents: `team_appeal` + (chemistry − 55)/700. CPU valuations
  (`trade_mult` in `front_office.player_mult`): other clubs × (1 − 0.10 × friction, at most 1) and × 1.03 for a leader
  (80+, 27+); his own club × 0.85 once he has asked out, × 0.92 for a disruptive player in a room under 38.
- **Partnerships.** After each game a quarterback with 8+ attempts adds a game with every teammate he targeted, and
  linemen with 25+ snaps with each other (up to 60). `familiarity` = games/34 (two seasons), at most 1. Passes:
  completion + 0.032 × (familiarity − 0.55). The starting line's form + 1.4 × (average pair familiarity − 0.55). Both
  centres are the league's usual levels, so league rates do not move. New leagues and old saves start pairs at 14
  games a season of shared tenure plus this season's games (`seed_rapport`); pairs with players who have left are
  dropped each summer.
- UI: `ui_locker.py` (Team > Locker Room, where the user names captains; a tab on every club page), "In the room" on
  the player profile, news under "Locker Room". Check with `tools/room_probe.py [seasons] [seed] [--experiment]` and
  `tests/test_locker_room.py`. The "Head coach" line also carries `coaching.room_points` (buy-in), and `quits` lets a
  room that has lost faith in its coach (buy-in under 30, chemistry under 46) stop playing for him too.

## 2h. Coaches and executives: `coaching.py`

The people around the roster as a system of their own. State on `Team`: `coach_heat` (owner's view, 0 secure - 100 on
the brink), `buy_in` (players' trust in the coach), `working` (coach and GM; at the user's club the coach's trust in the
user), `staff_shock` / `office_shock` (recent events, × 0.75 a week), `staff_log` (last 30: season, week label, kind,
text), `last_coach` (what the owner remembers for the next hire), `interim_base` ((w, l, t) when an interim took over),
`force_gm_out`. On `Coach`: `club_games`, `interim`, `hired_year`, `hired_by` (GM name or "user"), `fired_year`,
`last_change`. `League.preseason_order` (strength order before the season). `ensure(lg)` fills everything for old
saves. Random numbers for clashes and in-season firings are seeded by season and week.

- **Buy-in** (`buy_factors`, `buy_target`): 49 (the league then averages the neutral 55) + results ((last four − 0.5) × 14 + (season − 0.5) × 12 − 2 a straight
  defeat beyond two, up to 10; last season × 6 in the summer) + motivation ((rating − 11) × 0.9) + credibility
  ((reputation − 45) × 0.10 + 2.5 a title, up to three) + leaders' mood ((six loudest voices' morale − 60) × 0.30) + a
  fresh start (7, fading over a new coach's first 12 games) − a stale message (1.2 a season past the fourth at the club
  with no playoffs in three, up to 6) − 4 when the working relationship is under 40 + `staff_shock`; 5-97. Moves 25% a week; 55% carries through the summer. Labels:
  Fully behind him 75+, Bought in 62, Listening 48, Doubting 38, Losing faith 30, Lost the room.
  Events: a clash (fame 45+, morale under 45, temperament under 50; 15% a week × (1 + 0.15 × (discipline − 12)⁺), once a
  season): −3 morale, −(2 + fame/25); "lost the room" news when it crosses 30; veterans (leadership 70+) publicly back a
  coach whose seat is 64+ when buy-in is 55+ (35%, once a season, −6 heat).
  Effects: locker room "Head coach" + (buy-in − 55) × 0.18; development × (1 + (buy-in − 55)/45 × 0.015) (× 0.4 over
  25); free agents + (buy-in − 55)/900; owner's heat; a club out of the race quits (`locker_room.quits`).
- **Job security** (`heat_factors`, `heat_value`): 25 + (expected − actual win share) × 165 × min(1, games/8)
  (expected 0.70 for the strongest roster before the season down to 0.30 for the weakest, + 0.01 per point of owner
  ambition over 10; last season × 0.6 in the summer) + 3 a straight defeat beyond two + 5 a season beyond two without
  the playoffs (up to 15) − 8 after a playoff win − 25 for a title in three seasons + 0.6 a point of buy-in under 40 +
  10 when the club has quit; positive parts × owner impatience (1.45 − 0.045 × patience) and × 0.4 / 0.75 in a coach's
  first / second season. A CPU coach above 60 loses young players' depth credit, up to 2 points at 90
  (`youth_pressure`, in `Team.depth_score`). In-season firing (`_midseason_firings`, CPU only, after 5 games and up to
  14, heat 80+): 0.25 × (heat − 80)/20 × impatience × `coach_hot_seat` a week (× 0.25 for a first-year coach). The best
  coordinator by overall becomes interim (`_interim`): ratings around his overall, his side's play-calling, teaching as
  development, his motivation; the system and tendencies stay; his job is filled from the staff pool. The fired coach
  is credited with his games so far (`leave_in_season`, also used when the user changes coach in season);
  `credit_season` gives the interim only his own, and results, streaks and security count only games under the man
  in charge. After the season
  (`interim_decision`): kept with 0.35 + (his win share − 0.5) × 1.2 + (buy-in − 55)/100, 3-85%.
  The season-end carousel (`season._coaching_carousel`) keeps its record rules and multiplies by `fire_chance_mult`
  (0.65 + heat/100, × 1.25 with the room lost, × 0.85 with a 70+ working relationship).
- **Working relationship** (`work_factors`): 60 + shared beliefs ((0.42 − gap) × 24; gap = |GM youth − coach youth
  trust| + 0.7 × |GM analytics − coach 4th-down aggression − 0.05| + 0.7 × |GM stars − coach star lean|) + how the two
  get on (fixed per pair, sd 7) + results ((pct − 0.5) × 16; last season × 8) + 5 if this GM (or the user) hired him +
  final say (Coach-led +5, Owner-run −3) − 9 for a rebuild handed to a coach of 2+ seasons with heat 55+ − 7 when both
  jobs are in danger (heat 60+, GM hot seat 0.4+) + `office_shock` (a starter traded or released in season −3, a
  captain −5, from `trades.execute` and `free_agency.release`; at the user's club × 2 and fading only 5% a week; a 74+ grade player added in season +1.5, from trades and `free_agency.sign`). Moves 20% a
  week; 60% carries through the summer. `plan_follow`: under 45, a CPU coach gives a plan's young-player credit
  only working/45 of it (at least 35%). Labels: Close partners 75+, On the same page 60, Professional 45, Strained 32,
  At war.
- **After the season** (`season.end_season`): `power_struggles` before the GM carousel (CPU, working under 38, 65%):
  the owner backs the coach (standing = reputation + 8 a title + 0.4 × (buy-in − 55) − 0.3 × heat, + 15 Coach-led)
  or the GM (reputation + 1.5 × judgement + 1.5 a season − 30 × hot seat) with noise, or lets both go (40% when both
  are in danger); the GM's loss sets `force_gm_out` (`front_office._gm_carousel`), the coach's goes to the carousel.
  `power_shifts` after it: a GM-led club's coach with reputation 72+, 3+ seasons and playoff wins in two of three may be
  given the final say (12%); a Coach-led coach with heat 70+ may lose it (30%). `after_hire` (from `hire_coach`): the
  final say leaves with the coach who had it; a coach of reputation 78+ may demand it (30%). `pendulum`: after a coach
  who lost the room with discipline 10 or less, candidates gain 0.3 × (discipline − 10); after a strict coach (13+) with
  two clashes, 0.3 × (motivation − 10). A coach joins the pool only after his old club has hired, so nobody is
  rehired by the club that let him go. `_user_coach_review`: the user's coach with trust under 35, reputation 45+
  and a season at the club steps down (50%) and the club hires a replacement the user can change.
- **Stays** (`tenures.py`): a new league opens with coaches and GMs already in their jobs for 0-17 and 0-20 seasons, drawn
  from tables between the NFL's and where the game's leagues settle (coaches average about 4, GMs about 5, a few at
  10+). Longer ones lean to better men on better rosters (rank by overall or judgement + 0.6 × roster rank + chance) and
  come with a winning record (0.47 + 0.01 a season up to 12), an age and a reputation to match. Own random numbers. In the
  first two seasons of a league owners count the seasons nobody has seen as even (`front_office._judged_pct`), and the
  carousel's "three years without the playoffs" chances grow by a third with each season on record.
- **Growth** (`offseason`, from `start_new_season` after ages): under 50, +1 with chance (game management 0.16,
  adaptability 0.14 in his first six seasons as a head coach, else 0.05) × (1 − rating/25); 61+, −1 adaptability 20%,
  motivation 12%, others 5%; fired last season: +1 adaptability 35%. 1-20.
- UI: `ui_coaching.standing` (club Head Coach tab, Staff > Head Coach), Coach Seat / Buy-in / Coach & GM columns on
  Teams > Front Offices, news under "Coaching" and "Front Office". Check with `tools/coach_probe.py [seasons] [seed]`
  and `tests/test_coaching.py`.

## 2i. Vacation mode: `vacation.py`

Every multi-week sim asks whether the user's staff runs his club while he is away and what happens to trade offers.

- `begin(lg, staff, trades)` saves the user's depth chart, inactive plan and starters in `lg.vacation` and sets
  `Team.vacation`. `Team.staff_run` (a CPU club, or `vacation`) and `front_office.staff_runs(lg, team)` are the two
  switches: while on, the club takes the CPU path in `Team.depth_score`, `weekly_depth`, `injury_cover`,
  `free_agency.in_season_moves`, the roster limit in `season._post_week` and the in-game quarterback pull. The user's own
  starters are the first incumbents, and his locked players keep their places (`Team.vac_places`).
- Still the user's: contracts, holdouts, plans, training, tactics, game plan, rotation and injury policy. The staff never
  proposes trades or shuts down veterans.
- `after_step(lg)` runs after each step (from `season.sim_stop_reason`, or directly in season sims): results, then new
  offers, which stop the sim, are declined, or go to `judge_offer` (value back at least 1.05 of value out, 1.10 for a
  starter, never the starting quarterback). Offers he had already seen are left alone.
- `end(lg)` returns the summary and hands the club back. The staff's order is kept in slots the user had ordered himself
  or where its starters differ from the automatic chart; `restore_chart` goes back to his own.
- Without the staff a sim plays exactly as it did before. Check with `tools/vacation_probe.py [seeds] [first seed]` and
  `tests/test_vacation.py`.

## 2j. The usage explorer: `player_usage.py`

How a player is used, for the Usage tab of his page (`ui_usage.py`). It only reads what games wrote down: nothing in
the simulation uses it, and the logging takes no random numbers, so results are the same with or without it.

- **What a game keeps.** `GameSim._record_usage` adds one tuple per scrimmage play to `GameResult.usage`, laid out in
  `player_usage.FIELDS`: down, distance, field position, quarter, score, personnel, formation, play call, play action,
  coverage, blitz, passer, pressure, target, his slot, route, air yards, result, EPA, carrier, defender in coverage and
  who got to the passer, plus the index of the play's text. `GameResult.usage_snaps` counts where each receiver, tight end
  and back lined up and the routes he ran. Yards leave out penalty yards tacked on to a play. Not logged: plays wiped out
  by a penalty, kneels, spikes, last-second laterals and fake kicks. It lives with the season's results, so it is
  dropped when a new season starts (about 1 MB more in a full-season save).
- **Cancelled plays.** `GameSim.st` and `ts` note each change to the stat sheet in `_journal`, cleared at every snap; when a
  penalty wipes out the play, `_undo_play_stats` puts back every number for both teams. Only the snaps played stay.
- **Reading it.** `plays_for` sorts a player's plays by role (passing, rushing, receiving, coverage, pass rush);
  `DIMENSIONS` lists the ways to split them; `baseline` pools everyone at his position (cached until another game is
  played); `consistency` compares his games with each other.
- **Staff read** (`staff_read`): small samples are pulled toward the position's average (`SHRINK` plays), and a split
  counts only when it is `SURE` standard errors away. Verdicts weigh production, volume (targets a route, share of
  runs), whether his plays match his good splits and his ratings by target depth (`skill_strength`), whether team-mates
  fail on the same plays, and his overall: Underused, Used in the wrong places, Held back by the offense,
  Underperforming, Overmatched, Overloaded, Productive in his role, Featured and producing, Used about right.
- Tests: `tests/test_player_usage.py`.

## 2k. Team identities: `identity.py`

A club's style comes from its head coach's system and tendencies plus its roster, so it moves with them. On top of that:

- **Season identity**: `record_season` (called from `season.end_season`) names each offense and defense from
  `OFF_IDENTITIES` / `DEF_IDENTITIES`: weighted standard scores against the league that season (results, plus the
  coach's habits). Below `MIN_SCORE` the unit is "Balanced". Kept in `Team.identity_history`;
  `league_identities(lg)` gives the season so far.
- **Traditions**: `Team.tradition` {identity: strength} gains 0.5 + win pct a season and decays by `TRAD_DECAY`.
  From `TRAD_KNOWN` (about three seasons) the club is known for it (`known_for`), and it fades without upkeep.
  `hire_appeal` adds a small pull toward coaches who fit it and away from a failed coach's system.
- **Coaches changing systems**: `offseason` (called from `season.start_new_season`) lets a coach change one side of the ball,
  about 3 changes a season league-wide: roster fit (`scheme_ovr`, against the league's average fit), losing, how the
  system does around the league, adaptability, age, and his weaker side first. He keeps half his personal habits and
  stays put for `SETTLE` seasons. `Coach.system_log` records it. The user's coach asks instead
  (`Team.system_ask`, an inbox item until the first game); on vacation he decides himself.
- Nothing here changes the match engine directly. Weekly plans for each opponent are in `gameday.offense_plan` and
  `defense.scout`. Check with `tools/identity_probe.py`.

## 2l. Situational proficiency: `proficiency.py`

What kind of player he is, from the ratings he already has (no new attributes are stored). `SITUATIONS` holds, for
each position, its football situations (quick game, throwing under pressure, beating press, speed rush, press man,
long field goals ...) as weights over existing attributes. A situation's blend is taken against the player's own
average over his position's situations, then read as a z-score against `REF` (mean and spread among starters of
settled leagues, fitted by `tools/proficiency_probe.py --fit`; refit after changing a blend or player creation).
Tiers: Specialty (z >= 1.6), Strength (>= 0.8), Solid, Weakness (<= -0.8). Shown on the player page (Situations card
on Attributes, "Best at" and "Weakest at" on Overview) and as one line on hover cards, only once a player has pro film.

On the field (`GameSim.prof`, cached per game from base attributes): `EDGE_PER_SD` (2) attribute points per standard
deviation, z capped at 2.5, the situations of one play together capped at `CAP` (6). Where it is added:
the quarterback's accuracy (pocket clean or pressured, route family `ROUTE_FAMILY` / deep / screen, anticipation on
medium throws against zone, play action, red zone, third down) and his decisions against underneath zone (interceptions);
the receiver's route in `_openness` (route depth, against zone or man) and his catch (contested, red zone, third
down) and yards after the catch; the defender's coverage in `_openness` (zone, man, press and off man for corners,
deep) and his ball skills; the runner's inside, outside, short-yardage and breakaway running; the pass-rush matchup
in `trenches.contest_pass` at half strength (`RUSH_PROF`; rushers on passing downs and blitzers, blockers against the
rusher's style and on passing downs, backs and tight ends picking up blitzes). A rusher's own speed or power rush is
not added there: his best move already counts in `rush_value`. Run blocking, run defense and kicking situations are
`READ_ONLY`: the run game already weighs those ratings by concept. Every player is read against himself and the
league's starters are centred on zero, so league averages stay where they were (8,000 calibration games against
main: completion and interceptions unchanged, sacks about 2% higher, yards a carry about 1% higher).
Tests: `tests/test_proficiency.py`.

### Coordinators with their own systems: `coordinators.py`

- `StaffMember.scheme` / `habits`: the system a coordinator teaches and his habits in it.
- `Coach.hands` {side: True when his coordinator runs it}: set once per coach from his offense and defense ratings.
- **What a club plays is still read from `Coach.off_scheme`, `def_scheme` and `tendencies`.** On a side he hands over, those
  hold the coordinator's system; what the head coach would run waits in `Coach.own` and is put back by `release` when he leaves
  (`coaching.note_departure`). Code that wants "the system being played" needs no change; code that wants the head coach's own
  taste uses `coordinators.own_system`.
- `sync` installs new coordinators' systems in the offseason (`staff.staff_offseason`, `season.start_new_season`);
  `Team.installed` remembers whose is in place. `new_head_coach` settles both sides after a hire. Interim coaches change nothing.
- `ensure` fills in old saves and new leagues with its own dice and never changes what a club plays.

## 3. A game: `engine.GameSim`

1. **Setup.**
   - Each side gets a game plan from `Team.gameplan()`: coach tendencies, plus what the roster is good at, plus the user's sliders.
     The planned pass rate is `PASS_BASE` (0.553) + `PASS_LEAN_SPREAD` (0.108) × the coach's pass lean + a roster lean (tanh, ±0.07),
     squashed smoothly toward 0.24-0.78 (no hard clip), so the run-heaviest and pass-happiest systems land near the
     NFL's historical extremes once game script is added.
     On 1st and 2nd down the coordinator's habit (`sit_early`) counts by `EARLY_LEAN` (0.60), because his pass lean already
     carries most of it. Together these keep a season's pass attempts per team spread about as in the NFL (standard
     deviation 3.5 a game there, about 4.4 here), which is what keeps 50-touchdown passing seasons rare without a cap.
   - Each player gets a **game-day form** value. It comes from consistency, morale, motivation, home field and big-game ability, carried over from his last game (an AR(1) process) so that hot and cold streaks form.
     Under it lies the **season he is having** (`season_form.py`, `Player.season_form`): about 4% of players, one starter a
     club, get a career year worth 7-11 attribute points in every game until spring (less for men already near the top, `ROOM`, and for
     quarterbacks and backs, `POS_LIFT`); everyone else a point or two either way,
     with the average over all players at zero. That is what makes a different man dominate each year without moving the
     league's averages (spreading more form over everyone did not). Weekly swings are scaled by `WEEKLY_FORM` (0.85) to
     make room for it. Nothing shows who has one; the papers notice when his numbers reach the league's best.
   - The weather is rolled.
2. **Every snap** (`snap()`):
   1. Handle kneel-downs (`_kneel_ok`: only when the kneels left in the series run the clock out, counting the defense's timeouts and the two-minute warning, never on a fourth down with time left; at the end of the first half only when the offense can't realistically reach field-goal range), end-of-half field goals and fourth-down decisions (go for it, punt, field goal, or a fake).
   2. Check for a pre-snap penalty.
   3. Choose the call: a trick play, an RPO, a pass, or a run. The pass probability depends on down, distance, field position, game script (score × time remaining), urgency and weather.
   3b. The defence makes its own call without seeing the offence's (`defense.choose_call`): a front (Over, Under, Eagle, Wide 9, Bear, Odd, Okie, Tite, Penny, Goal Line), a named coverage (Cover 0/1/1 Robber/2/Tampa 2/2-Man/3 Sky/Buzz/Match/Cloud/4/6/7/8/9, Palms, Cover 2 Invert, Three-High with three safeties on the field, Prevent, plus any custom coverages from playbook JSON via `defense.EXTRA_COVERAGES`), and sometimes a pressure (fire zone, nickel fire, edge zone blitz, corner blitz, Cover 1 and safety blitzes, double A-gap, cross dog, Cover 0), a simulated pressure (Creeper, Amoeba, Double Mug; `call["sim"]` is its name) or a line stunt (TEX, ET, Twist, Pirate). Each has small opposite-signed effects: coverage-vs-route "beaters" (`defense.COV_EDGE`), run-fit changes by front and shell, extra rushers who leave receivers uncovered, stunts that a sharp line passes off. `defense.DISGUISE` (0-1) says how much a coverage changes after the snap: it adds noise to the QB's reads (`1 + 0.45 × disguise × (1 − read skill)`) and blunts motion's read bonus. In man coverage a linebacker whose back stays in to block may rush too (green dog); Cover 7 brackets the top receiver about 90% of the time; a corner blitz rotates a safety onto the corner's man.
   3c. **Pre-snap motion** (`GameSim._motion`, `playbook.MOTIONS`/`SCHEME_MOTION`/`choose_motion`): the share of snaps with motion is `playbook.motion_share(plan["motion"])` (cut in the two-minute drill and the no-huddle), the kind (jet, orbit, across, shift) follows the system and whether it is a run or a pass, and a formation's `motion` list or a play's `motion` entry can fix it. Effects: less read noise for the QB (`MOTION_READ` by kind, scaled by `1 − disguise`), +2 openness (more against press) for the motion man against man coverage and +0.6 against zone, screens helped by jet and orbit motion, a jet fake that holds the backside on runs (`bd` +0.1-0.3 by the jet man's speed), orbit helping misdirection runs, across motion adding a blocker, shifts catching slow-reading linebackers. A three-high shell halves these (and play-action's bonus is ×0.65 against it). The jet sweep and wildcat require jet motion. Illegal motion/shift flags scale with the team's motion rate. Calls are reported as `oc|Motion: <kind>` and `oc|No motion`; the team stat `motion_snaps` counts them.
   4. Pick personnel and formation, then the defensive package (section 2c).
   5. **Pass:** choose the concept (screen/short/medium/deep, play-action, flea-flicker). Pressure is a sigmoid of pass rush minus protection; under pressure the QB is sacked, scrambles (`SCRAMBLE_BASE` 0.08 + his speed) or throws it away. Each receiver gets an *openness* score from route skill vs coverage. The QB's read is a softmax over the receivers, sharper for better processors. Then roll completion, interception (`INT_LEVEL`, and the gap between the defender's ball skills and the quarterback's decisions over `INT_SKILL`) and drops, and draw yards after the catch from an exponential distribution plus breakaway chances.
   6. **Run:** choose the concept (inside/outside zone, duo, split zone, power, counter, trap, lead, draw, toss, crack toss, pin and pull, buck sweep, jet sweep, reverse, wildcat, dart, wham, insert zone, designed QB counter, QB power and QB draw, and the option family: zone read, inverted veer, midline, speed and triple option) from the coach's system (`playbook.SCHEME_RUNS`). Split zone, wham and insert zone use the tight end or fullback as the kick-out or lead blocker and the QB runs use the back as a lead blocker (`lead` in `trenches.run_matchups`); crack toss depends on the receivers' run blocking; duo gains against two-high shells. Option plays read an unblocked defender: the QB's decision making against the defender's recognition decides give, keep or pitch and whether the read was right. Blocking vs the front (plus the defensive call) gives `bd`; carrier skill vs tacklers gives `rd`. These set the stuff chance, a short "sure" gain (Gaussian, mean `RUN_BASE_MEAN` 2.1 before blocking), a long-tailed extra (exponential) and breakaway chances — the NFL shape: median 3 yards, mean ~4.3, about 10% of runs going for 10+.
   7. Resolve: post-snap penalties, injuries, momentum swings, the clock, first downs and turnovers.
      Injuries (`GameSim._injury_check` → `injuries.py`, three separately calibrated systems; check with
      `tools/injury_probe.py`). **Frequency:** each real event is one opportunity,
      `P = 1 − (1 − BASE)^(E·R)` (`injuries.chance`, BASE 0.0225), where E is the event's exposure
      (`injuries.EXPOSURE`: carrier, tackler, `open_field` for both men when a tackle ends a 12+ yard gain,
      contested target and defender, route, coverage, blocker, rusher, `shed` for a linebacker on runs, sack
      and QB hit) and `R = durability × age × (1 + load/80) × fatigue × H`. Durability
      (`injury_resistance`, 70 = 1.0) does not decline with age; age is `1 + 0.045·(age − body clock + 1)^1.4`
      past a personal body clock (the player's own decline age from `Player.curve` plus `inj_clock`), so it
      differs by position and player. `H = Σ w_t·m_t / Σ w_t` over the injury types the event can cause
      (`MECHANISM` mixes contact / twist / strain / pile weights per event, `POSITION_TYPES` reweights by
      position), with `m_t = (1 + recurrence[region])` and, for soft-tissue types, conditioning
      (`Player.cond`, rolled each camp from work rate, stamina and holdouts) and fatigue again. **Severity:**
      the type is drawn from the same weights, then a grade from `INJURY_TYPES` (knock / minor / moderate /
      serious / season, games, lasting-damage chance); durability plays no part, `recovery_mult` (age, work
      rate) and the Injury Severity setting scale the games. Knocks and minor injuries are named on the
      sideline, anything worse is "to be evaluated after the game". A player playing through a questionable
      injury (`injury["play"]`, set by `front_office.game_week_prep`) is checked at
      `substitutions.HURT_EXPOSURE` times the exposure and plays with `HURT_FORM` less form. Players in a
      return period (`Player.recovery`) start short of game shape (`kickoff_rust`) and play with
      injury-specific attribute penalties (`recovery_penalties`, in `GameSim.e` via `_rpen`). An injury with
      no games to miss is a knock:
      after `KNOCK_SNAPS` snaps the staff may send him back in (`_knock_returns`,
      `substitutions.knock_return_chance`: score, playoffs, the coach's protectiveness, the club's youth
      credit, the user's injury policy); he is listed in `GameResult.returned`.
3. **Fatigue and rotation.** Every player has an energy value (0-100) for the game. Each snap on the
   field costs energy by position (`engine.DRAIN`, scaled by stamina, heat and the fatigue sliders); the huddle
   gives a little back (less in a no-huddle), the sideline a lot, quarter breaks, timeouts and halftime more.
   Part of each snap's cost is "wear" that caps recovery until halftime. Below 86 energy, physical attributes
   lose `FAT_SLOPE` points per point (mental ones 30% of that) and injury risk rises. Before every snap
   `_rotate` compares each starter's value with fresher backups and the better option plays. The depth
   order wins: a player's value is the best rating at or below his place on the list, discounted by his
   own fatigue, so a backup only comes in to rest a tired starter, never because he rates higher. How
   readily: `POS_ROTATION` × the group's style × the snap's leverage. The style is the head coach's
   (`substitutions.coach_rotation`: five styles in `ROTATION_STYLES`, normalised so the league mean is the
   old baseline, `GROUP_SCALE` for the line) unless the user set the group on the Depth Chart
   (`ROTATION_STYLE`). Leverage (`substitutions.leverage`, once per snap): 3rd/4th down, red zone, the last
   two minutes of a half and a close finish are "high" (starters stay in), 1st down early or in a decided
   game "low"; `leverage_mult` scales by game management and keeps a coach's whole-game rotation unchanged.
   CPU clubs with youth credit give prospects (24 or under, 8+ below the ceiling) a small value bonus on
   low-leverage snaps (`dev_reps`). A name player's value gets up to `REP_SNAPS` (3%) from his reputation
   (`substitutions.rep_edge`), so close fatigue swaps lean toward him. Snap counts are recorded. Blowouts send the backups in only in the
   final minute (`_garbage`: `GARBAGE_CLOCK` 60 s, margin from `garbage_margin`: 17 points, adjusted by
   the coach's protectiveness, youth credit, playoffs, leading or trailing, the user's injury policy).
   Workload: `GameResult.wear` (end-of-game wear) becomes `Player.load` in `season._apply_game`
   (`update_load`: the part above `TYPICAL_WEAR` for his position adds up, `LOAD_KEEP` 0.65 a week,
   `rest_load` for a week without a game, reset each offseason); a player starts the next game
   `kickoff_wear(load)` short of full energy (at most `WEAR_CAP`).
4. **Slots on every snap.** `_formation` and `_defense_set` fill the field in order (QB and line, back,
   tight ends, receivers; defensive line, linebackers, corners, safeties) and skip anyone already placed,
   so a player listed at two slots plays one per snap and the next man takes the other. `_snap_units`
   receives the slot of every player: drain is by slot (`DRAIN`), `GameSim._at` applies his
   `position_fit.slot_deltas` (read by `e()`), snaps away from his position are counted in
   `GameResult.slot_snaps`, and each unfamiliar player blows his assignment with probability
   `BUST_RATE (0.05) × unfamiliarity ^ 1.2`. A bust loses his pass-protection rep (his rusher comes free),
   his run-blocking or run-fit matchup (`trenches.run_matchups(bust=...)`) or his coverage (+9 openness for
   the receiver); a receiver who busts ran the wrong route (-7). A receiver lined up at back or tight end
   draws a safety in coverage when one is free. Unfamiliar players also raise their unit's
   penalty odds (`PENALTY_RATE` 0.30 × unfamiliarity each) and are likelier to be the one flagged. The
   trenches code asks `pos(player)`, the slot he is playing, for every role check.
5. **Game plans** (`gameday.py`, `defense.scout`). `season.play_week` passes each club's games so far
   (`simulate_game(scouting=..., user_abbr=...)`); each staff studies the opponent's last `film` games
   (`gameday.film`: situational pass rates, personnel, defensive call counts, what offenses gained against it)
   blended with a prior from the coach's system. Defense: `read_offense` estimates the pass lean and the pass
   rate per situation bucket; `defense.scout` turns it into pressure, coverage and shell leans, box count, QB
   spy, bracket target and shadow corner, with errors that shrink with the coordinator's rating. In
   `_def_call` the box gets lighter or heavier when the offense throws more or less than usual in that bucket
   (`sit_lean`). Offense: `offense_plan` predicts the coverage mix (`coverage_prior` samples the defense's own
   call chooser; film counts move it), weights every pass concept by its expected coverage-beater edge
   (`concept_edges`, `defense.COV_EDGE`), and sets pass/deep/screen shifts, receiver target weights from WR vs
   CB matchups and the run side from the line. Its strength `g` = `plan` (1.0) x OC calling/20 x
   (0.5 + adaptability/20). Offenses that know the defense reads tendencies break their own (`self_read`).
   The weights merge with the user's Featured/Removed plays into `side.prefs`, rebuilt at every drive start
   from this game's `oc|`/`dc|` EPA (`gameday.learned`: concepts, runs and coverages that work get called more;
   a defense whose pressure gets burned blitzes less). The user's Game Plan choices override the defensive
   plan. At quarter breaks (mostly halftime) `defense.adjust` leans the defence against what is working, the
   offence leans toward it, and the defense refreshes its tendency read with today's snaps. An injury to a
   starter re-plans both sides (`_replan`); a sharp offense goes no-huddle against a tired front
   (`_tired_front`). The two-point decision uses the real matchup chance.
   **No difficulty setting**: every staff, CPU or user, decides at one fixed level, so how well it reads
   film, plans, adjusts and manages the game comes only from its own coaches' ratings. `gameday.effects(iq)`
   still describes staff sharpness (`sharp` moves decision ratings toward 20, `film`, `read` scouting error,
   `plan`, `learn`, plus `caution`), but the game always uses `gameday.NEUTRAL` (`effects(1.0)`, all neutral).
   Only research tools pass another `iq` to `simulate_game`: `tools/duel.py` plays identical pairings with
   one side sharper to measure what decision quality is worth. Old saves' `cpu_intelligence` is dropped
   (`settings.RETIRED_KEYS`).
6. **Line play** (`trenches.py`). Pass protection assigns every rusher a blocker (tackles on edges,
   guards on interior rushers, spare linemen slide toward the most dangerous rusher, TEs/backs chip or pick up
   blitzers); each matchup is a one-on-one won on the two players' attributes, with more time for the rush on
   longer-developing plays (`PASS_RUSH_BASE` calibrates the pressure rate). The first winner is the pressure
   and the beaten blocker is charged. Run blocking pairs blockers and defenders at the point of attack (and on
   the backside); the average margin is the blocking edge `bd`.
   `trenches.RUSH_SKILL` (14) is how far the best rushers stand out from the rest; `RUSH_POS` gives edge rushers the
   shorter way home, so they lead the league in sacks and tackles inside mostly push the pocket. A rusher who is wrecking
   a game draws help for each sack past his first (`SACK_HELP`), and a staff spares its quarterback after his sixth run of a
   game (`QB_CARRIES`), on keepers and option reads alike.
7. **Quarterback decisions.** Each receiver's read weight (`_receivers`) is his slot prior (WR1-4, TE1-2,
   back) × `e^(RECV_DRAW × (grade at his slot − 74))` (`RECV_DRAW` 0.022, so a tight end and a receiver of the
   same standing draw alike) × up to `REP_TOUCH` (8%) for reputation × the game plan's target weights ×
   `busy` (within a game, a receiver past six targets draws extra attention, `busy` = 1 / (1 + 0.11x + 0.015x²) for x targets over six (`BUSY`); nothing looks at his season
   totals). The concept, not only the pecking order, picks the first read: the read weight is shaken by a
   lognormal with sd `READ_ORDER_SD` (0.9), so the third receiver or the second tight end is the primary on
   some plays. **No stat caps:** carries, targets and sacks are never limited by a season count; extremes
   are rare because the mechanisms that produce them (talent, scheme, workload, coverage) are.
   **Backfield split** (`Side._backfield`): the lead back's lean is `BACKFIELD_BASE` (0.8) − 0.30 × the
   coach's committee + a talent-gap term (smooth, tanh) + stamina + archetype + `REP_CARRY` per point of
   reputation edge − `BACKFIELD_LOAD` (0.012) × his carried-over workload (`Player.load`) × (0.5 + the coach's
   protectiveness), turned into a share by a logistic (`BACKFIELD_SLOPE` 4.4) with no floor or ceiling.
   In a game `_pick_rb` moves it in log-odds: fatigue, garbage time, the hot hand (tanh), closing out a win,
   and a taper past 24 carries. A two-way star listed as the second back (`Team.cpu_role`) takes only
   `TWO_WAY_TOUCH` (30%) of the backup's carries when a natural back is behind him. Protection slides toward
   a feared rusher by his reputation (`RUSH_HELP`), not by this season's sacks.
   **Who makes the tackle** (`_pick_tackler`): every defender near the play has a chance, weighted by where
   it ended (`TACKLE_ZONE`: line, second level, open field, after a catch), the side for outside runs
   (`TACKLE_OUTSIDE`) and his pursuit/tackling/speed against his position's norm (`TACKLE_NORM`, e-fold
   `TACKLE_SKILL` 40 points); the man in coverage makes 25% of tackles after a catch himself. `TACKLE_ASSIST`
   (0.22; NFL 0.14 to 0.29 over 1999-2025) of tackles are shared; driving a runner out of bounds credits a tackle `OOB_TACKLE` (35%) of the
   time. Incompletions: `BATTED_SHARE` (3.5%) of short and medium ones are batted at the line (taller
   linemen, shorter quarterbacks: a pass defended for the lineman); `PD_HELP` (22%) of medium and deep
   breakups go to the safety help. A tipped interception goes to the nearby defender with the best hands.
   `_progression` orders the concept's reads, the QB perceives openness with noise
   that shrinks with decision making, throws when a read clears his threshold (gunslingers lower, later reads
   lower), else checks down, forces it or throws it away. Each extra read adds time for the rush. Smart QBs
   spot blitzes pre-snap and throw hot.
8. **Situations** (`situations.py`). A win-probability model (lead, time, expected points of the possession,
   pre-game edge) drives 4th-down and 2-point decisions, bent by each coach's aggression and game management
   (`FOURTH_CAUTION`, `TWO_CAUTION`). Timeouts, spikes, onside timing and the two-/four-minute clock are
   decided there too. Coaches' aggression drifts with league-wide 4th-down results (`eras.adapt_coaching`).
9. **Grades** (`grades.py`) turn each game's stat line into a 0-100 grade per player (per-position baseline and
   scale in `POS_NORM`), stored merge-safely as `grade_pts`/`grade_n`.
10. **Momentum** is a single value from -1 to +1 that shifts on big plays and turnovers, then fades. It nudges effective attributes, scaled by each player's temperament.

Every probability in the engine has a **calibration constant**. The NFL
targets are checked by `tools/calibrate.py` (league averages),
`tools/usage.py` (player-level distributions: carry shares, target shares,
1,000-yard seasons, stat leaders, upset rates) and `tools/stat_history.py`
(full leaderboards, team usage and league rates against `nfl_history.py`:
NFL 1999-2025 per 17 games, each figure a mean with the lowest and highest
season, rebuilt from nflverse data by `tools/nfl_history_build.py`). Port
those harnesses first. If the C# engine reproduces their numbers, the port
is correct.

**Plays.** For a pass, the engine:
1. picks the depth of the call;
2. picks a formation for the personnel group;
3. picks a concept from `playbook.py`, weighted by the coach's system and the user's playbook preferences; plays tagged `rz` or `two_min` are
   called mostly inside the 20 or in a hurry-up (`playbook.SIT_WEIGHT`).

The concept's routes then shape the passing play:
- Receivers whose routes match the call are the primary reads.
- Players assigned "block" help protection.
- The target's route depth sets the air yards.

Runs pick a run concept and a formation the same way. For the user's games
every snap stores a small diagram dict (formation, routes, defensive call,
result), which the live viewer animates.

**Special teams** (`specialteams.py`): kickoff types (deep, directional,
squib, pooch, onside, surprise onside, landing-zone kick, corner kick) and returns (middle,
sideline wall, wedge, reverse, return to the field, cross-block, throwback); punt types
(spread, directional, rugby, pooch, coffin corner, sky, shield, quick kick) against return
calls (return, wall, hold-up, twin returners, block, safe/fake-watch); field-goal block vs
safe. Named fakes (`FAKES`: up-back run, punter run/pass, holder run/pass,
swinging gate on two-point tries) are picked by `choose_fake` from the
situation and the punter's or holder's arm. Free kicks (`FREE_KICKS`) cover
the safety punt and the fair catch kick (a free field-goal try after a fair
catch, only near the end of a half). Under the old kickoff rules strong legs
force touchbacks (about 60% of kicks); once the committee adopts the dynamic
kickoff (`rules["dynamic_kickoff"]`), kickers aim at the landing zone, deep
kicks become touchbacks at the 30 (step 1) or 35 (step 2), short kicks give the
ball at the 40, onside kicks must be declared, and most kicks are returned.
Team stats `kickoffs`, `ko_returned`, `ko_start`/`ko_drives` and `quick_kicks`
feed the committee. Core special-teams players (backup linebackers, safeties,
corners, tight ends and backs) plus the special-teams coach make a unit rating
that moves return yardage on both sides.

**Advanced stats** (`advanced.py`): every scrimmage snap is valued with an
expected-points model (down, distance, yard line) fitted to this engine by
`tools/fit_ep.py`. EPA, success rate, air yards (aDOT, CAY), pressures,
coverage allowed and first downs are credited to players and teams.

**Potential and development** (`development.py`, `player.py`, `draft.py`). `Player.pa` is a hidden ceiling (CA
scale); the game shows it as the scouts' range (`scouted_pa_range`). Each offseason before his peak a player closes a
share of the gap to it:

    change = (PA - CA) x growth_share x growth_rate slider x circumstances x luck + wobble
    growth_share = (1 - GROWTH_LEFT ^ (1 / growing years)) x (0.78 at 21 ... 1.22 at his peak)
    circumstances = product of the factors below;  luck = lognormal (mean 1.075, sd 0.45);  wobble = N(0, 2.4)

The share does not depend on how many years he has left, so nobody is carried to his ceiling on schedule: with
ordinary circumstances `GROWTH_LEFT` (16%) of the gap is still open when his growing years end, and a slow developer
who sits ends far short for good. (The old rule divided the gap by the years left, which cancelled every bad
year.) The factors (1.0 = ordinary):

| Factor | Formula |
|---|---|
| Development speed (`Player.dev_rate`) | 0.5-2.0, his own trait: lognormal, sd 0.42 Raw, 0.35 Normal, 0.28 Polished |
| Work rate, ambition | 0.60 + 0.75 x work/100; 0.88 + 0.22 x ambition/100 |
| Coaching (`staff.dev_rating`), facilities | 0.49 + 0.90 x rating/20; 0.86 + 0.28 x facilities/20 |
| Playing time (`snap_share`) | 0.76 + 0.52 x share; 0.88 on the practice squad |
| Injuries (weeks missed) | 0.88 for 4-9, 0.62 for 10+ (and the ceiling's drift loses 3 CA from 8 weeks) |
| Production vs ability, morale, scheme fit, mentor, second position, contract year, culture, complacency | small, as before |

In his prime he still closes `PRIME_SHARE` of that share, less a growing wear; past it he declines (`curve()`, slowed
by work rate, durability, production and coaching). A young player who goes backwards loses technique, not speed.

The ceiling moves too: `_drift_potential` (work, ambition, coaching, snaps, production, injuries), half of each
year's growth surprise (`_carry_growth`), and `_fade_ceiling`, which removes 30% a year of the room he no longer has
the years to use (`projected_peak`). Breakouts, busts and late bloomers (`LATE_BLOOM`: a player in his prime gains
ceiling and 1.5-3 new growing years through `Player.bloom_late`) also move his development speed, and outplaying or
underplaying his rating with real snaps moves it by up to about 15% a year.

*Creation.* Draft prospects get a ceiling first (`PA_MEAN`, `PA_SD`, position offsets), then a gap below it:
`AGE_GAP x youth_gap x DEV_GAP[profile] + CEILING_GAP x (PA - 100)`, with a spread of 60% (`GAP_SPREAD`), so prospects
with one rating have very different ceilings. `PA_MEAN` is set so that the league's talent level stays where the match
engine is calibrated; re-check it with `tools/career_probe.py` after any change here.

*Class identities* (`draft_classes.py`). `roll` picks a theme from `IDENTITIES` (29: single positions, combinations,
and shapes such as one generational prospect, two rivals, weak, deep, no stars, hidden talent, or nothing special),
likelier when its position group's pipeline runs hot (`PIPE_PULL`), rarely one seen in the last four classes, and about
two times in five a flavor from `FLAVORS` (raw, pro-ready, speed, power: the mix of development profiles, ages and
archetypes). `build` turns that into each position's share of the prospects (`depth`) and ceilings (`lift`), thin
positions and headline prospects (`stars`). `_expectations` divides the averages back out, so league talent does not
move; `TRIM` takes off what the wider spread adds at the top. Setting `draft_class_variety` scales it, 0 = uniform.
The game never shows the theme: `describe` names the class from the consensus board (`BOARD_NORM`, what a typical
board looks like) and can be wrong. `League.draft_classes[draft year]` keeps the name, the outlook and, from
`JUDGE_AFTER` seasons on, how the class turned out (`judge`, against `TYPICAL`).

*Draft eras.* `step_era` runs before each class. Every movement in `MOVEMENTS` that is running (at most two) gains or
loses heat with what the league calls for (`_era_pull`: fame and money by position group, league averages, pipelines, a
star over `STAR_FAME`), builds at first, tires a little more each year, and ends below `ERA_COLD`; the same pull weighs
which one starts next. While it runs its positions get deeper and better at the others' expense, and its themes and
flavor come up more. Nothing has a set length or order. The players feed back into play through rosters, `adapt_coaching`
and archetype popularity. `League.draft_eras` keeps them all; `known` is set once scouts have noticed (news, History).

CPU clubs respond to classes in two places: `pick_value_factor` (up to 12% on this spring's picks in rounds 1-3) and
`run_value` (a needed position about to run dry on draft day). On the consensus board every prospect past the usual
first-round jobs at his position slides (`draft.FIRST_ROUND_JOBS`). Measure with `tools/class_probe.py`; refit its
`--baseline` tables after changing creation. `Player.draft["year"]` is the spring of the draft (the 2027 draft follows
the 2026 season).

*College careers* (`college.py`). Every prospect gets a fictional college career when his class is made
(`build_class`, after creation and before the media board), from its own random numbers seeded by league, year and
player id, so nothing else in the sim moves and no rating is touched. Programs (`PROGRAMS`, the 92 schools of
`names.COLLEGES`, in `CONFERENCES`) have a base level plus a slow random walk (`WALK`, `WALK_SD`) and an offense that
changes every `ERA_YEARS` or so (`STYLES`: pass share). `season(lg, year)` works out every program's season from the
league and year alone (no saved state): record against conference-level opponents, conference title games, a 12-team
playoff, bowls, an FCS playoff, top 25 and strength of schedule. A prospect is recruited by programs whose starters
are about his level (`_pick_school`), may redshirt, start, rotate or sit (`depth_bar`), may transfer (up from a small
school, or away from a crowded one), and gets hurt by his own durability (`INJURY_SEASON` x
`injuries.durability_mult`). His level each season is `LEVEL_AT + LEVEL_PER x (z + 3)` (z: CA against an average NFL
starter, less `GROWTH` per year back); `edge = (level - opponents' level) / EDGE_SCALE`; `eff = EFF_TOP x tanh(EFF_BEND x
(edge - 1)) + HELP x supporting cast + luck`; `_stats` turns eff, role, games and the offense into a box score (the best
cover men are thrown at less). A sleeper's tape shows only part of what the league misses.
Reading it: `box_score`/`rank_class` give the box-score standing in the class (`pct`, shown as Production);
`reads` gives the level the numbers imply put back in context (`adj`) and at face value (`raw`). A club's read
(`club_read`) mixes them by its GM's analytics trait (`mix_of`) with an error that shrinks as it scouts him;
`board_shift` moves its film estimate by `BOARD_WEIGHT` of the gap (times `INFORMATIVE` by position, at most
`BOARD_MAX`). The media board adds `media_points`; college
awards (`reputation.prospect_hype`) go to the best final seasons on paper (`honour_score`). Veterans without a career
(new leagues, old saves) get one on demand (`ensure`), keeping their school. Measured on 6 drafts with and without
`board_shift`: how well picks follow true potential and how many sleepers go drafted do not change beyond noise.

*Late rounds and undrafted.* A class is `DRAFTABLE` (314) ordinary prospects, `CAMP_BODIES` (140) with low ceilings,
and about `SLEEPERS` (70) future contributors everyone underrates: `Player.overlooked` CA points come off the ceiling
and `staff.DOUBT_NOW` (0.4) of them off today's rating in every club's estimate (`staff.draft_view`), the consensus
board and the scouted range. A fully scouted prospect loses 60% of the error; after a year in the league 40% of the
ceiling error is left, after two none. `tools/rookie_probe.py` measures how many rookies of each round become regular
starters, against the NFL (rookies of 2013-20). Match `SLEEPERS` and `SLEEPER_PA` to it after changes to growth or creation.
Measured on the same five leagues before and after: serviceable players a class from round 5 on 7.6 -> 26.8 (NFL 31),
all rounds 73 -> 86 (NFL 108), round 1 80% -> 74% and round 2 61% -> 50% (NFL 84% and 66%), because the extra starters
take jobs from early picks. Players at 90+ and 82+ and league scoring stay level; 74+ rises by roughly a tenth.

*Who uses it.* `projected_peak` (ceiling, speed and years left, no luck) is the common currency.
`front_office.seen_rate` and `seen_peak` are a club's scouted view of it, used by trade value (`trades.trade_value`),
the draft board, and early extensions (`rising`). Roster cuts and signings use `free_agency.player_value`.
`contracts.market_value` adds `UPSIDE_PAY` (25%) of the growth the league expects from the *scouted* range, so an asking
price never reveals the hidden ceiling, and an ambitious player with a lot of room asks for a 2-3 year deal.

*Which skills grow.* `_weights_for_change` raises a player as a whole: every skill his overall is made of, and the side
skills of his position (`player.CROSS_SKILLS`: a back's receiving, a corner's hands), grow at the same pace, body slower
(`GROW_ATHLETIC`, `GROW_STRENGTH`), sense a little faster (`GROW_MENTAL`), a training focus 2.5 times as fast. So a player
who grew to a rating has the mix of skills `generate_player` gives one made at it, and league stats stay level over decades.
Never weight growth by `POSITION_WEIGHTS`: that bought rating with the heaviest skills only, and in 20 seasons lifted
quarterbacks' accuracy by 8 points while defenders' awareness and anticipation fell, so completions and scoring climbed.

*Veterans.* `veteran_swing` gives any player past his growing years a yearly chance of a leap (`VET_LEAP`, x0.80 for
each year past his prime) or a drop (`VET_DROP`), a lognormal size in CA points (`VET_SIZE`). `season_form`, work rate
and long injuries decide which is likelier. After changing either, check that the league's mean and its 90+ count hold
over 12 seasons on several seeds.

*What the user sees.* POT as one number, the top of the scouted range (`Player.shown_pot`), development speed as his
staff read it (Slow, Steady, Quick, Rapid), the trend
(`development.trend`), a rating-and-potential bar, a projection chart with a good and a poor outcome
(`projection_path`), the expected peak, and how each offseason moved the scouted range. The staff report splits each
change between the factors, with more noise the weaker the coaches are. Young players also get a smaller mid-season
change after week 9.

*Measured* over three 12-season leagues before and after (`tools/career_probe.py`):

| | Before | After |
|---|---|---|
| Potential of 21-23 year olds rated 56-59: spread (sd), share 85+ | 6.5, 2% | 8.6, 6% |
| ... with little room (potential 7 points above at most) | 15% | 34% |
| Rookies who beat their potential by 4+ / end near it / 4-11 short / 12+ short | 10 / 57 / 31 / 2% | 10 / 39 / 37 / 14% |
| Late-round and undrafted players who became 82+ (three leagues) | 1 | 16 |
| Growth a year: Slow, Steady, Quick, Rapid developers | one speed for all (+3) | +2.1, +3.0, +3.8, +5.5 OVR |
| Growth a year: missed 8+ weeks against healthy | +3.0, +3.0 | +2.3, +3.0 |
| Growth a year: weakest against strongest third of staffs | +3.0, +3.2 | +2.8, +3.2 |
| Middle 80% of changes at 22 | +1 to +6 | 0 to +9 |
| Draft position against true potential, rating held level (r) | 0.37 | 0.52 |
| Talent, seasons 5-12: 90+, 82+, mean OVR | 52, 192, 63.1 | 51, 179, 62.7 |

`tools/dev_probe.py` gives a quicker talent and growth check, and `tests/test_development.py` covers the model.

**Settings.** Match Engine, League, Development and AI settings are stored in each league
(`League.custom_settings`, activated by `settings.use_league`), like ZenGM's league settings; a change made inside a
career stays in it, and the main menu's Settings hold what new careers start with. The salary cap slider moves
`League.salary_cap` itself, and front office variety rescales today's GMs (`front_office.rescale_personalities`); 1.0
everywhere is the realistic baseline.

**Contracts** (`negotiation.py`): contracts carry a signing bonus (spread
evenly over the cap) and guaranteed money; releasing a player leaves the
unamortised bonus plus unpaid guarantees as dead money. User negotiations run
in rounds against an agent (Hardball, Business, Easygoing) with limited
patience; the player's priorities (money, security, winning, role, loyalty)
change how he values an offer's years, guarantees and destination. Underpaid
stars may hold out at training camp (unavailable for games until they settle,
report, or are extended).

## 4. The season loop: `season.advance()`

```
preseason → regular (18 weeks) → playoffs (6 per conference) → season_end
          → resign → free_agency → draft → preseason …
```

Each step is a pure function of the league state. Before each week's games (and each playoff round)
`front_office.game_week_prep` has every staff decide on its questionable players (one game left on the
injury clock): a starter may play through it (`substitutions.play_hurt_chance`: his edge over the next man,
the stakes, the coach's protectiveness, the injury, the user's injury policy; never a concussion), and a
CPU club that `front_office.eliminated` says is out of the race raises its youth credit to
`ELIMINATED_KIDS`. After every game `season._apply_game` turns each player's end-of-game wear into
workload (`Player.load`). Things that happen weekly, in `_post_week` (plus single-game records after
every game; season records that fall, and men closing in on one in the last three weeks, make the news through
`records.season_record_news`, which keeps the marks to beat in `League.season_marks`):
- teams on a bye shed most of their workload;
- injuries heal (`season.injury_week`): the injury clock runs with occasional setbacks (strains most) and
  early returns (`injuries.weekly_progress`); a cleared player starts a return period (`start_return`:
  Limited for his first game, then Returning for 1-6 games with fading region-specific penalties), a
  serious injury flagged `lasting` at diagnosis takes its permanent toll at clearance
  (`apply_lasting_damage`, never durability), and recurrence risk (`Player.recur`, by body region) fades
  3% a week and ~45% each offseason; free agents heal too;
- morale moves;
- news is written;
- scouts learn about prospects;
- the owner's confidence moves;
- players learn the slots they are listed at away from their own position, converting players their new
  position and anyone training a second position (`position_fit.weekly_learning`);
- morale reacts a little to snaps away from his position (`position_fit.snaps_mood`);
- CPU staffs review out-of-position starters and two-way roles (`front_office.weekly_depth`);
- AI teams manage IR and the practice squad and sign depth (clubs out of the race keep healthy veterans
  28 and older on IR for the rest of the season, `front_office.ir_shutdown`);
- AI teams trade with each other;
- holdouts settle, report or drag on;
- Players of the Week are named.

At `end_season`:
- awards are given and history is recorded;
- front offices review the season (GM records, draft learning, owner sales, GM firings and hirings);
- the coaching carousel runs (coordinators can be promoted to head coach);
- contracts tick down;
- every CPU club sets its plan for the coming year;
- **eras evolve** (talent pipelines, coaching adaptation, scarcity feedback);
- **the competition committee meets** (it opens up the passing game when three seasons average under `STARVED_PPG` 20.8
  points or `STARVED_NYA` 5.65 net yards a pass, so a dull league doesn't stay dull, and gives defenses latitude above
  `RUNAWAY_PPG` 25);
- the combine takes place;
- the draft order is set (traded picks and compensatory picks included);
- staff turn over;
- the **owner reviews** the season and may fire you (always possible: there is no setting to turn it off; old saves drop `gm_can_be_fired`).

## 4b. Front offices: `front_office.py`

Every CPU club has three decision makers, all plain data plus small functions:

- **Owner** (`staff.Owner` plus `owner_traits`): patience, ambition, spending and meddling (1-20). Labelled with an owner type (Win-at-All-Costs, Patient Steward, Penny-Pincher, Meddler, Hands-Off, Showman, Trigger-Happy, Traditionalist). Each club also has a power structure: GM-led, Coach-led or Owner-run.
- **General manager** (`GM`): 12 traits (0-1) seeded from one of 12 archetypes (`GM_ARCHETYPES`) plus noise. Judgement (1-20) is kept separate from style. The GM also carries a career record, draft picks and `pos_belief`, which is learned from his own draft hits and misses.
- **Head coach**: a style label from his strongest rating, and `youth_trust`, which nudges close depth-chart calls toward young players.

**Plans** (`PLANS`):
- Each plan sets multipliers on pick, youth and veteran value, appetite to buy and sell, free-agent spending and playing time for the kids.
- `choose_plan` scores every plan from an assessment of the club: roster rank, last record, core age, young starters, stars, QB status, next year's cap load, owner mood and GM traits.
- It adds noise and hysteresis (the current plan gets a bonus, more while it is committed).
- A GM on the hot seat (`hot_seat`: his last three seasons against the owner's bar, softened in the first
  seasons of a rebuild) leans toward buying and away from rebuilding.
- Plans are set after each season and reviewed two weeks before the trade deadline (`update_plans`).
- **Priorities** (`priorities`, `PRIORITIES`, explained by `FOCUS_EFFECTS`): two or three per club, the best
  two always and a third if it scores `PRIORITY_BAR`. `priority_scores` rates every candidate:
  - position groups (`PRIORITY_GROUPS`: QB, OL, RB, WR+TE, EDGE, DT, LB, CB+S, K+P) by how far the starters
    sit below the league (`group_strengths`, cached; `PRIORITY_WEAKNESS` per sd), `GROUP_BASE`, the GM's
    `position_value` taste, the head coach's system (`_scheme_lean`: pass lean, front, blitz rate), and how
    far past their prime the starters are (`PRIORITY_AGE`; sellers skip this and discount non-QB groups);
  - the QB by `_qb_status`, judged against the league (franchise: 80+ or a top-8 starter at 76+; bridge:
    top 22 or 70+; else searching), so only clubs without a real answer look for a franchise QB;
    grooming a successor (a franchise QB 35+) and developing a young QB (24 or under, POT 78+);
  - the cap (95%+ of next year's cap committed), a closing window, the young core, the hot seat, stockpiling
    picks (rebuilds), getting younger (sellers with an old core) and landing a star (buyers with a
    star-chasing GM and few stars);
  - plus a lean seeded by club, GM and year (`PRIORITY_LEAN`).
  Effects: `front_office.needs(team)` raises `Team.needs()` at a priority group's positions
  (`PRIORITY_NEED`: × 1.35 + 0.06) for the draft, free agency, the trade market and trade value; the board adds
  3 at those positions; QB search and grooming a successor (trade value and draft board), developing a young QB
  (no blocking veteran signings), a tight cap (smaller re-signing and free-agency budgets), a closing window
  and the hot seat (veterans up, future picks down), locking up the young core (early extensions), stockpiling
  picks (pick value × 1.12), getting younger (25 and under × 1.08, 29+ × 0.90) and landing a star (85+ × 1.12,
  star-first free agency).

**One valuation feeds every decision:**
- `trades.trade_value` is on the draft-pick chart's scale (`roster_rules.pick_value`). A player's worth grows
  exponentially with his grade (`talent_value`: `TV_BASE × e^((grade − 74) / TV_SCALE) ×
  POSITION_VALUE`, flattening above 90), plus a share of the gap to the peak his club's scouts see
  (`front_office.seen_pa`), less `AGE_DECAY` a year past his position's usual prime (`ratings.AGE_CURVES`),
  plus contract surplus. An average starter at EDGE is worth about a third-round pick, an 85 about the first
  overall pick.
- Scouting fog (`seen_pa`): current ratings are public, potential is not. A CPU club knows its own players;
  for others it reads the scouts' range through its own scouting department with a lean of its own, fixed for the season.
- `player_mult` covers age by plan and trait, position value, stars or depth, loyalty to his own players, QB search, injury risk, scheme fit (`FIT_TRADE × scheme_weight × scheme OVR edge`, twice the weight at coach-led clubs) and a hot-seat veteran bias, plus a judgement error that stays fixed for the season.
- Position value blends a traditional table with an analytics table and leans with the league's pass rate. Analytics GMs read the last three seasons; old-school GMs read the last fifteen.
- `pick_mult` uses the plan and patience. `demand` uses hardness.

**Packages** (`package_in`, `lineup_loss`, used by `trades.package_values` in `evaluate`):
- Each incoming player is worth his value times his `role` on the receiving club after the deal (starter
  1.0, rotation 0.65, prospect 0.55, depth 0.30).
- Pieces are added biggest first, each extra one worth `EXTRA_PIECE` less, so several good players rarely
  buy a star.
- What a club gives up is valued half through its own eyes and half at the market price, plus, for a club
  trying to win now (`WIN_NOW` by plan), `LINEUP_WEIGHT` of the value this season's starting lineup loses.

**Where the valuation is used:**
- `trades.evaluate`: the user's proposals, through `package_values`.
- `market.py`:
  - buyers and sellers are chosen by plan and activity;
  - blockbusters for stars by all-in clubs;
  - salary dumps by clubs resetting their cap;
  - gamblers trade up, analytics GMs trade down;
  - both sides must agree;
  - the user's trading block (`block_offers`): each club's budget is the most it would give and
    still pass `trades.evaluate`, and it fills that with the best players or picks for the user;
  - `make_it_work` searches the user's picks and players for the cheapest addition that passes `evaluate`;
  - offers to the user come from buyers and active GMs, value the target through the caller's eyes and
    must pass the caller's own `evaluate`; accepting re-checks it, and an offer that has turned clearly bad
    for the club (the player got hurt) is pulled.
- `draft.board_value`: risk weights ceiling over polish, the BPA trait weights need, and QB search adds weight to quarterbacks.
- Draft-day trade-downs and trade-ups.
- The open market (`bidding.py`; what CPU clubs want is `front_office.market_offers`), before the draft, in five rounds:
  - `open_market` and `collect` put the CPU clubs' offers in as a round *opens*, so the user always acts before anyone signs.
    `League.bids` = {player id: [offers]}; an offer's `top` is the most that club would pay;
  - `resolve` ends a round, best players first. Each player ranks his offers with `standing` (`negotiation.offer_value` against
    his demands from that club: money, guarantees, years, winning, role) and signs nothing under `WAITS` of what he wants
    that round. The winner pays about what beats the runner-up;
  - the user's accepted offer waits for the end of the round, unless nobody else is in or it beats every rival by `BLOWN_AWAY`.
    Outbid by no more than `CALL_BACK`, he gets one call: the rival's best offer stands (its cap room is `held`) until he
    raises (`submit`, signed at once if it wins) or the next round ends;
  - asking prices fall by round (`free_agency.MOOD`), then `late_market` runs three more rounds after the draft (`MOOD_LATE`).
    From round 3 a club may cut a starter for a much better free agent, and in the late market restructure a deal for one;
  - stars (`front_office.STAR`: grade 84+ and far better than a club's starter) are a need from the first day, more so the bigger
    the step up. Clubs without the room find it (`_make_way`: cut the man he replaces, restructure up to `STAR_PUSH` deals;
    rebuilders don't borrow for anyone over 28), ask the agent what it takes (`STAR_RAISE`) and bid each other up to
    `STAR_LATE` of his full value late in the market, so nobody gets one for a fraction of it;
  - `camp_market` (from `season.start_new_season`, before the final cuts): clubs bid for unsigned players who improved by
    `CAMP_RISE` or more over the summer to `CAMP_GRADE`. Without these two rules about one star a season was still unsigned in
    week 1, now and then a 99 quarterback;
  - clubs keep room for their draft class while it is still to come (`spoken_for`);
  - deal lengths follow pay (`contracts.DEAL_YEARS`, NFL signings), then age. Nobody good signs for the minimum: clubs short of
    a body use `free_agency.street`, the best man they can pay;
  - a save from when the draft came first has no `market_year`: on draft day its market opens after the draft, and one in the
    middle of free agency finishes it and goes to camp;
  - a big last season costs extra (`big_year`, production rank far above ability rank; skill and defensive positions only):
    `big_year_pull` raises what a club pays by up to `BIG_YEAR_PAY`, most for clubs out of the playoffs with cap room (they open with their best offer), least for
    analytics GMs. His agent asks his own club for `BIG_YEAR_ASK` more (`resign_choices`, `negotiation.demands`). His play doesn't
    change, and motivation in a contract year or a letdown after one is left out on purpose: NFL 2014-25 shows neither;
  - spend factor (plan × owner wallet × GM);
  - star-chasers go after the top names;
  - value hunters chase bargains;
  - rebuilders skip 29+;
  - analytics GMs protect compensatory picks.
- Re-signing (`resign_choices`, run by `free_agency.ai_resign`): `cap_plan` budgets next season without
  the expiring deals, keeps back the rookie pool (`rookie_pool`), minimum bodies and the GM's reserve, and
  fills `CAP_USE` of the cap by plan. Wanted players (`resign_wanted`: depth rank, age against the position's
  prime plus `RESIGN_AGE`, plan) are kept in order of trade value; stars and cheap starters may stretch to
  the hard cap. Players may test the market (`tests_market`: ambition against the club's appeal).
- Early extensions (`extension_targets`, run by `free_agency.ai_extensions` at the end of the re-signing
  window): young core players in the last year of a deal, more often with the young-core priority and
  sharper judgement, within the cap plan.
- Training (`offseason_training`, before camp): each CPU player's training focus. Young players work on the
  most important group where they are weakest, veterans past their prime on Physical; the staff's teaching
  rating (sharpened by the dial) sets how often it gets the call right. `team.depth_score` gives the plan's
  youth playing time to young players by their upside.
- `hire_coach`: a slate of candidates, scored by `coach_fit`.
- Coach firing: owner patience, rebuild grace, and new GMs bringing their own coach.

**Seasonal review** (`season_end`):
- GM records are updated.
- Draft learning: picks from four drafts ago are graded against the same round.
- Copycat drift toward the champion's GM.
- Owner sales (2% a year).
- The GM carousel: firing by owner patience and ambition. Replacements come from the pool, a successful front office's lieutenant, or a new archetype weighted by recent champions, the owner's taste, scarcity, and contrast with the man who failed.

Settings: `gm_hot_seat` and `ai_personality_strength`, alongside the existing AI sliders. There is no difficulty setting:
front offices use `front_office.fx()` = `gameday.NEUTRAL`, so GM judgement (`judgement`), the scouting
department reading potential (`seen_pa`), plan noise, training choices and `smarts` (how fully `package_in`
and `lineup_loss` apply) come from each club's own people. `tools/fo_probe.py` checks the front offices: lopsided offers (2-3 depth players for a star or a
starting QB) and fair swaps against every CPU club, and with `--season` a season's trades, young stars lost
in re-signing, extensions and payrolls.

### Tags, tenders and options: `tenders.py`

Rules and prices only; what CPU clubs want is in `front_office.py` (constants next to `TAG_OVR`).

- `Player.tender` = `{"kind", "year", "club"}` marks the one-year deal he is held on; it is cleared when a season ends, when he signs
  a new deal or when he leaves. `tag_count` and `tag_last` count straight tags.
- Status by accrued seasons (`Player.years_pro`): under 3 exclusive rights, 3 restricted, 4+ unrestricted.
- Tag price: `League.tag_shares` keeps each position's top-5 and top-10 average as a share of the cap for five seasons.
- Season flow: `finalize_resign` runs `ai_tenders`, `ai_resign` (which may tag, `fo.tag_choice`), `ai_extensions`, `ai_options` for each
  CPU club. `bidding.next_round` first settles sheets the user left open, then `sheet_wave` lets rivals bid in the first two
  rounds.
  `camp_opens` is the deadline for long deals with tagged players.
- An offer sheet that isn't matched moves the bidder's own pick in the next draft (`roster_rules.transfer_pick`), and earns no
  compensatory pick. Sheets for the user's players wait in `League.offer_sheets` and show in the inbox.
- The fifth-year option lives in the contract: `option` ("used" or "declined") and `next_salary`, which `negotiation.tick` turns into
  his salary when the option season starts. `negotiation.yearly` gives the cap hit of each season.
- `tools/cap_probe.py` counts all of this over seasons.

### Before the draft: `homework.py`

- Truth, written with the class (`build_class`, own random numbers): `Player.college_trouble` (suspended, likelier for low work
  rate and temperament; or arrested without a charge, which says nothing) and `Player.old_injury` (region and a lasting extra
  risk, from a college injury of `SERIOUS`+ games). `injuries._recur` never lets that region fall below it.
- What a club sees: `traits`/`read` (character, shrunk toward ordinary by the error left), `medical` (exam error around the old
  injury's risk), both from a fixed draw per club and player, so a visit narrows the same view instead of rolling a new one.
  Screens show an unsigned rookie's personality through `seen_traits`, never `Player.hidden`.
- `League.visits`: `VISITS` a club from `season_end` to the first pick (`is_open`). CPU clubs choose in `combine_week`; the user's
  scouts fill what he leaves in `draft_day`.
- `board_points` moves a CPU club's board (`draft.board_value`), more for cautious GMs; `media_points` moves the media board for
  what is public.
- `opinions`/`split`: each scout's own number around the club's estimate, which stays as it was. `record_arguments` keeps every
  club's splits of the class in `League.scout_calls`; `judge_arguments` settles them three seasons later (`Scout.right/wrong`).
- `Player.draft_report`: what the user's staff believed on the day.

### Waivers and other clubs' practice squads: `waivers.py`

- `Player.waived` marks a man on the wire. Released players with under four seasons (everyone after the trade deadline) stay in
  `lg.free_agents` with it set, so nobody can sign them: CPU code picks from `free_agency.pool(lg)`, never `lg.free_agents`.
  Men moved to a practice squad carry it too and leave only if claimed.
- `waivers.run(lg)` settles everything before each week's games (and before the playoffs): the user's unanswered `lg.ps_bids`, claims in
  `claim_order`, then practice squads. On cut day squads form after the claims (`lg.ps_build`).
- CPU wants come from `front_office.waiver_gain` (ability and scouted growth over the last man at the position) against
  `CLAIM_GAIN`, `SEASON_GAIN` and `RAID_GAIN`, shifted by the GM's activity, risk and loyalty. `keeps_ps`: promote him or lose him.
- Offseason releases never touch waivers.

### Officiating crews: `officials.py`
- `League.crews`: seventeen crews, each a referee with four lasting habits (pre-snap, holding, coverage, roughness) as multipliers around
  1.0, a small shift each season, and a record of counted flags. `level` evens the seventeen out, so league-wide flags stay where the
  `penalty_rate` setting puts them. Own seeded numbers; old saves get crews with a made-up record of the last three seasons.
- `season.py` passes `officials.game(crew)` to `simulate_game(officials=...)`; the engine scales its flag chances in `_pre_snap_penalty` and
  `_post_snap_penalty` (`defense_flags` weighs a defensive flag between kinds; pass interference is its own roll of `DPI_MISS` on contested
  incompletions 8+ yards downfield, never drops, tipped balls or Hail Marys: about 1.0 a game as in the NFL, for the ball's air yards). A crew never knows who is home or who the clubs are. `None` plays at the
  usual rate. `GameResult.officials` and `.flags` (by kind) feed the records (`count`).
- Playoff games: experienced crews, and every habit times `PLAYOFF` (holding 0.62, coverage 0.77, from 133 NFL playoff games).
- Spreads are the NFL's 2015-2025 with luck taken out; `tools/officials_probe.py` prints the same sum for the game. What a crew is
  "known for" is read from its record (`read`), not its habits.

### Rivalries, old clubs and grudges: `rivalry.py`, `front_office.deal_ask`
- `League.rivals` keeps one entry per pair of clubs that has met: heat (0-100, words in `LEVELS`), the slower `base` under it, the
  series, playoff series, last result and streak. `season._apply_game` calls `rivalry.record` for every game; `season_end` cools the
  heat toward the base. Division pairs start with a tradition drawn from its own seeded numbers. Old saves start counting at `rival_since`.
- Nothing here reaches the engine. NFL 2013-2025: no measurable lift against an old club (+0.2 fantasy points, se 0.3), division games as
  close as others. A season without trades plays out game for game as it did before the feature.
- The pace was set by replaying every NFL season since 2002 through the module.
- `Player.left` (`rivalry.note_left`: trades, releases, expired contracts, offer sheets) drives the "first game against his old
  club" line on Home (`rivalry.preview`) and the news after it (`after_games`). Head coaches use `Coach.history`.
- Trading: `front_office.deal_odds` weights who a CPU club deals with (division opponents 0.34, from NFL trades 2002-2026: 3.5% inside a
  division against 9.7% by chance). `deal_ask` adds 4-12% to what a division opponent wants from the user, and up to about 20% for a grudge.
- Grudges: `trades.execute` logs each deal (`League.trade_log`, with each man's grade that day); `review_trades` looks back for two
  seasons after it (`STAR_LEFT`, `FLOP`, `PICK_STAR`) and `tenders.answer` adds offer sheets. Kept on the GM (`GM.memory`), against a
  person: full strength wherever that man works, 30% against the club once he is gone, fading 30% a season. Check with `tools/rivalry_probe.py`.

### Home crowds, rest and travel: `crowd.py`

- `Team.crowd` (0-100, shown on the club's page and Staff screen) moves 35% of the way each offseason toward tradition + fan
  support + the last three seasons' record + playoff runs. `Team.crowd_tradition` (hidden) follows it at 6% a year. Old saves
  get both from a local random stream the first time they are needed.
- `season.py` passes `crowd.venue(lg, home, away)` to `simulate_game(venue=...)`: `factor` (0.5-1.6, average 1) scales the
  engine's home form shift, `noise_flags` tilts pre-snap flags toward the visitors a little (the two sides cancel out), and
  `form_shift` adds rest after a bye (by coach adaptability) and a tiny cost per time zone. Without a venue (research tools)
  every stadium is the average one. The championship is neutral.
- Measured in points: average stadium about 2, the quietest about 1, the loudest about 3.4, a bye a little under 1, a time zone 0.1.
- The reference is every NFL regular-season game 1999-2025, adjusted for team strength (home teams 56.1%, +2.2 points; bye
  +1.4; no roof effect; a slightly smaller edge in division games). Check with `tools/crowd_probe.py`.

### League revenue and the cap: `revenue.py`

- `League.revenue` holds the books: the television deal (start, years, this season's pay), what television is worth on the market,
  local money, interest, the economy and one history row a season. It is worked back from the cap the first time, so old saves need
  nothing, and it scales when the user changes the cap by hand.
- `close_year(lg)` runs in `season.end_season`, before contracts tick: books each club's spending (`Team.spending`), rolls unused room
  into `Team.cap_carry` (less what it is short of the floor), moves `dead_next` to `dead_cap`, then `set_cap` books the season and sets
  the next cap. `League.cap_year` is the season the cap is for. It uses its own random numbers.
- Cap = 48.8% of expected revenue / clubs / 1.16 (benefits). Growth averages `cap_growth`; deals with small raises make it jump when
  they are renewed, interest (`showing`: close games, scoring, fame) moves it slowly, and 1.2% of seasons are disrupted.
- `split` shares the money: national evenly, gate 66/34, venue kept; local money follows `fan_support`. `fo.wealth` turns a club's
  income into at most 6% more or less free-agent money.
- Floor: 89% of the caps over each four seasons (`floor_gap`). CPU clubs short of it raise their budgets (`fo.cap_plan`).
- Restructures (`negotiation.restructure`): `contract["next_salary"]` is the higher charge from next season. CPU: `fo.make_room` (clubs trying to win now, before re-signing)
  and `fo.get_under_cap` (restructure, then cap cuts).
- Trades: signing bonus not yet charged (`negotiation.bonus_left`, restructured money included) stays with the club that trades the
  player, as in the NFL. `trade_split` gives its dead money now and next season (all now before camp, like a release before June 1),
  `leave_behind` takes it off the contract, and the new club pays `salary_elsewhere`. Every cap check goes through
  `trades.payroll_after`, for both clubs. `trade_value` prices a player at `salary_elsewhere` for everybody, since the bonus is paid
  either way; `fo.bonus_drag` is the cost of being charged early (more for win-now clubs and clubs short of room).
- Cap casualties (`fo.cap_casualties`, `cut_casualties`, CPU clubs, first thing when the re-signing window closes): a veteran is cut
  when his cap charge is over `CASUALTY_OVER` times his market value (less for a cap-disciplined GM) and what he is still to be paid
  beats the price of a man as good by `CASUALTY_SAVES` of the cap. The bonus left on his deal is charged either way, so it is not
  counted; guaranteed salary is. At most `CASUALTY_MOST` a club, never rookies, tagged players or a position at its minimum.
- Releases: `fa.release_cost` gives dead money now and next season. Two post-June 1 releases a year before camp, all of them after.
- `capplan.money_options` and `run_option` are what the user's window shows and does.

### Injury cover
`front_office.injury_cover` (from `free_agency.in_season_moves`) looks once at each CPU starter newly out
`INJ_EVAL_WEEKS` (3) or more: the next man up against the best healthy free agent at the position. It signs
only when the free agent beats the backup by `cover_margin` OVR points (5, lower for buyers, active GMs and
long injuries, higher for sellers, youth-minded GMs, short injuries and a young backup with upside), within
the cap; otherwise the depth chart promotes the backup (news for notable starters). The count-based
emergency signings stay as the floor. CPU depth charts ease a returning starter in for his first game
(`team.depth_score − injuries.ease_points`).

## 5. How eras emerge (no presets)

- `eras.evolve`:
  - Each position group's talent pipeline drifts. Kids chase prestige (fame plus money relative to a long-run baseline). Scarcity pulls the other way: thin positions attract talent.
  - Archetype popularity follows success.
  - `adapt_coaching` moves every coach's pass lean toward whatever is more efficient (net yards per attempt vs yards per carry). Defenses answer pass-heavy leagues with two-high shells, which soften run defense.
- Slow drift: each group also has a generational wave (`pipeline_wave`, a very persistent random walk), and the league's football culture (`style_drift`) drifts with what has been working. Coaches settle back toward their scheme *plus* that culture, so a passing (or running) generation can last decades.
- Front offices: analytics GMs re-value positions as the league changes, and GM styles spread when they win titles and fade when they fail (see 4b).
- `committee.review` changes rules (downfield contact, QB protection, holding, kickoff touchbacks, the dynamic kickoff) when scoring dries up, quarterbacks keep getting hurt or kickoff returns die out (the dynamic kickoff comes in when under 45% of kickoffs are returned, plus a small player-safety chance each year; step 2 moves the touchback to the 35 if returns stay under 55%).
- Coaching trees: successful coaches' assistants get hired elsewhere and take their mentor's tendencies with them. Innovators counter the trend.

## 6. Suggested porting order for Unity

1. Data model and ratings, with unit tests that compare against the Python outputs.
2. `engine.py` with `playbook.py`, `defense.py`, `specialteams.py` and `advanced.py` (all plain data
   tables plus small selection functions), then validate it with the calibration harness, running
   headless (a `dotnet test` project, or Unity in `-batchmode`). Re-fit the EP table with `tools/fit_ep.py` if the engine changes.
3. `season.py` and the league systems.
4. Save and load. A JSON schema mirroring `save_manager.export_json` is the easiest path; it is also what a local AI model can read.
5. UI. Keep the screen structure (sidebar plus screens). UI Toolkit `MultiColumnListView`s with sortable headers replace the Qt tables, and USS style sheets take the
   colors and spacing from `ui_theme.py`.

Random numbers: the Python code uses `random`. For deterministic replays in
C#, give the league one seeded RNG stream of its own (for example PCG32, not
`System.Random` or `UnityEngine.Random`, whose sequences are not guaranteed to
stay the same) and pass it explicitly.
