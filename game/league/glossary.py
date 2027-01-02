"""
glossary.py — plain-English explanations of every attribute, trait and rating.
Written for someone who knows football but is new to the game.
"""
import identity


ATTRIBUTE_DESC = {
    # Physical
    "speed": "Top-end speed once a player is moving. Wins footraces on deep balls, breakaway runs and pursuit angles.",
    "acceleration": "How fast he reaches top speed. Bursting through a hole, getting off the snap, closing on a ball carrier.",
    "agility": "Change of direction without losing speed. Cuts, route breaks, mirroring a receiver, dodging a rusher.",
    "strength": "Raw power. Holding the point of attack, pushing the pile, shedding blocks, breaking arm tackles.",
    "jumping": "Vertical leap. Wins jump balls and contested catches, and helps defenders contest them.",
    "stamina": "How long he plays at full effort. Low stamina means more rotation (especially running backs).",
    "injury_resistance": "Durability. How well his body holds up: lowers the chance of getting hurt on every play (about a quarter less at 90 than at 70). It does not make an injury any less serious, and it is separate from his injury history.",
    # Passing
    "throw_power": "Arm strength. How far and how fast he can throw — needed for deep shots and tight windows.",
    "short_accuracy": "Accuracy on quick throws under 10 yards: slants, flats, hitches.",
    "medium_accuracy": "Accuracy on 10-20 yard throws: digs, outs, crossers, seams.",
    "deep_accuracy": "Accuracy on throws 20+ yards downfield.",
    "throw_under_pressure": "Keeps accuracy when the pocket collapses or he's hit as he throws.",
    "touch": "Ability to drop a ball over a defender and into a receiver's hands — key on medium and deep throws.",
    "play_action": "How convincingly he sells the run fake. Better fakes freeze linebackers and open the field behind them.",
    "screen_accuracy": "Timing and placement on screens and quick throws behind the line.",
    # Ball carrying
    "vision": "Seeing the hole and the cutback lane before it opens. The most important trait for a runner.",
    "break_tackle": "Running through arm tackles and first contact.",
    "contact_balance": "Staying upright after contact to keep gaining yards.",
    "juke_spin": "Making defenders miss in space with jukes, spins and hesitation moves.",
    "stiff_arm": "Using the off arm to keep tacklers away.",
    "ball_security": "Protecting the football. Low ball security means more fumbles.",
    # Receiving
    "catching": "Reliable hands on routine catches. Low catching means drops.",
    "catch_in_traffic": "Holding on when a defender is draped on him or a hit is coming.",
    "spectacular_catch": "Highlight catches — one-handed, diving, toe-tap — when the throw isn't perfect.",
    "short_route_running": "Precision on short routes (slants, outs, hitches, drags).",
    "medium_route_running": "Precision on intermediate routes (digs, curls, comebacks, seams).",
    "deep_route_running": "Selling and stemming deep routes (posts, corners, go routes).",
    "release": "Getting off the line against press coverage without being jammed.",
    "separation": "Creating space at the top of the route — how open he is when the ball arrives.",
    # Blocking
    "pass_block": "Pass protection technique. Keeps rushers off the quarterback.",
    "run_block": "Run blocking technique: drive blocks, reach blocks, combination blocks.",
    "impact_block": "Knock-back power on contact — moving a defender off his spot.",
    "pulling": "Getting out of a stance and leading through the hole on power, counter and sweeps.",
    "footwork": "Kick-slide and balance in pass protection; especially important for tackles against speed.",
    # Pass rush
    "power_move": "Bull rush, long arm and other strength-based rushes.",
    "finesse_move": "Swim, spin, rip and speed-based rushes to win around blockers.",
    "pass_rush_iq": "Setting up moves, counters and timing — wins on third down when everyone knows he's coming.",
    # Run defense
    "block_shedding": "Disengaging from blockers to make the play.",
    "run_stop": "Holding the line against the run and controlling his gap.",
    "tackling": "Wrapping up and finishing tackles — fewer missed tackles and broken plays.",
    "hit_power": "How hard he hits. Big hitters force more fumbles.",
    "pursuit": "Taking good angles and chasing plays down from behind.",
    # Coverage
    "man_coverage": "Staying in a receiver's hip pocket in man-to-man coverage.",
    "zone_coverage": "Reading the quarterback and passing receivers off in zone coverage.",
    "press_technique": "Jamming a receiver at the line to disrupt his timing.",
    "interception": "Ball skills: turning a contested pass into an interception.",
    "pass_breakup": "Getting a hand in to knock the ball away; also makes contested catches harder.",
    # Kicking
    "kick_power": "Leg strength for field goals and kickoffs — longer range and more touchbacks.",
    "kick_accuracy": "Making the kick he has the leg for.",
    "punt_power": "Distance on punts.",
    "punt_accuracy": "Placement: pinning teams deep and avoiding touchbacks.",
    # Mental
    "awareness": "General football IQ: knowing the situation, the assignment and where everyone is.",
    "decision_making": "A quarterback's judgment — throwing to the right man, avoiding interceptions.",
    "progression_reads": "Working through reads 1-2-3 to find the open receiver instead of locking on.",
    "pocket_presence": "Feeling pressure and sliding away from it instead of taking sacks.",
    "composure": "Staying calm in big moments — clutch kicks, late-game drives.",
    "leadership": "Respect in the locker room. Leaders lift team morale and chemistry, settle the team when momentum "
                  "turns and make the best captains.",
    "play_recognition": "Diagnosing run or pass quickly; seeing through play-action and misdirection.",
    "anticipation": "Breaking on the ball before it's thrown — leads to interceptions and pass breakups.",
    "gap_awareness": "Defensive linemen and linebackers staying disciplined in their run gaps.",
}

TRAIT_DESC = {
    "consistency": "How close to his ability he plays each week. Inconsistent players have big highs and lows.",
    "work_rate": "Effort in practice and the weight room. The biggest driver of development and of how slowly he declines.",
    "temperament": "Discipline and composure. Low temperament means more penalties, bigger momentum swings and friction in the locker room.",
    "adaptability": "How quickly he learns a new scheme, team or role.",
    "ambition": "Drive to be great. Speeds up development and raises contract demands; ambitious players dislike long losing spells.",
    "big_game": "Rises (or shrinks) in the playoffs.",
}

RATING_DESC = [
    ("OVR (Overall)", "How good the player is right now at his position, 1-99. The scale is the same at "
                      "every position: 77 is an average starter, 84+ Pro Bowl level, 90+ elite. "
                      "A 99 is the best of the best: most seasons a league has only a few, some seasons none. "
                      "Depth players sit around 70 and fringe players in the low 60s and below. "
                      "A 77 kicker and a 77 quarterback are equally good at their jobs, not equally valuable."),
    ("POT (Potential)", "How good he could become if his development goes well. It is a ceiling, not a forecast: "
                        "two 60s can be a 60 with room for 90 and a 60 with room for 65. About one young player in "
                        "ten beats it, roughly four in ten finish close to it, and the rest fall short, some of them "
                        "badly. The number is the highest your scouts think he can reach: generous for a rookie, "
                        "closer to the truth near his peak and with better scouts. It "
                        "moves: each offseason work ethic, coaching, playing time, health and how he plays push it up "
                        "or down, and room he no longer has the years to use slips away. Quarterbacks and kickers "
                        "grow more slowly for longer. Past his prime a player's potential is simply his rating."),
    ("Development speed", "How quickly he turns potential into ability: Slow, Steady, Quick or Rapid. A Rapid "
                          "developer closes the gap to his ceiling about twice as fast as an ordinary one; a Slow "
                          "one usually runs out of growing years first. It is your staff's read: reliable for your own "
                          "players after a season, a guess for prospects and other clubs' young players. Outplaying his "
                          "rating speeds him up a little, struggling slows him down."),
    ("Development trend", "Which way his rating has moved over the last year or two: Surging, Improving, Stalled "
                          "(still has room but isn't growing), Near his ceiling, Slipping, In his prime, Holding on, "
                          "Declining or Fading fast."),
    ("What makes a young player grow", "Each year he closes a share of the gap between his rating and his ceiling. "
     "That share depends on his development speed, work ethic, position coach, playing time, facilities, health, "
     "morale, scheme fit and a veteran mentor, plus luck. It does not speed up to catch up: a talented player who "
     "sits, gets hurt or is coached badly falls short for good. Some break out, some bust, and a few bloom late in "
     "their prime."),
    ("Leaps and drops", "An established player is never finished. Each offseason a few veterans come back clearly "
     "better or worse, at any age: usually 3 to 7 OVR points, now and then 10 or more. A great season, hard work "
     "and youth make a leap likelier; a poor season, a long injury and poor work habits make a drop likelier. "
     "The two roughly balance across the league, so ratings do not climb forever. Past his prime a leap gets "
     "rarer every year, and he goes on aging from his new level."),
    ("Role ratings", "How well a player fits each role at his position (for example Power Back vs Receiving "
                     "Back). They use the same 1-99 scale but weight the attributes that role needs."),
    ("Situations", "What kind of player he is, read from the ratings he already has: no new numbers. Each of his "
     "position's football situations (quick slants, throwing under pressure, beating press, setting the edge ...) "
     "is a blend of his ratings, and it is compared with the rest of his own game, against what is normal at the "
     "position. Specialty: the thing he does best by a distance. Strength: clearly better at it than at the rest "
     "of his game. Solid: like the rest of his game. Weakness: clearly worse. It says what kind of player he is, "
     "never how good: a backup and an All-Pro can both be at their best from a clean pocket. In most situations it "
     "counts on the field too, a little: when that situation comes up on a play he plays slightly better in a "
     "strength and slightly worse in a weakness. Because every player is read against himself, it adds nothing to "
     "a player or the league overall; it decides where he is at his best, and so how he should be used."),
    ("Scheme overall (Sch OVR)", "His rating in a particular club's system. Each offense and defense leans on "
     "some roles at a position more than others: a Power Run offense wants Power Backs, Workhorses and Maulers "
     "and gets less from Receiving Backs, an Air Raid wants Receiving Backs, Slot receivers and pass protectors, "
     "a Tampa 2 wants Zone Corners and Coverage linebackers. The scheme overall weights his attributes toward "
     "the roles the system wants, so a versatile receiving back who is a 90 in general can be an 83 in a power-run "
     "offense and a 94 in an Air Raid. A good fit adds at most about 6 points, a poor fit costs at most about 10, "
     "and positions a system has no special demands at (and kickers) read their usual OVR. It is the staff's "
     "opinion of fit from his real attributes, and part of it shows on the field: a man who suits the system is "
     "called into the plays he does best and plays a little above himself on them, a poor fit a little below. Only "
     "the skills the system leans on move: a receiving back in an Air Raid gets more out of his catching and "
     "routes, and is the same man as ever on a run up the middle. All told it is worth up to about a third of the "
     "gap the number shows, set by the Scheme fit on the field slider. The gap says what kind of player he is, not "
     "how good, so a star and a backup of the same type fit a system alike. CPU coaches lean on it when they order the depth chart, and front "
     "offices when they value trades, free agents and draft prospects (most of all where the coach runs football "
     "operations). It changes whenever he moves clubs or his club hires a coach with a different system."),
    ("Playing out of position", "Anyone can be put at any slot on the depth chart. His rating there (Slot OVR) "
     "is that position's formula applied to his own attributes, so a receiver at running back is judged on vision, "
     "balance and breaking tackles, which receivers rarely have. Then his size and how well he knows the "
     "position count. His rating at his own position never changes, and his contract is valued at his own "
     "position, until he is moved to the new one for good."),
    ("Familiarity", "How well he knows a position, 0-100: always 100 (Natural) at the position he came up "
     "playing. Elsewhere he starts "
     "with what carries over (a tackle already knows a lot about guard, a receiver very little about corner) "
     "and learns from practice reps when he is on that slot's depth chart (starters get the most) and from "
     "game snaps there: about four weeks for a related move, a season or more for an unrelated one. "
     "Adaptable, football-smart players learn faster, and skills at a position he stops playing fade a little "
     "each offseason. Low familiarity costs his mental attributes, the techniques his own position never uses "
     "and, a little, the ones it does. Accomplished 90+, Competent 70+, Learning 45+, Awkward 20+, below that "
     "Unfamiliar."),
    ("Size fit", "Every position has a normal build. A player well outside it pays for it there: too light and "
     "he loses strength, blocking, block shedding and tackle-breaking (a 245 lb linebacker gets moved by 315 lb "
     "guards); too heavy and he loses speed and quickness; either way everything he does at that spot suffers a "
     "little. Inside the normal range there is no effect."),
    ("Slot POT", "What he could become at a slot once he has learned it: his rating there with full "
     "familiarity, plus the growth he still has in him, in proportion to how much the two positions share."),
    ("Position change", "Moving a player to a new position for good (Change Position on his profile, or "
     "right-click him on the Depth Chart). The new position becomes his listed one: his OVR, his contract value "
     "and his development follow it, and his potential is reset to what the staff expect him to reach there. "
     "He is not a natural yet: until he has learned it his OVR there carries the familiarity penalty (and the "
     "size penalty if he is the wrong build). His old position stays familiar, and moving him back makes him a "
     "natural there again."),
    ("Converting", "A player learning the position he was moved to (marked * in the depth chart). He gets "
     "practice reps there every week even as a backup, and training camp counts too. Good position coaches "
     "teach it faster. Each offseason a conditioning program moves his weight toward the position's normal "
     "build, by up to about 25 lb in all (faster for young players): bulking up costs a little speed and "
     "quickness, slimming down a little strength. He becomes a natural once he knows the position and is close "
     "to its build; a receiver who can never get big enough for tight end keeps a small size penalty."),
    ("Second position", "A training focus on his profile (Positions tab): he takes extra practice reps at a "
     "second position, so he learns it without being on its depth chart, and part of his offseason growth "
     "goes into its skills. It costs him a little development at his own position. Moving him there for good "
     "ends it."),
    ("Staff Position Report", "Your position coaches' view of where else a player could play: his rating there "
     "today, once he has learned it (and been conditioned for it), his potential there, how well he knows it "
     "and how many weeks it would take. Like every report it is their opinion: the better the position coach, "
     "the closer it is to the truth. Natural fit and Worth the work mean he should be about as good there as "
     "where he is; Could make the switch and Long project a few points worse; Emergency option and Not suited "
     "well below."),
    ("Draft class identity", "Every class is its own generation. It can be rich at one position or in a combination "
     "(a passing class, a ground-game class, the trenches), or have a shape of its own: one generational prospect, two "
     "rivals, a weak class with a few franchise talents, a deep class without stars. On top of that its players can be "
     "raw, ready to play, fast or powerful. Some classes have nothing special about them. A position is likelier to get "
     "its class while its talent pipeline runs hot. The media name each class from their own draft board, so they can be "
     "wrong. A strong class makes that spring's early picks worth more in trades, and clubs take a player sooner when "
     "his position is about to run dry. After four seasons the class is judged on how its players turned out: History, "
     "Draft Classes."),
    ("Draft eras", "Stretches of years in which the draft classes have something in common, such as a passing boom, a "
     "pass rush wave, the speed years or the lean years. Nobody schedules them. They start from what the league "
     "rewards: pass-happy seasons, sacks, a famous star that youngsters copy, a hot talent pipeline. They grow, can "
     "overlap, and fade when the league moves on. The players they bring then change how clubs play. Scouts name an era "
     "once they have seen it in two or three classes."),
    ("Sleepers", "Every class has a few dozen prospects the whole league gets wrong: ordinary in every report, "
     "future starters underneath. Most go in the late rounds or undrafted, and many never get their chance. Scouting "
     "a prospect thoroughly shows you part of it. Once he is on your roster your coaches see what they have; other "
     "clubs catch on after a season or two."),
    ("Pre-draft visits", "Between the end of the season and the draft you can bring in 30 prospects. An interview shows what a man "
     "is really like, your doctors look at him again, and your scouts learn a little more about his game. Other clubs do the "
     "same with their own lists. Your scouts use any visits you leave. Draft > Interviews and medicals."),
    ("Character and trouble", "Work ethic decides much of how a young player develops, and a short fuse brings penalties, "
     "headlines and friction. Clubs let a prospect with a red flag slide, cautious ones further than gamblers. Players "
     "suspended by their college often are poor workers or hotheads. An arrest without a charge scares clubs too, but says "
     "nothing about the player."),
    ("Medical grades", "A long injury in college may heal completely, or leave that part of the body likelier to go again for his "
     "whole career. Doctors read it from an exam and can be wrong both ways. A player who failed his physical can still "
     "have a career, and is often there much later than his talent says."),
    ("When scouts disagree", "Every scout has his own view of how good a prospect can be. Your club's estimate stays the same; a "
     "split tells you how sure to be of it. Good judges of potential, and the scout who covers his region, are right more "
     "often, and now and then one of them sees a sleeper everybody else has missed."),
    ("Tiers", "Elite 90+, Pro Bowl 84-89, Starter 76-83, Rotation 71-75, Backup 65-70, Fringe below 65."),
    ("Team ratings (OVR / OFF / DEF)", "A club's standing in its own league this season, built from its starters "
     "at every position. 74 is the league's average club in each unit; a few points either way is a small edge, "
     "ten or more a big one. Offense and defense are rated separately, so a club can be strong on one side and "
     "weak on the other. The spread follows how far apart the league's clubs really are, so in a season of real "
     "parity the gaps look smaller. The quarterback counts inside the offense rating."),
    ("Vacation mode", "When you sim several weeks at once you can let your head coach and staff run the club. They "
     "set the depth chart each week for injuries and form (players you locked keep their places), pick the "
     "inactives, use injured reserve and the practice squad, sign cover for long injuries and cut a player when "
     "they need the spot. Contracts, tactics and long-term plans stay yours. You also choose whether trade offers "
     "stop the sim, are turned down, or are left to your staff, who accept only a clear gain and never trade the "
     "starting quarterback. You get a summary at the end and can go back to your own depth chart."),
    ("Reputation", "Fame around the league, 0-100: Household name 85+, Star 70-84, Well known 55-69, Known around "
     "the league 40-54, Known to his fans 25-39, Little known under 25. Every game adds a little when he plays well "
     "and takes a little away when he does not, more at the positions people watch (a quarterback's every throw is "
     "seen, a guard's block is not) and more for a Player of the Week. After the season his year is ranked against "
     "everyone at his position: the best few become household names, and starters on winning clubs, playoff wins "
     "and titles get noticed. Fame rises quickly after a breakout season and fades slowly, but each further poor "
     "season in a row costs more than the last; honours such as All-Pro and MVP leave a floor. Rookies arrive with "
     "what the draft boards said about them, and a few college stars (the College Player of the Year and some "
     "All-Americans, mostly quarterbacks, backs and receivers) arrive famous whether or not they can play in this "
     "league. A short-tempered player sometimes makes the news off the field, and it costs the famous more.\n\n"
     "Name players cost more and draw more interest, and they get a slight edge in close playing-time calls: a CPU "
     "staff lists a well-known player a place higher when there is little to choose between two players, the "
     "quarterback looks his way a little more often, his coach gives him a few more snaps when rotating, and a "
     "famous lead back keeps a slightly bigger share of the carries. How much a name counts depends on the club: "
     "some head coaches play their stars, some play the best man whatever his name, a Showman or Meddler owner "
     "pushes for the stars (harder when the stands are emptying), and the benefit of the doubt runs out as his "
     "recent games turn against him. Never enough to keep a clearly better player on the bench for long."),
    ("Fan standing", "How his own club's fans see him: his fame, his years with the club, whether the club drafted "
     "him and the titles he won there. A player with four or more seasons and a high standing is a fan favourite. "
     "Some head coaches stay loyal to the veterans they have coached for years and give a fan favourite the nod in "
     "a close call; a Meddler or Owner-run club will not trade a star or a fan favourite cheaply."),
    ("Who gets the ball, and who makes the tackle", "Nothing in the game limits a player's totals. A lead back's "
     "share of the carries comes from his coach (a one-back staff or a committee), how much better he is than the "
     "next man, his stamina and style, and how worn down he is from recent weeks; a coach who protects his players "
     "spells a tired back sooner. Receivers get the ball when the play is designed for them and when they get open, "
     "and a defence rolls coverage toward a man who keeps getting it within a game. Tackles go to whoever is near "
     "the ball where the play ends (linemen at the line, linebackers at the second level, the secondary in the open "
     "field), and better pursuers and tacklers get there more often. Record seasons can happen, but only when the "
     "talent, the scheme and the season line up."),
    ("Skills (1-99)", "Skills are read against the man's position, like overall: about 80 is an average starter at the "
     "things his job is built on, 90 and up is among the best in the league, the mid 60s is a backup. Some skills "
     "read lower on purpose, because the job doesn't ask for them: receivers have the best hands, then tight ends, "
     "then backs, and cornerbacks well behind; a corner is no tackler next to a linebacker. Two players with the same overall can be "
     "very different men: a slow receiver with great routes and hands and a burner who rounds off his breaks can both "
     "be a 90, so look at the skills and not only at the number. A player who changes position moves to the new "
     "position's scale as he learns it."),
    ("Career year", "Now and then everything comes together: for one season a man plays well above his ratings. It can be a "
     "star who goes after a record or a steady starter nobody had heard of. Nobody can see it coming, his ratings don't "
     "show it, and the next spring he is himself again, so think twice before paying for one great season. The papers "
     "write that he is \"having the season of his life\" once his numbers are among the league's best."),
    ("Development", "Each offseason a player grows, holds or declines depending on age, potential, work ethic, "
                    "coaching, playing time, production, injuries, scheme fit, mentors and some luck. Playing "
                    "time counts his starts or his share of the snaps, whichever is more, so a rotation player "
                    "or a rookie who plays a lot without starting still gets the credit. Your staff's report "
                    "on his profile explains it — better coaches read it more accurately."),
    ("Raw / Polished", "How predictable a young player's development is. Raw players (about one in six) stay "
                       "hard to read until they are close to their peak: their ceiling moves more from "
                       "year to year and they break out or bust more often. Polished players are easier to "
                       "project — a higher floor and a lower ceiling — and change less. Most players sit in "
                       "between and are not tagged."),
    ("Team chemistry", "How well a club's players pull together, 0-100: Tight-knit (76+), Together, Steady, "
     "Restless, Divided and Toxic (under 26). Every week it moves part of the way toward the level its parts deserve: "
     "the players' mood (the loudest voices count most), the leadership of the strongest voices, how many starters "
     "were here last season, results, the head coach's motivation, friction from short-fused players and recent "
     "events. A tight-knit room plays about a point a game better than an average one and a toxic one about a point "
     "worse; it also keeps its composure after bad plays, draws fewer penalties, lifts its players' morale, helps "
     "young players grow and appeals to free agents. Every summer a new room forms: about half of last season's "
     "chemistry carries over."),
    ("Chemistry: Players' mood", "The squad's morale, weighted by each player's voice in the room. A sulking "
     "practice-squad rookie goes unnoticed; an unhappy captain is felt by everyone."),
    ("Chemistry: Leadership", "The leadership of the three loudest voices in the room. Strong leaders also soften "
     "the friction short-fused teammates bring."),
    ("Chemistry: Continuity", "The share of this week's starters who were with the club last season, against the league's usual. Rooms, and "
     "lines, take time to form; a club that turns over half its starters starts again."),
    ("Chemistry: Results", "The last four games and the season so far. Winning cures most things; a long slide "
     "tests a room."),
    ("Chemistry: Head coach", "The head coach's motivation rating and how much his players believe in him (his "
     "buy-in). His discipline rating counts under Friction."),
    ("Buy-in", "How much the players believe in their head coach, 0-100: Fully behind him (75+), Bought in, "
     "Listening, Doubting, Losing faith and Lost the room (under 30). Every week it moves part of the way toward what "
     "he has earned: results and losing streaks, his motivation, his credibility (reputation and titles), the mood "
     "of the club's six loudest voices, a new coach's fresh start, and a message that has gone stale after five or "
     "more seasons without the playoffs. An unhappy star with a short fuse can clash with him in public, more often "
     "under a strict coach. Buy-in is part of the locker room's chemistry, helps young players take to their "
     "coaching, tells free agents what the club is like and tells the owner whether the coach still has the room. A "
     "club out of the race whose players have lost faith in their coach stops playing for him."),
    ("Job security", "The owner's view of his head coach, from Secure to On the brink. He measures this season "
     "against what the roster should do (where it ranked before the season, a little higher for an ambitious owner), "
     "and adds losing streaks, seasons without the playoffs and a coach who has lost his players; recent playoff wins "
     "and titles buy time, and first- and second-year coaches are given some. Impatient owners feel it more. A CPU "
     "coach coaching for his job leans on veterans over young players, and one on the brink can be fired during the "
     "season: his best coordinator takes over as interim head coach, keeps the system, and the club decides after "
     "the season whether to keep him. The NFL fires one or two coaches in a season and makes about seven changes a "
     "year in all. Your own coach is yours to keep or replace (Staff)."),
    ("Working relationship", "How well the head coach and the general manager work together, 0-100: Close "
     "partners (75+), On the same page, Professional, Strained and At war (under 32). It comes from how alike their "
     "football beliefs are (young players or veterans, the numbers or the gut, stars or depth), how the two men get "
     "on, results, whether this GM hired him, who has the final say, a rebuild handed to a coach whose job is at "
     "stake, both men's jobs in danger, and moves that hurt the coach (his starters traded away in the season). A "
     "coach at odds with his GM plays his own way, so a rebuild's young players get fewer snaps. When it breaks down "
     "the owner settles a power struggle after the season: he backs the coach, the GM, or lets both go. At your "
     "club it is your coach's trust in you: results, whether you hired him, his starters traded away or released in the "
     "season (he remembers those longest) and good players added to his roster. A respected coach whose trust in you "
     "has gone (under 35) may step down after the season. Players notice a coach at odds with his front office."),
    ("Final say over the roster", "Who controls personnel (also the Power column). A respected coach who has won for "
     "years may be handed the final say, a big-name coach may demand it when he is hired, a losing one can have it "
     "taken away, and when a coach with the final say leaves it goes back to the GM."),
    ("Coaches grow and age", "Head coaches change too. A young coach in his first seasons learns game management "
     "and adaptability on the job, coaches past 60 slowly lose some of their adaptability and motivation, and a coach "
     "who was fired often comes back more adaptable. The coach's page shows what changed last offseason."),
    ("Chemistry: Friction", "Players with a short fuse (low temperament) bring friction, more when they are "
     "unhappy and when their ego is big (ambition and fame). A disciplined head coach and strong leaders soften it. "
     "Against the usual room's level, so a calm room reads as a plus."),
    ("Chemistry: Recent events", "What has happened lately, fading week by week: an incident off the field, a "
     "captain traded or released in season, a star who lost his job or went public, a players-only meeting."),
    ("Captains", "Five players wear the patch: two on offense, two on defense and one on special teams. The head "
     "coach names them each summer from leadership, experience, fame and a starting job, and avoids troublemakers. "
     "You can name your own on the Locker Room screen (up to six). A captain's voice carries further, and trading or "
     "releasing one in season shakes the room."),
    ("Voice in the room", "How far a player's mood and words carry: Loud, Heard or Quiet. Leadership, years in the "
     "league, fame, a starting job and the captain's patch all add to it; the practice squad is barely heard."),
    ("Room roles", "His part in the locker room. Captain; Leader (strong leadership and three or more seasons); "
     "Mentor (a respected, hard-working veteran); Professional (works hard and keeps his head); Team player; "
     "Newcomer; Short fuse (some friction); Disruptive (a lot of friction: a short fuse with a big ego, worse when he "
     "is unhappy). Unhappy means morale under 35. A disruptive star who loses his job or has had enough may go public "
     "and ask for a change of scenery; CPU clubs then try to move him, and other clubs pay a little less for "
     "trouble and a little more for leaders."),
    ("Partnerships", "Games a quarterback has thrown to each receiver, and games the offensive linemen have "
     "played beside each other. Timing takes time: a quarterback and a receiver in their first games together "
     "complete a little less often than a pair with two seasons behind them, and a line that has played together "
     "for two seasons blocks a little better than a new one. Partnerships go with the players if they move together."),
    ("Players-only meeting", "After three or more defeats in a row a respected captain may call the players "
     "together without the coaches. It lifts everyone's morale a little and steadies the room, once a season."),
    ("Playing out the string", "A club that is out of the playoff race with a divided room (chemistry under 38) "
     "can stop playing for its coach: its form drops until the season ends."),
]

# Football situations a player can be at his best or worst in (proficiency.py), by the name the profile shows
SITUATION_DESC = {
    "Quick game (slants, hitches)": "Getting the ball out on time to slants, hitches, sticks and drags.",
    "Throws outside the numbers": "Outs, comebacks and back-shoulder balls to the sideline: arm strength and timing.",
    "Anticipation throws": "Letting the ball go before the receiver breaks open, mostly against zone.",
    "Reading underneath coverage": "Seeing linebackers and robbers underneath, so short and intermediate throws "
                                   "against zone are not picked off.",
    "Deep ball": "Throws 20 yards and more down the field: accuracy, arm and touch.",
    "Throwing from a clean pocket": "Accuracy and reading the field when nobody is in his face.",
    "Throwing under pressure": "Still delivering with a rusher getting home.",
    "Play-action throws": "Selling the fake and hitting the throw behind the linebackers.",
    "Screens and touch passes": "Screens and passes that need touch over the first wave.",
    "Red-zone throws": "Inside the 20, where the field shrinks and windows close.",
    "Third-down throws": "Keeping drives alive when it matters: composure and reading the coverage.",
    "Inside runs": "Between the tackles: vision, balance and breaking the first tackle.",
    "Outside runs": "Getting to the edge: speed, burst and making a man miss.",
    "Short yardage": "Third and one, fourth and one, the goal line: falling forward through contact.",
    "Breakaway runs": "Turning a good run into a long one in the open field.",
    "Catching out of the backfield": "Routes and hands as a receiver from the backfield.",
    "Pass protection": "Picking up blitzers and chipping rushers for the quarterback.",
    "Lead blocking": "Leading through the hole for the ball carrier.",
    "Quick routes": "Winning fast on short routes: getting off the line and out of the break.",
    "Intermediate routes": "Digs, curls and crossers 10 to 19 yards down: route craft and separation.",
    "Getting deep": "Running past the coverage on go routes, posts and fades.",
    "Beating press": "Getting off a corner who jams him at the line in man coverage.",
    "Finding holes in zones": "Settling in the open spot between zone defenders.",
    "Contested catches": "Coming down with the ball with a defender draped on him.",
    "Yards after the catch": "What he makes of it once the ball is in his hands.",
    "Red-zone catches": "Winning in the tight spaces inside the 20.",
    "Moving the chains": "The reliable target on third down: hands, routes and knowing where the sticks are.",
    "In-line blocking": "Blocking defensive ends and linebackers from next to the tackle.",
    "Pass protection against speed": "Kicking out in time to stay in front of a fast edge rusher.",
    "Pass protection against quickness": "Staying square against quick interior rushers.",
    "Anchoring against power": "Holding his ground when a bull rush comes straight at him.",
    "Protecting on obvious passing downs": "Third and long, when the defense pins its ears back and rushes.",
    "Zone runs": "Moving in step with the line to stretch and cut off a front.",
    "Gap and power runs": "Down blocks, double teams and moving a man off the ball.",
    "Pulling and getting to the second level": "Running to the play and finding a linebacker to block.",
    "Short yardage push": "Getting low and moving the pile when a yard is needed.",
    "Quickness rush": "Beating a guard with first-step quickness and hands.",
    "Speed rush": "Bending around the tackle with speed and moves.",
    "Power rush": "Driving the blocker back into the quarterback.",
    "Rushing on passing downs": "Getting home when everyone knows a pass is coming.",
    "Holding the point against the run": "Not giving ground against a run straight at him.",
    "Taking on double teams": "Keeping two blockers busy so the linebackers run free.",
    "Chasing down plays": "Running down plays away from him.",
    "Setting the edge": "Keeping runs from getting outside him.",
    "Dropping into coverage": "Dropping back into a zone on a zone blitz.",
    "Fitting the run": "Being in the right gap and getting off blocks against the run.",
    "Zone drops": "Reading the quarterback and covering a zone.",
    "Covering backs and tight ends": "Staying with a back or tight end in man coverage.",
    "Blitzing": "Timing a blitz and getting to the quarterback.",
    "Running sideline to sideline": "Range against runs and passes to either sideline.",
    "Press-man coverage": "Jamming a receiver at the line and staying on him.",
    "Off-man coverage": "Playing off the line in man and closing on the throw.",
    "Zone coverage": "Reading the quarterback and breaking on throws into his zone.",
    "Carrying deep routes": "Staying on top of receivers running deep.",
    "Playing the ball": "Taking the ball away: interceptions and breakups.",
    "Run support": "Coming up to tackle against the run.",
    "Covering the deep middle": "Range as the last line of defense deep.",
    "Underneath zones": "Covering the short and middle zones in front of him.",
    "Covering tight ends": "Matching up man to man on tight ends.",
    "Playing in the box": "Playing near the line against the run like a linebacker.",
    "Taking the ball away": "Interceptions and breakups from the safety spot.",
    "Long field goals": "Kicks from 50 and beyond.",
    "Chip shots and extra points": "Never missing the short ones.",
    "Clutch kicks": "Kicks with the game on the line.",
    "Booming punts": "Distance and hang time.",
    "Pinning teams deep": "Dropping the ball inside the 20.",
    "Punting under pressure": "Clean punts with a rush coming.",
}

CONTRACT_DESC = [
    ("How the salary cap is set", "The cap is the players' share of what the league earns: 48.8% of all revenue, less their "
     "benefits, split evenly between the clubs. When a season ends the league adds up its money and sets the next cap. "
     "The League Money screen shows every part of it."),
    ("Shared and local revenue", "About 60% of the league's money is national, mostly television, and every club gets the same. "
     "Tickets bring about 20%: the home club keeps two thirds and the rest is shared by visiting clubs. Stadium money "
     "(suites, sponsors, parking, food) is the last 20% and stays at home. Clubs with more fans earn more, and CPU owners "
     "who earn more spend a little more freely in free agency."),
    ("Television deal", "National deals run 7 to 10 seasons with small yearly raises. By the end they pay less than the league "
     "is worth, so the next one usually brings a big jump, and the cap jumps with it. How big depends on the interest in the "
     "league and the economy when it is signed."),
    ("Interest in the league", "How many people are watching. It moves slowly with close games, scoring and how famous the "
     "best players are, and it lifts or lowers ticket money, stadium money and the next television deal."),
    ("Cap rollover", "Cap room you don't use is added to your limit next season."),
    ("Spending floor", "Over every four seasons a club must spend at least 89% of the cap on players. Whatever it falls short "
     "by can't be rolled over."),
    ("Restructure", "Pays part of a player's salary now as a bonus. The cap charge is spread over the seasons left on his deal, "
     "so you gain room this season and lose it later. It works once a season on deals with two or more years left. If you "
     "trade him, the part not yet charged stays with you as dead money."),
    ("Signing bonus", "Money paid to a player when he signs, charged to your cap in equal parts over his deal. Once paid it "
     "stays with your club: release or trade him and the part not yet charged becomes your dead money. In the offseason all "
     "of it counts at once. From training camp on, this season's part counts now and the rest next season. The club that "
     "trades for him takes only the rest of his salary, so he costs it less than he cost you, and clubs think twice before "
     "they trade a player with a lot of bonus left."),
    ("Dead money", "Bonus and guaranteed money that still counts against your cap after a player has gone. "
     "Rebuilding clubs often start a new league with some, left by players from before you arrived."),
    ("Cap casualty", "A veteran released before free agency because he costs much more than his play is worth now. His club "
     "takes the dead money to spend the rest elsewhere. Disciplined general managers cut sooner. He goes to the open market."),
    ("Post-June 1 release", "Splits a released player's dead money between this season and the next. Before training camp you "
     "can do it with two players a year. From camp on, every release works this way."),
    ("Unrestricted free agent", "A player with four or more seasons whose deal has run out. He can sign with anyone."),
    ("Restricted free agent", "A player with exactly three seasons whose deal has run out. His club can tender him for one "
     "year. Other clubs may still sign him to an offer sheet early in free agency, but his club can match it. The higher "
     "the tender, the better the draft pick a rival gives up if his club lets him go: a first-round tender (2.7% of the "
     "cap), a second-round tender (1.9%) or right of first refusal (1.2%, no pick)."),
    ("Exclusive rights free agent", "A player with fewer than three seasons whose deal has run out. If his club offers a "
     "one-year deal at the league minimum, nobody else may sign him."),
    ("Franchise tag", "Keeps an expiring player for one season. He is paid the average of the five highest salaries at his "
     "position, or 20% more than he made if that is higher. Each club has one tag a year, franchise or transition. A second "
     "year in a row costs 20% more than the last, a third 44% more and at least the quarterback price. Ambitious players "
     "dislike being tagged. He can still sign a long deal until training camp opens; after that he plays on the tag."),
    ("Transition tag", "A cheaper tag, at the average of the ten highest salaries at his position. Other clubs may sign him "
     "to an offer sheet. His club can match it, but gets no pick if it lets him go."),
    ("Free agency", "The open market, before the draft. It runs in five rounds: the first two days, the first two weeks and "
     "April. Clubs put their offers in when a round starts, and each player picks the best one for him when it ends: money, "
     "guarantees, years, a contender and a starting job all count. If nobody offers enough he waits, but his asking price "
     "drops every round. Your own offer is weighed against the others. If a rival beats it by a little, his agent calls and "
     "you get one chance to raise. After the draft the players still left sign for less. A star rarely waits long: clubs he "
     "would clearly make better cut the starter he replaces or move other players' money into later years to fit him in, and "
     "bid each other up. A free agent who improves a lot over the summer gets calls when camp opens."),
    ("Paying for a big year", "A player whose last season was far above his usual level costs more than his rating says. He asks "
     "his own club for up to 15% more, so a good team with little cap room may lose him. In free agency clubs that missed the "
     "playoffs and have room to spend may pay up to 35% too much, while GMs who trust the numbers hardly do. The big season "
     "doesn't change how good he is, so the deal can look bad a year later. In the NFL pay follows a player's last season "
     "about four times as much as the one before, but his next season follows it only twice as much."),
    ("Offer sheet", "A contract a restricted or transition-tagged player signs with another club. His own club can match it "
     "and keep him on those terms, or let him go and take the pick his tender was worth. They come in the first two signing "
     "rounds of free agency and are rare, because most are matched. You need your own pick in that round to make one."),
    ("Fifth-year option", "After a first-round pick's third season his club can add a fifth year to his deal. The price is "
     "guaranteed and depends on what he has done: the franchise tag price after two All-Pro seasons, the transition tag "
     "price after one, and otherwise an average of the 3rd to 20th best salaries at his position for a regular, or the 3rd "
     "to 25th for a part-time player. Declined options leave him in the last year of his deal."),
]

STATS_DESC = [
    ("EPA (Expected Points Added)", "Every down, distance and field position is worth a number of points "
     "on average (1st-and-10 at your own 25 is worth about +0.8, 1st-and-goal at the 2 about +5.5). EPA is how "
     "much a play changed that number. A 4-yard run on 3rd-and-6 has negative EPA even though it gained "
     "yards; a 12-yard catch on 3rd-and-10 has a big positive EPA. The values come from this game's own "
     "simulation, so they match how the league actually plays."),
    ("EPA per play / per dropback", "Average EPA. Around 0 is average; +0.10 is a very good offence; "
     "for a defence, lower (negative) is better."),
    ("Success rate", "Share of plays with positive EPA. Good offences are above 50%."),
    ("Dropbacks", "Pass attempts plus sacks plus scrambles: every time the quarterback dropped back to pass."),
    ("aDOT (average depth of target)", "How far past the line of scrimmage the passes travel on average, "
     "caught or not. High aDOT = vertical passer or deep threat; low = quick game, check-downs."),
    ("CAY/Cmp", "Completed air yards per completion: how far the ball travelled in the air on catches."),
    ("Pressured / Pressure%", "Dropbacks where the rush got home before the throw (sacks, hits, hurries). "
     "For a pass rusher, Pressures counts how often he was the one who got there."),
    ("Target share", "Share of the team's targets that went to this player."),
    ("Who gets the ball", "An offense is built around its best weapons: the better a receiver or tight end is "
     "at his slot, the more often he is the quarterback's first look, so the top receiver gets the most targets "
     "and a low-rated backup few. How open each man gets on the play still decides where the ball goes, and "
     "defenses scheme against a receiver who is getting a huge share."),
    ("YAC/Rec", "Yards after the catch per reception."),
    ("Coverage: Tgt / Cmp / Rating allowed", "Throws at the receiver a defender was covering, completions "
     "allowed and the passer rating on those throws. Lower is better."),
    ("1st Dn", "Plays that gained a first down or a touchdown."),
    ("Snaps / Snap %", "Plays a player was on the field for. Snap % compares him with the team's busiest player "
     "on that side of the ball."),
    ("Stops", "Tackles that ended a play as a failure for the offense (negative EPA)."),
    ("Missed tackles", "Charged to a defender who whiffed on a play that went for a big gain."),
]

GAMEDAY_DESC = [
    ("Waivers", "Where young players go when their club cuts them. From training camp's final cuts until the season ends, a "
     "player with fewer than four seasons who is released, or moved to the practice squad, can be claimed by any club before "
     "the next game. After the trade deadline that goes for older players too. If several clubs claim him the worst one gets "
     "him: last season's draft order for the first three weeks, the standings after that. The new club takes over his "
     "contract. If nobody claims him he is a free agent, or joins his club's practice squad. Put in claims under Free "
     "Agency > Waivers."),
    ("Signing off a practice squad", "Another club's practice-squad player can be signed during the season, but only to your "
     "active roster, where he must stay three weeks, and not in the week you play his club. His club can keep him by "
     "promoting him. When a club wants one of yours, the Inbox asks you before the next game: promote him or let him go. "
     "Active GMs and gamblers do it most, loyal and cautious ones least."),
    ("Home atmosphere", "How hard a stadium is for visitors, 0-100: Deafening (85+), Very loud, Loud, Lively, Subdued "
     "and Quiet (under 25). Every stadium has its own tradition, but the crowd follows the club: seasons of winning, "
     "playoff runs and a title make it louder, losing seasons quieten it, and a long run slowly changes the "
     "tradition itself, so a small market on a good run can become a hard place to play. On game day it is louder "
     "when the home side is winning this season and in the playoffs. A "
     "louder crowd is worth more of a home edge than an average one (about two points) and "
     "makes the visiting offense jump or run out the play clock slightly more often; a quiet one is worth less. Shown on "
     "the Staff screen (yours), each club's page, the live game and the box score."),
    ("Officiating crews", "Seventeen crews share the games, each led by a referee with habits of his own: how much holding he "
     "calls, how tight he is on pass coverage and how quick he is to flag rough hits. Before the snap they are nearly all the same. "
     "The differences are as big as in the NFL: the strictest crew on holding calls about half as much again as the loosest, but for all "
     "flags together it is only about two a game. No crew leans toward the home team or either side; a strict one simply costs more to an "
     "undisciplined team. In the playoffs every crew lets more go, holding above all. Teams > Officiating Crews shows their records, "
     "Home shows who has your next game, and the box score who had the last one. Referees retire, and new ones take a season or two "
     "to get to know."),
    ("Rivalries", "Every pair of clubs has a history, 0-100 on its club page under Rivals: Some history (18+), Rivals (30+), "
     "Heated rivals (47+) and Bitter rivals (62+). Division opponents start with some of it. Close games, games between two "
     "good clubs, late races for the division and above all playoff meetings heat it up, and it cools each offseason, so "
     "two clubs that keep meeting in January can become rivals from different divisions while an old rivalry fades when "
     "neither side matters. It doesn't make anyone play better: in the NFL, division games are as close and as "
     "predictable as any other. It changes business. Clubs rarely trade with a division opponent (3-4 in 100 NFL trades), "
     "and when you ask one, it wants about 4-12% more for the same player."),
    ("Old club", "The first time a good player meets a club he left in the last two seasons, the Home screen says "
     "so before your game, and the news does afterwards if he had a big day. The same goes for head coaches. There is no bonus for it: NFL players do not "
     "play measurably better against their old clubs."),
    ("Grudge (GM)", "General managers remember. A player who became a star after they let him go, a good player who was never "
     "the same after they traded for him, a pick that turned into somebody, or a restricted player taken with an offer sheet "
     "is held against the GM who got the better of them (including you). He asks that man for up to about 20% more in trades and CPU "
     "clubs call each other less. Hard bargainers make more of it. It fades by about a third each season, follows both men if they change "
     "clubs, and mostly ends when one of them is out of a job. The Trades screen and each club's Front Office "
     "page show what he hasn't forgotten."),
    ("Rest and travel", "A club coming off a bye week, or a first-round playoff bye, is a little fresher and better "
     "prepared, worth a little under a point; more under a head coach with high adaptability, less under a low one. The "
     "visitors lose a little for every time zone they cross, but only a little: players travel all the time, and "
     "studies find the effect is small."),
    ("Fatigue", "Every snap costs energy — linemen and pass rushers burn it fastest, quarterbacks barely at all. "
     "The huddle gives a little back, the sideline a lot, halftime most of it. A tired player loses speed, "
     "strength and technique and is more likely to get hurt. Stamina decides how fast he tires. Heat and "
     "no-huddle offenses (which stop the defense substituting) wear players down faster."),
    ("Injuries", "Anyone in the collision can get hurt, not just the ball carrier: the runner and the man "
     "who tackles him (most of all a tackle in the open field at full speed), a receiver and his defender on "
     "a contested throw, linemen and linebackers taking on blocks, receivers and defensive backs pulling "
     "muscles in their routes and coverage, and the quarterback when he is sacked or hit as he throws. Each "
     "of those moments is one small chance, so a back with 25 carries is exposed far more than a backup "
     "with 8 snaps. The odds also depend on the player: durability, age (each player's body has its own "
     "clock, so some veterans stay healthy well past the usual age), injury history, conditioning, fatigue "
     "and season workload. What happened on the play decides what kind of injury it is: pile-ups hurt "
     "knees and ankles, sprints pull hamstrings, sacks hurt shoulders. How often players get hurt, how "
     "badly, and how long they are out are separate: the league's Injury Rate and Injury Severity settings "
     "move the first two."),
    ("Injury tiers", "Knock: no games missed, he may come back into the same game. Minor (bruises, mild "
     "strains and sprains): about a game. Moderate (hamstring strains, ankle and shoulder sprains): two to "
     "five games. Serious (muscle tears, fractures, ligament damage): a month or more. Season-ending (a "
     "torn ACL or Achilles, a bad break): the rest of the year and often into the next. The trainers name "
     "minor injuries on the sideline; anything worse is diagnosed after the game, with a timeline that "
     "can still change: rehab has setbacks (strains most of all) and some players are ahead of schedule. "
     "Older players and poor workers heal slower."),
    ("Recovery", "An injured player goes through stages: Out (just hurt), Rehab, then Questionable with one "
     "game to go. Once medically cleared he is Limited for his first game back (short of game shape, so he "
     "tires sooner and plays fewer snaps; CPU staffs often start the healthy backup) and then Returning for a "
     "few games, with penalties tied to the injury that fade week by week: a hamstring costs speed and "
     "acceleration, a knee speed and cutting, a shoulder strength and tackling, a hand catching and ball "
     "security. Ratings shown on the screens stay his healthy ratings."),
    ("Recurrence", "An injury raises the odds of hurting the same part of the body again, most of all "
     "hamstrings, groins and concussions, and most of all while he is still coming back from it. The risk "
     "fades over the following weeks and by about half each offseason; repeated injuries to the same spot "
     "add up. Shown as a body part worth watching, or recurring problems, on the player's profile. It is "
     "separate from durability: a durable player can still have a bad hamstring."),
    ("Lasting damage", "Only some serious injuries leave a permanent mark: a torn ACL or Achilles, a bad "
     "break or a foot injury can cost a step of speed or explosiveness for good (a torn pectoral some "
     "strength). Older players and poor workers lose more. Most injuries, including many serious ones, "
     "heal completely."),
    ("Conditioning", "How fit a player reports to camp this season: work habits, stamina, and a holdout "
     "costs him camp. Poor conditioning makes muscle strains (hamstrings, groins, calves) more likely. "
     "Rated Excellent, Good, Average or Poor on the player's profile."),
    ("Injury cover", "When a starter goes down for three weeks or more, a CPU front office compares the next "
     "man up with the best healthy free agent at the position. It signs someone only when the street has a "
     "clearly better player: contenders and active GMs sooner, rebuilding clubs rarely, and a young player "
     "with upside behind the starter often gets his chance instead. Otherwise the depth chart simply "
     "promotes the backup, who plays more snaps and tires more."),
    ("Rotation", "Your depth chart decides who plays. On every snap the staff checks how tired each starter "
     "is, and a fresher backup comes in to rest him when that is the better option at that moment. A starter "
     "is never benched just because someone listed behind him rates higher. Defensive linemen rotate the most, "
     "offensive linemen and quarterbacks never. Coaches rest players mostly on early downs and keep their best "
     "men on the field on third down, in the red zone, at the end of a half and late in close games (sharper "
     "game managers more so). Each head coach has a rotation style (see Rotation style); on the Depth Chart you "
     "can follow it or set each group yourself. In a blowout the backups come in only in the final minute."),
    ("Benching on tape", "CPU staffs watch the tape. After every game they compare each player's game grade with "
     "what a player of his rating usually grades at his position, and keep a running read that counts the latest "
     "games most and needs a few full games before it says much. A starter who keeps grading below his rating "
     "can lose his job to the man behind him when the two are close; a backup who plays well when he gets in "
     "can win it. Most of it is real (form runs hot and cold) and some is just a bad week, so staffs get it wrong "
     "sometimes, as real ones do. A head coach who goes by the tape moves faster; one who is patient with his "
     "starters waits longer. Last week's starter keeps a small edge, so two close players don't swap every week. "
     "High draft picks on their first contract get extra playing time because the club has invested in them, "
     "fading over four seasons. During a game a CPU staff may pull a quarterback having a bad day when his "
     "backup isn't much worse, more often when the game is slipping away and rarely for a big name. Your own "
     "depth chart is yours: these changes happen only at CPU clubs, and show in the news."),
    ("Rotation style", "How freely a head coach substitutes, by group. Rides his starters: his best players stay "
     "on the field and tire. Balanced: the league norm. Rotates the defensive line: a deep line rotation to "
     "keep the pass rush fresh. Rotates the backs and receivers: more snaps for the second back and the "
     "fourth receiver. Rotates heavily: fresh legs everywhere. Riding the starters wins more snaps from the "
     "best players but builds workload and fatigue, which make injuries more likely. Shown in the coach's "
     "style on the team screens."),
    ("Workload", "Wear that carries over from game to game. A player who plays a heavier game than a "
     "full-time starter at his position normally does (fatigue is measured at the final whistle) carries "
     "some of it into next week and starts short of full energy, so he tires sooner. About two thirds of "
     "it is still there a week later; a bye or a week off takes most of it away, the offseason all of it. "
     "Shown as Heavy workload or Worn down on the Depth Chart and the player's profile."),
    ("Questionable", "A player with one game left on his injury clock. Before each game his staff decides "
     "whether he plays through it: more often for a starter who is clearly better than the man behind him "
     "and in the playoffs, less often for a protective coach, a muscle strain that can come back worse or "
     "a club out of the race. Concussions always sit. Playing hurt he gives up a little of everything and "
     "is more likely to get hurt again. Your club follows the Injured players choice on the Depth Chart "
     "(head coach decides, play through it, or protect them)."),
    ("Inactive", "A player on the 53-man roster who doesn't dress for a game. 48 of the 53 dress (47 "
     "unless eight of them are offensive linemen); hurt and holdout players take the inactive spots first "
     "and the rest are healthy scratches. An inactive player can't play at all that day: not on offense or "
     "defense, special teams, returns or in any package. The head coach picks them every week (starters, "
     "the kicker, punter and returners and package players always dress; he keeps enough at every spot, "
     "values special-teams play and dresses more of a group he rotates), or set your own list on the "
     "Depth Chart's Game Day tab. Inactives are listed in the box score."),
    ("Healthy scratch", "A player who is fit to play but is made inactive for a game because only 48 can "
     "dress: usually the fourth running back, sixth receiver or corner, or a backup lineman."),
    ("Emergency QB", "The emergency third quarterback: a quarterback on the 53 who is inactive but doesn't "
     "count against the 48, and can come in only once both active quarterbacks are out (hurt during the "
     "game). Head coaches name their third quarterback when they have one."),
    ("Knock", "A minor in-game injury that costs no games (bruised ribs, a quad contusion, back spasms). The "
     "trainers look at him for a few series and the staff decides whether he goes back in: usually in a "
     "close game or the playoffs, rarely in a blowout, a lost season or under a protective coach."),
    ("Protective coach", "How careful a head coach is with banged-up players: protective coaches sit "
     "questionable players, keep a player with a knock out and send in the backups sooner in a blowout's "
     "final minute; others play through pain. Shown in the coach's style."),
    ("Shut down", "A club out of the playoff race keeps a healthy veteran (28 or older) on injured reserve "
     "for the rest of the season instead of risking him. It also gives its young players more snaps."),
    ("Two slots", "A player can be listed at two slots (a receiver who also plays corner, a starter who returns "
     "kicks). He plays one spot per snap: when both of his slots are on the field together he plays the first "
     "(quarterback, line, running back, tight end, receiver; on defense line, linebacker, corner, safety) and "
     "the next man on the other list steps in. Every snap he plays costs energy."),
    ("Package slots", "Extra depth chart lists for one job inside a personnel group. Offense: Third-Down Back "
     "(passing downs and the two-minute drill), Power Back (short yardage and the goal line), Slot Receivers "
     "(the inside men in three- and four-receiver sets) and Jumbo Tight End (the third tight end). Defense: "
     "Pass-Rush Ends and Tackles (obvious passing downs), Sub Linebackers (who stays on in nickel and dime), "
     "Nickel and Dime Backs (the fifth and sixth defensive backs) and Third Safety (big nickel and quarter). "
     "A package player plays its base position, so his familiarity and size there count, and he is rated by "
     "that job's role formula (a third-down back as a Receiving Back, a nickel back as a Slot Corner). Slot "
     "receivers, nickel backs, the third safety and the jumbo tight end come on beside the starters: list your "
     "best receiver first at Slot Receivers and he moves inside. Left alone, each list adds the next best man "
     "(its starters are listed last), and the third-down and power backs only take over from a lead back who "
     "is worse at the job."),
    ("Blown assignments", "A player still learning a position sometimes busts: a missed block lets a rusher in "
     "free, a blown coverage leaves a receiver wide open, a wrong gap opens a running lane, a wrong route kills "
     "a pass. Unfamiliar players are also flagged more (false starts, holding, offside). Busts are counted in "
     "his stats."),
    ("CPU depth charts", "CPU staffs list players at their own positions and cover injuries from other "
     "positions on game day. Each week they also look for a player who would be overwhelmingly better "
     "somewhere else than the man starting there, and start him there (shown in the news). Stars get the "
     "benefit of the doubt, and adaptable head coaches try it sooner."),
    ("Two-way players", "A CPU club with a Pro Bowl level star (or a big name) who would also be a good starter "
     "at a quite different position, and much better there than the backup, lists him as that slot's first "
     "backup too: a receiver who takes handoffs, a linebacker at tight end, a corner at receiver. He plays one "
     "spot per snap and fatigue counts every snap. Moves between close positions (corner and safety, edge and "
     "linebacker) are left to game-day injury cover. Adaptable coaches try it sooner."),
    ("CPU position changes", "Each offseason a CPU staff may move up to two players for good: a safety to "
     "corner, a tackle inside to guard, a big receiver to tight end, a buried backup to where he projects "
     "better. They judge him on what he should be there once he has learned it against what they lose where "
     "he was, and won't move a player they would only start back at his old spot, or one they moved in the "
     "last two seasons. Adaptable, teaching coaches and risk-taking GMs make more moves. Each move is in the "
     "news with his reaction."),
    ("Player reactions to a move", "How a player takes a position change depends on who he is: adaptable "
     "players enjoy a new challenge, ambitious ones dislike a move to a position that is paid less, stars "
     "don't like being moved off their spot, and anyone likes a move that makes him a starter. Calm players "
     "take it in their stride. A player who spends real time away from his position each week also feels it "
     "a little: adaptable players don't mind, ambitious stars do."),
    ("Film study", "Before each game both staffs watch the opponent's recent games (the last four)."
     " They count how often it passes on each down and distance, which coverages it plays and how "
     "often it blitzes, and what offenses have done against it. Early in the season, with little film, they "
     "go on what they know of the coach's system. Better coordinators read the film more accurately."),
    ("Game plan", "Before each game the defensive coordinator scouts the opponent and adjusts: more pressure "
     "against a shaky quarterback, a spy against a runner, a safety rolled toward a star receiver, a loaded "
     "box against a run-first team. Good coordinators read it right; poor ones over- or under-react. Set your "
     "own choices on the Game Plan screen."),
    ("Offensive game plan", "The offensive coordinator plans for the defense too: he features the pass concepts "
     "that beat the coverages it plays most (Smash against Cover 2, crossers against man), takes more shots "
     "against single-high safeties and works underneath against two-high, calls more screens and quick throws "
     "against a blitzing team, leans on the run or the pass depending on which of its units is weaker, looks "
     "for the receiver with the best matchup against its corners and runs behind the stronger side of the "
     "line. Adaptable head coaches lean into the plan (game-plan coaches); stubborn ones mostly run their "
     "system. The Game Plan screen shows your coordinator's plan."),
    ("Reading tendencies", "A defense that has seen on film that an offense throws more than usual on, say, "
     "1st and 2nd down plays a lighter box there, and loads it where the offense likes to run. Sharp offensive "
     "staffs know what their own film shows and break their tendencies against defenses that read them."),
    ("Halftime adjustments", "At quarter breaks, and above all at halftime, both coordinators look at what is "
     "working — runs or passes, short or deep — and lean against it (defense) or into it (offense). The "
     "defense also updates its read of the offense's tendencies with what it has shown today."),
    ("Series adjustments", "Between series both staffs look at their call sheet: concepts, runs and coverages "
     "that have worked today get called a little more, ones that have been beaten a little less, and a "
     "defense whose blitzes keep getting burned rushes four more often. Sharper, more adaptable staffs adjust "
     "faster. Your Featured and Removed plays always stay in force."),
    ("Injury adjustments", "When a starter goes down both staffs re-plan: an offense that loses its quarterback "
     "leans on the run and plays safer, the defense re-scouts the backup, and an offense goes after a backup "
     "corner who has just come in."),
    ("Tempo against a tired front", "A sharp offensive staff that sees the defensive line tiring goes no-huddle "
     "more often, so the defense can't substitute fresh linemen."),
    ("No difficulty setting", "There is no difficulty to choose. Every league plays the same way: CPU "
     "clubs and yours work under the same rules, and nobody's players or staff get a "
     "hidden boost. How well a club scouts, game-plans, adjusts during games, manages the clock and decides "
     "4th downs comes only from the coaches it employs, and how well it judges players and trades comes only "
     "from its GM and scouting department. The challenge is the people you are up against, and the people "
     "you hire."),
    ("Your job security", "Your owner can always fire you. After each season he compares your record with the "
     "goal he set; his confidence rises when you meet it and falls when you don't. Fall low enough after two "
     "or more seasons (or very low after your first) and you are fired, and other clubs may then offer you "
     "a job. There is no setting to switch this off."),
]

PLAYBOOK_DESC = [
    ("Offensive systems", "Each coach runs a system: Air Raid, West Coast, Run and Shoot, Spread Option, "
     "Pistol, Pro Style, Air Coryell, Power Run, Zone Run, Wide Zone, Erhardt-Perkins, Veer and Shoot, "
     "Wing-T or Flexbone. Erhardt-Perkins calls one-word concepts (Stick, Dagger, Pivot, Jerk) from many "
     "formations and bunches, so its look changes from week to week; Veer and Shoot spreads receivers to the "
     "numbers, runs inside zone and RPOs, and takes vertical shots when the safeties come down. The system decides "
     "which formations, pass concepts, run schemes and kinds of motion get called most (see Tactics → "
     "Playbook). Wide Zone is the modern under-center outside zone offense: motion on almost every snap, "
     "bootlegs, play-action shots and the leak and banana routes off the run fakes."),
    ("Defensive systems", "4-3 Over, 3-4 Two Gap, Cover 3, Tampa 2, Press Man, Two-High Match, Zone Blitz, "
     "46 Blitz, Three-High, Wide 9 Attack and Sim Pressure. Wide 9 Attack is a one-gap 4-3 whose ends line up "
     "far outside and get upfield, with line stunts and single-high coverage behind them; Sim Pressure rushes "
     "four from unexpected places (Creeper, Amoeba, Double Mug) and rotates its coverage after the snap. A Three-High defense keeps a third safety on the field against most "
     "personnel: three deep shells and Cover 9 rotations to take away play-action and shots, a five-man "
     "Penny front to hold up against the run, and simulated pressures (Creeper, Amoeba) on third down."),
    ("Coordinators and their systems", "Every offensive and defensive coordinator teaches a system of his own, and it "
     "can differ from what the head coach would run. A head coach runs the side he knows best himself and usually "
     "leaves the other to his coordinator; a few leave both, or neither. When a new coordinator takes over a side he "
     "runs, the club changes to his system: right away in the offseason, or from the next season if you hire him during "
     "one. A coordinator who becomes a head coach somewhere takes his system along. The Staff screen shows who runs "
     "each side, and tells you what a new coordinator would change before you hire him."),
    ("Coaches changing systems", "Before a season a head coach may move his offense or defense to a new system, "
     "because it suits his players better, because he has been losing, or because his system is losing all over the "
     "league. Adaptable coaches do it more; most stay with what they know, and a change usually goes to a related "
     "system. On a side a coordinator runs, he does it by replacing the coordinator. At your club he asks you first, in the inbox."),
    ("Team identity", "What a club is on the field, named every season from how it really played against the rest of "
     "the league (Teams → a club → Identity). A club that keeps an identity for about three seasons becomes known "
     "for it, sooner if it wins. The name fades when the club stops playing that way, so it can move from club to "
     "club over the years. Owners lean toward a new coach who fits a style the club is known for, and away "
     "from the system of a coach who just failed."),
    ("Offensive identities", " ".join(f"{k}: {v[0]}" for k, v in identity.OFF_IDENTITIES.items())),
    ("Defensive identities", " ".join(f"{k}: {v[0]}" for k, v in identity.DEF_IDENTITIES.items())),
    ("Pre-snap motion", "A player moving before the snap. Jet motion (a receiver sprinting across the "
     "formation) sets up the jet sweep and makes the backside defenders respect it on other runs; orbit "
     "motion (a loop behind the quarterback) sets up screens and misdirection; across motion moves a tight "
     "end or receiver to the other side; a shift resets two or more players. Motion shows the quarterback "
     "man or zone (a defender following the man in motion means man), so his reads are cleaner, and a man in "
     "motion can't be jammed at the line. Disguised coverages (Cover 9, Cover 2 Invert) hide the answer, and "
     "a three-high shell adjusts with its safeties so motion tells it less. A little risk too: illegal motion "
     "and illegal shift flags, more often with careless players. The Pre-Snap Motion slider sets how often."),
    ("Pass concepts", "Each pass play is a set of routes built to beat certain coverages; Tactics → "
     "Playbook lists every one with its routes. Some newer ones: Spider 2 Y Banana (play-action, the tight "
     "end arcs out behind the linebackers while the fullback runs to the flat), Leak (play-action, a tight "
     "end slips across the field behind a defense flowing with the run), Scissors (post and corner from the "
     "same side), Hoss (hitches outside, seams inside: a quarters and Cover 3 beater), Jailbreak Screen (the "
     "receiver comes back inside behind released linemen) and Pop Pass (an RPO: the tight end pops up the "
     "seam off a jet sweep fake). Red-zone plays (Fade-Out, Stack Rub, Back-Shoulder) are called mostly inside "
     "the 20 and two-minute plays (Sideline Outs) mostly in a hurry-up. Others: Tare, Pivot and Jerk (quick "
     "man beaters), Sail and Bench (to the sideline), Divide and Double Post (split the deep safety), Dino "
     "(stick-nod), Wheel, Drift and PA Over off play-action, Now, Double and Shovel screens and the Now and Out "
     "RPOs."),
    ("Run schemes", "Inside and outside zone (the line steps together and the back picks a lane), duo "
     "(double teams with no pullers, best against a light two-high box), split zone (a tight end or fullback "
     "comes across to kick out the backside end), power and counter (gap runs with pulling linemen), pin and "
     "pull (block down, pull around to the edge), toss and crack toss (receivers block down on the linebacker "
     "and safety), trap, lead, draw, the jet sweep (needs jet motion) and designed quarterback runs (QB "
     "counter, QB power: the back becomes a blocker, an extra hat at the point of attack). Wildcat snaps the "
     "ball straight to a running back, who keeps it or hands to the jet man: one more blocker, no pass threat. "
     "Dart (the backside tackle pulls for the linebacker), wham (a tight end or fullback kicks out a defensive "
     "tackle left unblocked), insert zone (a fullback leads through the line on inside zone) and the QB draw "
     "(the quarterback shows pass, then runs up the middle; a third-and-long call)."),
    ("Personnel groups", "Two digits: running backs, then tight ends; the rest of the five skill players "
     "are receivers. 11 (one back, one tight end, three receivers) is the most common in the NFL; 12 adds a "
     "second tight end, 21 a fullback, 22 both, 10 is four receivers, 13 is three tight ends (heavy "
     "play-action and short yardage), 20 is two backs and three receivers (split backs and pony sets), and "
     "23 is the goal-line jumbo package. Heavy-personnel coaches use more tight ends and fullbacks; up-tempo "
     "teams stay in 11 and 10."),
    ("Defensive packages", "The defense sends on its personnel after seeing the offense's (never the play). "
     "Base (four linemen, three linebackers, four defensive backs; 3-4 teams play three and four) against two "
     "receivers; Nickel (a fifth defensive back for a linebacker) against three; Big Nickel (a third safety "
     "instead, to stay big against tight ends: two-high coordinators with a good third safety like it); Dime "
     "(six defensive backs, one linebacker) against four or more; Quarter (seven defensive backs) for Hail Marys; "
     "Goal Line (three tackles, two ends, three linebackers) at the goal line. No-huddle offenses keep the "
     "defense in whatever it had on the field."),
    ("Option football", "On zone read, inverted veer, midline, speed and triple option the quarterback reads an "
     "unblocked defender and gives, keeps or pitches. Smart quarterbacks make the right read more often; "
     "a wrong read is usually a short gain or a loss."),
    ("Coverages", "Cover 0/1 are man coverage with zero or one deep safety; Cover 2/Tampa 2/Cover 4/Cover 6 "
     "keep two safeties deep; Cover 3 plays three deep. Every coverage has routes that beat it — corner routes "
     "against Cover 2, seams and flats against Cover 3, crossers against man, hitches against quarters. "
     "Newer shells: Palms (quarters where the corner jumps the flat), Cover 8 (Cover 6 flipped), Cover 7 "
     "(man with two defenders bracketing the best receiver), Cover 2 Invert (shows Cover 2, the corners "
     "bail deep and the safeties take the flats), Cover 9 (shows two-high, spins to three deep at the snap) "
     "and Three-High (three safeties deep: kills shots and play-action, softer against the run). Cover 3 "
     "Cloud keeps the strongside corner down in the flat with a safety deep over him."),
    ("Disguise", "How much a coverage changes from what it showed before the snap. A disguised coverage makes "
     "the quarterback's pre-snap read noisier (less so for quarterbacks with high awareness and progression "
     "reads) and takes away much of what motion would have told him."),
    ("Pressures and line games", "Fire zones and blitzes send five or six; they get home faster but leave "
     "hot throws and screens open. A corner blitz brings a cornerback off the edge with a safety rotating to "
     "his man; an edge zone blitz brings a linebacker from wide with the end dropping into the flat. Stunts "
     "(TEX, ET, Twist, Pirate) and simulated pressures confuse a line without giving up coverage: Creeper "
     "(a linebacker rushes, a lineman drops), Amoeba (nobody in a stance on third down, so the protection has "
     "to guess, hardest on a young line) and Double Mug (both linebackers in the A gaps, the center has to "
     "get the protection right). Cross Dog: both linebackers walk up and cross through the A gaps, so the "
     "guards and center have to pass them off. Green dog: in man coverage, a linebacker whose running back stays in to "
     "block rushes the quarterback too."),
    ("Fronts", "Over/Under/Wide 9/Bear for four-man lines, Odd/Tite/Penny for three-man lines. Bear and Tite "
     "fronts clog inside runs but are softer on the edge; a Wide 9 rushes the passer but opens inside lanes; "
     "Penny puts five on the line with one linebacker behind them so a three-safety defense can stop the run. "
     "Eagle is a 4-3 with a 3-4 look (a linebacker on the line, strong inside); Okie is a 3-4 with the ends "
     "outside the tackles, a hard edge that leaves the guards free to climb."),
    ("Special teams", "Kickoffs (deep, directional, squib, pooch, onside), returns (middle, sideline wall, wedge, "
     "reverse, return to the field side, cross-block, throwback lateral), punts (spread, directional, rugby, "
     "pooch, coffin corner, a sky punt with extra hang time, a shield punt that covers better but is easier to "
     "block, and the rare third-down quick kick) and the receiving side's calls (return, wall, hold-up "
     "return that doubles both gunners, twin returners against directional punts, block, safe/fake-watch). "
     "Under the dynamic kickoff a corner kick pins the returner to the sideline but may go out of bounds. Better core special-teams players and "
     "coaches win the hidden yardage."),
    ("Fakes", "Fake punts: a direct snap to the up-back, a punter pass or a punter run. Fake field goals: "
     "the holder runs or throws. Two-point tries can start from a swinging gate (the line splits out wide). "
     "A fake works when the other team isn't expecting it: a safe call or a well-coached unit usually "
     "stops it. Feature or remove each one in Tactics → Playbook."),
    ("Dynamic kickoff", "A kickoff rule the competition committee may adopt when most kickoffs end in "
     "touchbacks. Both units line up five yards apart and nobody moves until the ball lands, so returns are "
     "more like a running play than a footrace. The kick must land between the goal line and the 20: short "
     "of it the receivers get the ball at their 40, into the end zone in the air is a touchback (to the 30, "
     "or the 35 if the committee later moves it to get more kicks returned). Onside kicks must be declared, "
     "so there are no surprise onsides."),
    ("Kneel-downs", "Victory formation: the quarterback takes the snap and goes down to run out the clock. "
     "Each kneel is a one-yard loss on his rushing line. A team kneels only when the kneels it has left "
     "in the series can really run the clock out, counting the other side's timeouts and the two-minute "
     "warning; it never kneels away a fourth down with time left. At the end of the first half a team deep "
     "in its own end kneels unless an aggressive staff thinks there is time to reach field-goal range."),
    ("Free kicks", "After a safety the team that gave it up punts from its own 20, and it can be returned. "
     "After a fair catch, the receiving team may try a fair catch kick: a field goal kicked from the spot "
     "with no rush, used at the end of a half."),
]

LINE_DESC = [
    ("Pass protection", "On every pass each rusher is matched against the blocker assigned to him: tackles take "
     "the edge rushers, guards the tackles, and spare linemen slide toward the most dangerous rusher (a double "
     "team). Tight ends and backs chip the edge or pick up blitzers. Power rushers test a blocker's strength, "
     "speed rushers his feet. The first rusher to win before the ball is out causes the pressure, and the "
     "blocker he beat is charged with it."),
    ("Pass-rush win rate", "How often a rusher beats his block, whether or not he reaches the quarterback "
     "in time. Around 20% is average; 30%+ is elite."),
    ("Pressures / sacks allowed", "Charged to the blocker who lost the rep. Unblocked rushers and coverage "
     "sacks are on nobody."),
    ("Run blocking", "Blockers at the point of attack are paired with the defenders there. Win your block and "
     "the runner has room (yards before contact); lose it and the defender wins the rep. A dominant win is a pancake."),
    ("YBC / YAC (rushing)", "Yards before contact, created by the blocking, and yards after contact, created "
     "by the runner."),
    ("Game grade (0-100)", "How well a player did his job on the snaps he played, compared with an average player "
     "at his position: blocks won and lost, pressures, coverage reps, tackles and misses, catches over expectation, "
     "EPA as a passer and so on. 90+ elite, 80-89 high quality, 70-79 above average, 60-69 average, under 50 poor. "
     "Season grades are snap-weighted. Grades feed the All-Pro team and awards."),
]

COACHING_DESC = [
    ("4th down and 2-point decisions", "Coaches compare win probability for going for it, punting and kicking "
     "(and for one or two points after a touchdown), then lean on their own temperament: aggressive coaches go "
     "for it on closer calls, cautious ones kick unless the numbers are clear. If going for it keeps working "
     "around the league, coaches get bolder over the years. Before a two-point try the staff weighs its "
     "offense against that defense rather than a league-average chance."),
    ("Two-minute and four-minute offense", "Trailing late, offenses hurry, get out of bounds, use timeouts "
     "when the clock is running and spike the ball when they have none left. Leading late, they run, stay in "
     "bounds and take the play clock down. Poor game managers lose seconds and waste timeouts."),
    ("Situational tendencies", "Each offensive coordinator has his own habits: early-down passing, short-yardage "
     "and red-zone calls, shot plays on 1st down, screens and draws on 3rd & long. The Game Plan screen compares "
     "your opponent's habits with the league."),
    ("Quarterback progressions", "The quarterback works his reads in order. Better processors see the "
     "coverage more clearly and get through more reads; gunslingers throw into tighter windows, careful "
     "quarterbacks take the checkdown or throw it away. Every extra read gives the pass rush more time. "
     "Against a blitz, a sharp quarterback spots it and throws hot."),
    ("Time to throw / tight window %", "Average seconds from snap to throw, and the share of throws into "
     "tight coverage (the receiver was not open)."),
]


def front_office_desc():
    """Owners, GMs, plans and coach styles (built from front_office.py so it never goes stale)."""
    import front_office as fo
    out = [("Front offices", "Every CPU club has an owner, a general manager and a head coach. The owner sets the "
            "budget and decides how long to wait; the GM has a personality and a plan for the season that drive "
            "his trades, draft board, free agency and re-signings; the coach decides who plays. See Teams → "
            "Front Offices, or the Front Office tab when you open a club."),
           ("Plans", "Each offseason, and again two weeks before the trade deadline, a GM chooses a plan from "
            "where his roster ranks, how old its core is, its quarterback, the cap and his owner's mood. Plans "
            "stick for a season or two, so a rebuild isn't abandoned after one good month. Buyers (All-In, "
            "Contend, Last Dance, Playoff Push) trade picks for veterans; sellers (Rebuild, Tank, Retool, Youth "
            "Movement, Cap Reset) do the opposite.")]
    for k, v in fo.PLANS.items():
        out.append((f"Plan: {k}", v["desc"]))
    for k, (desc, _, _) in fo.GM_ARCHETYPES.items():
        out.append((f"GM: {k}", desc))
    for k, (lo, hi, desc) in fo.TRAIT_INFO.items():
        out.append((f"GM trait: {lo} / {hi}", desc))
    out.append(("GM judgement", "Separate from his style: how accurately he sizes up players. Sharp evaluators "
                "rarely misjudge anyone; erratic ones overrate and underrate players in ways that stick for a "
                "season."))
    out.append(("Draft record and learning", "Four years after each draft, a GM's picks are compared with the "
                "players taken in the same round. He trusts positions where he has hit and is warier where he "
                "has missed. GMs also drift toward the ideas of the latest champion, and owners tend to replace "
                "a fired GM with someone unlike him, so front-office fashions come and go."))
    out.append(("Priorities", "What a CPU front office is working on this year, two or three per club. Each "
                "club scores every candidate from its own situation: how each position group ranks in the "
                "league and how old its starters are, what its GM values (an analytics GM won't chase a running "
                "back, a trenches GM wants linemen), what its head coach's system needs (a passing system wants "
                "receivers, a 3-4 wants edge rushers), and its plan, owner, cap sheet and quarterback. Only clubs "
                "without a real answer at quarterback go looking for a franchise QB. Priorities move the club's "
                "draft board, free-agent list and trade targets, and change during the season as the roster does."))
    for k, v in fo.FOCUS_EFFECTS.items():
        out.append((f"Priority: {k}", v))
    out.append(("Trade value", "How much a club values a player in a trade, on the same scale as draft picks. It "
                "grows much faster than his rating: an average starter is worth about a third-round pick, a Pro "
                "Bowl player a high first and an elite one two firsts or more, with quarterbacks worth most. "
                "Young players add what their scouts think they can become, players past their position's "
                "prime lose value each year, and a cheap contract adds value while an expensive one takes it "
                "away."))
    out.append(("What a deal adds to the roster", "A club judges a package by what it does to its own roster. "
                "A player who would start is worth his full value, a rotation player or a prospect less, and a "
                "deep backup little. Each extra piece in a package counts for less than the one before, so "
                "several good players rarely buy a star. A club trying to win now also charges for the hole a "
                "deal leaves in this season's lineup, above all at quarterback."))
    out.append(("Scouting fog", "CPU clubs see current ratings like you do, but not potential: for other clubs' "
                "young players they have their scouts' range, read through their own scouting department, "
                "and a lean of their own inside it. They know their own players."))
    out.append(("Re-signing and extensions", "At the end of the re-signing window a CPU club works out next "
                "season's money (the deals that are ending don't count), keeps back enough for its draft picks "
                "and minimum bodies, and re-signs its players in order of how much they matter to it. It will "
                "stretch to the hard cap for a star or a cheap starter. An ambitious player on an unattractive "
                "club may turn it down and test the market. Young core players in the last year of a deal are "
                "often extended early, before a big season raises their price."))
    out.append(("Hot seat", "A GM whose last three seasons fall short of his owner's bar is on the hot seat. He "
                "trades future picks for help now and won't start a rebuild that could cost him his job."))
    out.append(("Training focus (CPU)", "Before camp every CPU staff picks a training focus for each player: young "
                "players work on the most important part of their game where they are weakest, veterans past "
                "their prime on their body to keep their speed. Good teaching staffs get it right more often. "
                "Young players with real upside get the extra playing time on a rebuilding club."))
    for k, v in fo.OWNER_TYPES.items():
        out.append((f"Owner: {k}", v))
    for k, v in fo.POWER_TYPES.items():
        out.append((f"Power structure: {k}", v))
    out.append(("Coach styles", "A head coach's style comes from his strongest quality (Offensive or Defensive "
                "Mastermind, Teacher and Developer, Players' Coach, Game-Day Tactician, Adaptable Problem-Solver, "
                "Disciplinarian), plus his 4th-down temperament, whether he plays young players or trusts "
                "veterans, his rotation style (rides his starters, rotates his defensive line, rotates his backs "
                "and receivers, rotates heavily), whether he protects banged-up players or plays through pain, "
                "whether he goes by the tape or is patient with his starters (see Benching on tape), and whether "
                "he plays his stars or the best man whatever his name. "
                "Coaches who trust youth give young players the edge on close depth-chart calls and early-down "
                "reps behind the starters; rebuilding clubs, and clubs out of the playoff race, play the kids "
                "even more."))
    return out


# ── Table columns (shown when hovering over a column header) ─────────────────

COLUMN_DESC = {
    "Offense Identity": "What the offense was that season, judged by how it played against the rest of the league. "
                        "Balanced means nothing stood out.",
    "Defense Identity": "What the defense was that season, judged by how it played against the rest of the league. "
                        "Balanced means nothing stood out.",
    "System": "The offense or defense a coordinator teaches. Your team plays it when your head coach leaves that side "
              "to him.",
    "Systems": "The offensive and defensive systems the club played that season.",
    # Players and contracts
    "OVR": "Overall: how good he is right now at his position, 1-99. 77 is an average starter, 84+ Pro Bowl, "
           "90+ elite. For a club, its rating from its starters this season (74 = the league's average club).",
    "OFF": "Offense rating: a club's starters on offense, quarterback included (74 = the league's average offense).",
    "DEF": "Defense rating: a club's starters on defense (74 = the league's average defense).",
    "POT": "Potential: how good he could become if his development goes well (the highest your scouts think he can reach). A 99 gets a rainbow badge.",
    "Speed": "Development speed: how quickly he turns potential into ability (Slow, Steady, Quick, Rapid), as your "
             "staff read it. A guess for prospects and other clubs' players; a dash once his growing years are over.",
    "Trend": "Which way his rating has gone over the last year or two (hover a cell for points a year). Stalled "
             "means he still has room but isn't growing into it.",
    "OVR est": "Your scouts' estimate of his overall rating. More scouting narrows the error.",
    "POT est": "The highest your scouts think he can reach. The less you have scouted him, the more generous it is.",
    "Overall": "Overall rating. For players 1-99 (77 = average starter); for coaches, staff and scouts, "
               "their all-round ability.",
    "Proj": "Where your scouts project him to be drafted.",
    "Scouted": "How thoroughly your scouts have seen him. Better-scouted prospects have more accurate estimates.",
    "Dev": "Development: how well this coach helps players improve.",
    "Form": "Recent form: how well he has played in the last few games compared with his ability.",
    "Morale": "Happiness, 1-100. Low morale hurts performance and makes contract talks harder.",
    "Rep": "Reputation around the league, 0-100. Famous players cost more, draw more interest and get a slight "
           "edge in close playing-time calls.",
    "Hype": "How famous he is before he plays a down: draft-board talk, and national fame for a College Player of "
            "the Year or an All-American. Fame from college fades if he does not play well.",
    "Personality": "How the staff read his character: work ethic, temperament and ambition. For a prospect it is only what "
                   "they have heard; a visit brings it closer to the truth.",
    "Character": "Your staff's verdict on what a prospect is like: Model pro, High character, No concerns, Questions or Red "
                 "flag. Before a visit it rests on what his school says and leans toward ordinary. A star means he was in "
                 "trouble in college. They can be wrong.",
    "Medical": "Your doctors' grade from the combine: Cleared, Minor concern, Major concern or Failed. Only a long injury in "
               "college raises a doubt. They look again on a visit, and other clubs' doctors may disagree.",
    "Scouts": "Whether your scouts agree on how good he can be: Agree, Mixed (5 to 9 rating points between the highest and the "
              "lowest) or Split (10 or more). Hover for each man's number.",
    "Visit": "Whether you brought him in before the draft.",
    "Arguments": "Won and lost: when your scouts were split on a prospect, who turned out right three seasons later, the one "
                 "highest on him or the one lowest.",
    "Archetype": "The kind of player he is at his position (for example Power Back or Slot Receiver).",
    "Arch": "The kind of player he is at his position (for example Power Back or Slot Receiver).",
    "Role": "His best role at his position and his rating in it.",
    "Best Role": "His best role at his position and his rating in it.",
    "Salary": "This season's cap hit.",
    "Yrs": "Seasons left on his contract.",
    "Market": "What he would command on the open market each season.",
    "Market Value": "What he would command on the open market each season.",
    "Value / Cost": "Market value divided by salary. Above 1.0x he is a bargain; below 0.8x he is overpaid.",
    "Asking": "What he is asking for per season. On waivers: the contract you would take over. On another club's practice "
              "squad: what he costs on your active roster.",
    "Rivals": "How many other clubs have an offer in this round, and about what the best one pays a year.",
    "Your Offer": "What you have offered him a year. He decides when the round ends. Outbid means a rival has gone higher "
                  "and his agent has called: raise it before the round ends or he signs there.",
    "Signed With": "The club he signed with.",
    "Deal": "Years and pay a season.",
    "Rights": "Free, or the club that holds the rights to a restricted player. It may match your offer sheet and keep "
              "him; if it doesn't, you give up your next draft pick in the round shown.",
    "Interest": "How keen he is on your club (Keen, Open or Reluctant): whether you contend, whether he "
                "would start, your coach's reputation and your fan support.",
    "Cap Space": "The salary cap plus the room rolled over from last season, minus payroll (including dead money).",
    "Payroll": "Total cap hits this season, including dead money from released players.",
    "Age": "Age in years.",
    "40yd": "40-yard dash time at the combine (seconds; lower is faster).",
    "Bench": "Bench press reps of 225 lb at the combine.",
    "Vert": "Vertical jump at the combine (inches).",
    "Stamina": "How long he can play at full effort before he needs a rest.",
    "Slot OVR": "His rating at this depth chart slot today: the position's formula on his attributes, adjusted for "
                "his size and how well he knows the position. At his own position it is his OVR.",
    "Slot POT": "What he could become at this slot once he has learned it (the highest your scouts think he can reach).",
    "Fit": "Natural at his own position. Elsewhere (and at a position he is converting to), how well he knows "
           "the position (familiarity 0-100) and whether he is light or heavy for it.",
    "Sch OVR": "Scheme overall: his rating in his club's system. Every system leans on some jobs at a position "
               "more than others (a power-run offense wants backs who break tackles, an Air Raid wants backs who "
               "catch), so the same player rates higher where his game fits and lower where it doesn't, often "
               "by up to 6 points either way and rarely by more than 10. It moves when he changes clubs or his "
               "club changes coach. Part of it shows on the field: a good fit plays a little better in the skills "
               "his system leans on, a poor fit a little worse. CPU coaches also lean on it for the depth chart "
               "and front offices for trades, signings and the draft.",
    "Your Sch": "His scheme overall in your club's system: what he would rate for you (see Sch OVR).",
    "Lock": "Locked players keep their place when the depth chart is auto sorted.",
    "Busts": "Blown assignments: missed blocks, blown coverages and wrong routes by a player learning a position.",
    # Games and standings
    "GP": "Games played.",
    "GS": "Games started.",
    "W": "Wins.", "L": "Losses.", "T": "Ties.",
    "Pct": "Percentage: winning % in standings (ties count half), completion % for passers, made % for kickers.",
    "PF": "Points for.", "PA": "Points against.",
    "Diff": "Point differential: points for minus points against.",
    "Strk": "Current winning or losing streak.",
    "Rivalry": "What is between the two clubs: Bitter rivals, Heated rivals, Rivals, Some history, or just division opponents.",
    "Heat": "How fierce the rivalry is, 0-100. Close games, games between good clubs, races for the division and above all "
            "playoff meetings raise it; it cools in the offseason.",
    "Series": "This club's wins and losses (and ties) against the other since the league's records began.",
    "Playoff Series": "Wins and losses against the other club in the playoffs.",
    "Last Meeting": "Who won the last game between them, and when.",
    "Streak": "Games in a row won or lost against this club.",
    "Referee": "The referee who leads the officiating crew.",
    "Yrs Ref": "Seasons he has led a crew.",
    "Crew G": "Regular-season games in this record (the last three seasons).",
    "Flags/G": "Accepted penalties a game on both teams together.",
    "Hold/G": "Offensive holding calls a game, both teams.",
    "Cover/G": "Pass interference (offense and defense), defensive holding and illegal contact calls a game, both teams.",
    "Rough/G": "Roughing the passer, unnecessary roughness and face mask calls a game, both teams.",
    "Snap/G": "False starts, offside, delays and illegal motion a game, both teams.",
    "This Week": "The game the crew works this week.",
    "Known For": "What the record says it calls more or less than other crews. A short record can mislead.",
    "Div": "Division. In the standings, the record against division opponents.",
    "Conf": "Conference. In the standings, the record against conference opponents.",
    "Home": "Record at home.", "Away": "Record on the road.",
    "Pts/G": "Points per game.", "Yds/G": "Yards per game.",
    "Pass/G": "Passing yards per game.", "Rush/G": "Rushing yards per game.",
    "Y/Play": "Yards per play.",
    "TO": "Turnovers: interceptions thrown plus fumbles lost.",
    "Pen Yds": "Penalty yards.",
    "Plays": "Offensive plays run.",
    "Pass %": "Share of plays that were dropbacks (passes, sacks and scrambles).",
    "3rd %": "Third-down conversion rate.",
    "20+": "Plays that gained 20 yards or more.",
    "Win %": "Winning percentage. For pass rushers, pass-rush win rate: how often he beat his block "
             "(about 20% is average, 30%+ elite).",
    # Snaps
    "Snaps": "Plays he was on the field for.",
    "Snap %": "Share of his side of the ball's snaps he played, measured against the team's busiest "
              "player on that side (usually an offensive lineman or a safety, who play every snap).",
    "Off Snaps": "Offensive snaps played.", "Def Snaps": "Defensive snaps played.",
    # Passing
    "Cmp": "Completions.", "Att": "Attempts.", "Pass Att": "Pass attempts.",
    "Cmp%": "Completion percentage.", "Comp %": "Completion percentage.",
    "Yds": "Yards.", "Pass Yds": "Passing yards.", "Yards": "Yards.",
    "TD": "Touchdowns.", "Pass TD": "Passing touchdowns.",
    "Int": "Interceptions.", "INT %": "Interceptions per pass attempt.",
    "Rate": "Passer rating (the NFL formula, 0-158.3).",
    "Rating": "Passer rating (0-158.3). For a defender, the rating on throws at the receiver he covered.",
    "Y/A": "Yards per pass attempt.", "Lng": "Longest play.", "Pass Lng": "Longest completion.",
    "Sck": "Times sacked.", "Sack %": "Share of dropbacks that ended in a sack.",
    "Dropbacks": "Pass attempts plus sacks plus scrambles: every time the quarterback dropped back to pass.",
    "aDOT": "Average depth of target: how far past the line of scrimmage his passes (or targets) travel.",
    "CAY/Cmp": "Completed air yards per completion: how far the ball travelled in the air on catches.",
    "Pressured": "Dropbacks where the rush got home before the throw.",
    "Pressure %": "Share of dropbacks where he was pressured.",
    "Time to Throw": "Average seconds from snap to throw.",
    "Checkdown %": "Share of throws to the checkdown (short safety-valve) option.",
    "Tight Window %": "Share of throws into tight coverage, where the receiver was not open.",
    "Throwaways": "Passes thrown away to avoid a sack.",
    "Hot Reads": "Times he spotted a blitz before the snap and set a hot route to beat it.",
    # Rushing
    "Rush Att": "Rushing attempts.", "Rush Yds": "Rushing yards.",
    "Rushes": "Rushing attempts. For pass rushers, the number of pass-rush reps.",
    "Rush Avg": "Yards per carry.", "Rush TD": "Rushing touchdowns.", "Rush Lng": "Longest run.",
    "Y/C": "Yards per carry.",
    "YBC/Att": "Yards before contact per carry: room created by the blocking.",
    "YAC/Att": "Yards after contact per carry: what the runner created himself.",
    "Fum": "Fumbles.",
    # Receiving
    "Rec": "Receptions.", "Tgt": "Targets: passes thrown his way.",
    "Tgt Share": "Share of the team's targets that went to him.",
    "Catch%": "Receptions per target.", "Drop": "Dropped passes.",
    "Y/Tgt": "Yards per target.", "YAC": "Yards after the catch.", "YAC/Rec": "Yards after the catch per reception.",
    "1st Dn": "Plays that gained a first down or a touchdown.",
    # EPA
    "EPA": "Expected points added: how much his plays changed his team's expected points (see Glossary).",
    "Total EPA": "Expected points added over the season.",
    "EPA / play": "Average expected points added per play. Around 0 is average.",
    "EPA/Att": "Expected points added per attempt.", "EPA/DB": "Expected points added per dropback.",
    "EPA/Tgt": "Expected points added per target.", "Pass EPA/DB": "Passing EPA per dropback.",
    "Off EPA/Play": "Offensive EPA per play (higher is better).",
    "Def EPA/Play": "EPA allowed per play by the defense (lower is better).",
    "Net EPA/Play": "Offensive EPA per play minus defensive EPA per play.",
    "Success": "Share of plays with positive EPA. Good offenses are above 50%.",
    "Off Success": "Offensive success rate (share of plays with positive EPA).",
    "Def Success": "Success rate allowed by the defense (lower is better).",
    # Line play
    "Pass Pro": "Pass-blocking reps.",
    "Press. Allowed": "Pressures charged to this blocker.",
    "Pressure% Allowed": "Share of his pass-blocking reps that he lost for a pressure.",
    "Hits Allowed": "Quarterback hits charged to this blocker.", "Sacks Allowed": "Sacks charged to this blocker.",
    "Run Blocks": "Run-blocking reps at the point of attack.",
    "Run Win %": "Share of run-blocking reps he won.",
    "Pancakes": "Dominant run-block wins that put the defender on the ground.",
    "Pressures": "Times he pressured the quarterback (sacks, hits and hurries).",
    "Pressure% Made": "Share of his pass-rush reps that produced a pressure.",
    "Double-teamed": "Share of his pass-rush reps where two blockers took him.",
    "Run Stop Win %": "Share of run-defense reps where he beat his blocker.",
    "QB Hits": "Hits on the quarterback as he threw.", "QBH": "Hits on the quarterback as he threw.",
    # Defense
    "Tkl": "Total tackles.", "Solo": "Solo tackles.", "Ast": "Assisted tackles.",
    "TFL": "Tackles for loss.", "Sacks": "Sacks.", "FF": "Forced fumbles.", "FR": "Fumble recoveries.",
    "PD": "Passes defended: passes broken up, batted down at the line or intercepted.",
    "Stops": "Tackles that ended a play as a failure for the offense (negative EPA).",
    "Missed": "Missed tackles (charged when a whiff let the play go for a big gain).",
    "Miss %": "Missed tackles as a share of tackle attempts (tackles plus misses).",
    "ST Tkl": "Special-teams tackles.",
    # Kicking and returns
    "FGM": "Field goals made.", "FGA": "Field goals attempted.", "FG %": "Field goal percentage.",
    "0-39": "Field goals made / attempted from under 40 yards.",
    "40-49": "Field goals made / attempted from 40-49 yards.",
    "50+": "Field goals made / attempted from 50+ yards.",
    "XPM": "Extra points made.", "XPA": "Extra points attempted.",
    "Punts": "Punts.", "Avg": "Average yards per carry, catch, punt or return.",
    "In20": "Punts downed inside the opponent's 20.", "TB": "Touchbacks.",
    "KR": "Kickoff returns.", "KR Yds": "Kickoff return yards.", "KR TD": "Kickoff return touchdowns.",
    "PR": "Punt returns.", "PR Yds": "Punt return yards.", "PR TD": "Punt return touchdowns.",
    # Grades, staff and front offices
    "Grade": "Game grade, 0-100: how well he did his job compared with an average player at his position. "
             "90+ elite, 70-79 above average, 60-69 average, under 50 poor.",
    "Teaching": "How well this coach develops players.",
    "Motivation": "How well this coach keeps players' morale and effort up.",
    "Judge Ability": "How accurately this scout or coach rates a player's current ability.",
    "Judge Potential": "How accurately this scout or coach projects a player's potential.",
    "Plan": "The club's plan for this season (All-In, Contend, Rebuild, Tank and so on).",
    "GM Style": "The general manager's personality, which shapes his trades, drafts and signings.",
    "Owner patience": "How long the owner gives the front office before firing people.",
    "Confidence": "The owner's confidence in the general manager, 0-100%.",
    "QB pipe": "Talent pipeline: how strong the incoming generation of quarterbacks is in this league.",
    "RB pipe": "Talent pipeline: how strong the incoming generation of running backs is in this league.",
    "WR pipe": "Talent pipeline: how strong the incoming generation of receivers is in this league.",
    "DB pipe": "Talent pipeline: how strong the incoming generation of defensive backs is in this league.",
    "Priorities": "The positions the front office most wants to add this year.",
    "GM Traits": "Quirks in how the general manager works, such as loving draft picks or chasing veterans.",
    "GM Record": "The general manager's regular-season record since he took the job.",
    "Owner": "What kind of owner runs the club: how much he spends, meddles and expects.",
    "Power": "Who controls the roster: the general manager (GM-led), the head coach (Coach-led) or the "
             "owner himself (Owner-run).",
    "Coach Seat": "The head coach's job security in his owner's eyes, from Secure to On the brink.",
    "Buy-in": "How much the players believe in their head coach, from Fully behind him to Lost the room.",
    "Coach & GM": "How well the head coach and the general manager work together, from Close partners to At war.",
    "Coach Style": "How the head coach uses his roster on game day: who he trusts, how much he rotates and "
                   "whether he leans on veterans or plays the kids.",
    "Goal": "What the owner expected from the season.",
    "Met": "Whether the club met the owner's goal.",
    "Tactics": "How well this coach game-plans and calls the game.",
    "Offense": "The head coach's offensive system (for a coach, his skill running an offense).",
    "Defense": "The head coach's defensive front and coverage system (for a coach, his skill running a defense).",
    "Scheme": "The coach's offensive and defensive systems.",
    "Coach Scheme": "The head coach's offensive and defensive systems.",
    "Head Coach": "The club's head coach.",
    "General Manager": "The club's general manager, who makes the roster moves on a CPU club.",
    "Titles": "Championships won.",
    "Era": "What the league's play looked like that season, named from how it played (pass-happy, "
           "run-heavy, defensive and so on). Eras come from what happens in the league, never from a setting.",
    "Top scheme": "The offensive system the most head coaches ran that season.",
    "MVP": "Most Valuable Player.", "OPOY": "Offensive Player of the Year.",
    "DPOY": "Defensive Player of the Year.", "OROY": "Offensive Rookie of the Year.",
    "DROY": "Defensive Rookie of the Year.", "Comeback": "Comeback Player of the Year.",
    "Champion": "The club that won the championship game.", "Runner-up": "The club that lost the championship game.",
    "Best Record": "The club with the best regular-season record.",
    "Inducted": "The year he entered the Hall of Fame.",
    "Seasons": "Seasons played.",
    "Awards": "Major awards won.",
    "Rank": "Your scouts' ranking of the prospect on your draft board.",
    "Rd": "Draft round.", "Pick": "Overall draft pick.",
    "Region": "The scouting region his college is in. Scouts assigned there see him more often.",
    "Pos": "Position: QB quarterback, RB running back, FB fullback, WR wide receiver, TE tight end, OT offensive "
           "tackle, IOL interior offensive line (guard or center), DT defensive tackle, EDGE edge rusher, "
           "LB linebacker, CB cornerback, S safety, K kicker, P punter.",
    "#": "Jersey number.",
    "Status": "His roster status: injured, on injured reserve, on the practice squad, holding out, "
              "questionable for the next game, or playing on a tag or tender.",
    "Cut now": "What releasing him today would save against this season's cap, and the dead money left behind.",
    "Line": "His stat line in the game.",
    "Opp": "Opponent.", "Wk": "Week.",
    "Qtr": "Quarter.", "Clock": "Game clock: time left in the quarter.",
    "Situation": "Down, distance and where the ball was when the play started.",
    "Start": "Where the drive started.",
    "Coach likes": "Whether your head coach favours, likes or avoids this call when he runs the game.",
    "Your call": "Your instruction for this call: Featured (called more often), Normal, or Removed (never called).",
    "Call": "A play call or concept from your playbook.",
    "They offer": "What the other club is offering in the trade.",
    "Season / Yrs": "The season the record was set, or the span of seasons for a career record.",
    "Team / Status": "His club when he set the record, or whether he is still active.",
}

# Position abbreviations, for headers of position-by-position tables
for _abbr, _name in (("QB", "Quarterback"), ("RB", "Running back"), ("FB", "Fullback"), ("WR", "Wide receiver"),
                     ("TE", "Tight end"), ("OT", "Offensive tackle"), ("IOL", "Interior offensive line: guard "
                     "or center"), ("DT", "Defensive tackle"), ("EDGE", "Edge rusher: defensive end or outside "
                     "linebacker who rushes the passer"), ("LB", "Linebacker"), ("CB", "Cornerback"),
                     ("S", "Safety"), ("K", "Kicker"), ("P", "Punter"), ("KR", "Kick returner"),
                     ("PR", "Punt returner")):
    COLUMN_DESC.setdefault(_abbr, _name + ".")

# What a column means inside one stat group (player stat tables), where the bare label is ambiguous.
# Labels shared by several groups ("Yds", "TD", "Avg"...) read as that group's stat.
GROUP_COLUMN_DESC = {
    "Passing": {"Att": "Pass attempts.", "Yds": "Passing yards.", "TD": "Passing touchdowns.",
                "Lng": "Longest completion.", "Pct": "Completion percentage."},
    "Rushing": {"Att": "Rushing attempts.", "Yds": "Rushing yards.", "Avg": "Yards per carry.",
                "TD": "Rushing touchdowns.", "Lng": "Longest run.", "20+": "Runs of 20 yards or more."},
    "AdvRush": {"Att": "Rushing attempts.", "Yds": "Rushing yards.", "Avg": "Yards per carry.",
                "20+": "Runs of 20 yards or more."},
    "Receiving": {"Yds": "Receiving yards.", "Avg": "Yards per reception.", "TD": "Receiving touchdowns.",
                  "Lng": "Longest reception."},
    "Defense": {"TD": "Defensive touchdowns (interception and fumble returns).", "Sck": "Sacks."},
    "Coverage": {"Tgt": "Targets allowed: throws at the receiver he was covering.",
                 "Cmp": "Completions allowed.", "Cmp%": "Completion percentage allowed.",
                 "Yds": "Yards allowed in coverage.", "Y/Tgt": "Yards allowed per target.",
                 "TD": "Touchdowns allowed in coverage.",
                 "Rating": "Passer rating on throws at the receiver he covered (lower is better)."},
    "Kicking": {"Pct": "Field goal percentage.", "Lng": "Longest field goal made."},
    "Punting": {"Yds": "Punting yards.", "Avg": "Gross yards per punt.", "Lng": "Longest punt."},
    "Grades": {"Rating": "What his game grade means: Elite 90+, High quality 80+, Above average 70+, "
                         "Average 60+, Below average 50+, Poor under 50.",
               "Snaps": "Offensive plus defensive snaps graded."},
    "Blocking": {"Pressure %": "Share of his pass-blocking reps that he lost for a pressure (lower is better)."},
}

# Short prefix for a stat group when its columns sit side by side (career tables)
GROUP_PREFIX = {"Passing": "Pass", "Rushing": "Rush", "AdvRush": "Rush", "Receiving": "Rec", "Defense": "Def",
                "Coverage": "Cov", "Kicking": "FG", "Punting": "Punt"}


def group_label(group, col):
    """A stat group's column label when several groups share one table: "Rec Yds", "Cov TD"..."""
    if group in GROUP_PREFIX and col in GROUP_COLUMN_DESC.get(group, {}) and \
            col in ("Att", "Yds", "TD", "Lng", "Avg", "Pct", "Rating", "Cmp", "Cmp%", "Tgt", "Y/Tgt"):
        return f"{GROUP_PREFIX[group]} {col}"
    return col


def group_tips(group, prefixed=False):
    """{label: hover text} for a stat group's ambiguous columns, labelled bare or as group_label gives them."""
    return {(group_label(group, col) if prefixed else col): tip
            for col, tip in GROUP_COLUMN_DESC.get(group, {}).items()}


def column_tip(label, group=None):
    """Hover text for a table column header, or '' if there is none. With a stat group,
    that group's meaning of an ambiguous label wins ("Yds" in Coverage is yards allowed)."""
    if group and label in GROUP_COLUMN_DESC.get(group, {}):
        return GROUP_COLUMN_DESC[group][label]
    if label in COLUMN_DESC:
        return COLUMN_DESC[label]
    for g, pre in GROUP_PREFIX.items():
        if label.startswith(pre + " ") and label[len(pre) + 1:] in GROUP_COLUMN_DESC.get(g, {}):
            return GROUP_COLUMN_DESC[g][label[len(pre) + 1:]]
    from ratings import ATTRIBUTES
    hits = [(name, ATTRIBUTE_DESC.get(k, "")) for k, (name, abbr, _g) in ATTRIBUTES.items() if abbr == label]
    return "  /  ".join(f"{name}: {desc}" for name, desc in hits)


# ── Settings (shown under each setting's name) ────────────────────────────────

SETTING_DESC = {
    # Display
    "theme": "Dark is easier on the eyes; light suits a bright room.",
    "accent": "The highlight color of buttons, tabs and your club's name in tables.",
    "color_vision": "Color blind swaps the blue-to-red colors of ratings, results and warnings for blue, yellow and "
        "orange, which stay different for people who can't tell red from green.",
    "font_size": "Size of the text everywhere. Tables and headings grow and shrink with it.",
    "table_density": "Height of table rows. Compact fits more players on screen, comfortable is easier to read.",
    "show_ca_number": "On shows 1-99. Off shows tier names instead (Elite, Pro Bowl, Starter, Rotation, Backup, Fringe) in "
        "tables and on player pages. The formation view keeps its numbers.",
    "show_pa_number": "How good your scouts think a player can become. Off hides it everywhere, so you judge players on "
        "what they do now.",
    "show_archetype": "The kind of player he is (Power Back, Slot Receiver...), on player pages, cards and tables.",
    "show_hidden_stats": "Shows exact traits such as work rate and big-game temperament on player pages. A real club only gets "
        "hints of them from its staff.",
    "color_attributes": "Colors skills like every rating: 90 and up blue, 84-89 aqua, 76-83 green, 65-75 lime, 64 and below "
        "red. Off leaves them plain.",
    "highlight_player_team": "Shows your club and your players in the accent color in standings, stats and club lists.",
    "show_faces": "Small player and coach faces beside names. Off gives plainer tables that open a little faster.",
    "window_mode": "How the game opens. F11 also switches full screen on and off.",
    "start_screen": "The screen you see first when you open a career.",
    # Match Engine
    "home_field_advantage": "Whether playing at home helps at all. Off makes every stadium neutral: no crowd edge, no "
        "travel cost (rest after a bye still counts).",
    "home_field_strength": "Crowd noise, travel and familiarity. 1 is about the NFL's real edge, about two "
        "points in an average stadium (more in a loud one, less in a quiet one); 0 removes it, 2 doubles it.",
    "scheme_fit_strength": "How much a player's fit with his club's system (his scheme overall against his overall) "
        "changes how he plays: a man who suits the system is called into the plays he does best, and is better in the "
        "skills those plays need. 1 gives up to about a third of the gap his scheme overall shows; 0 makes fit only the staff's opinion.",
    "game_randomness": "How far players and units stray from their usual level on the day. Higher means more upsets, lower "
        "lets the stronger roster win more often.",
    "momentum": "How much big plays and scores lift one sideline and rattle the other for the next few plays. 0 turns "
        "momentum off.",
    "streakiness": "How long players' hot and cold spells last from game to game (their form). 0 makes each game's form "
        "independent of the last; higher lets good and bad runs stretch out.",
    "weather": "Wind, rain, snow, heat and cold, from each stadium's climate and the time of year. They affect "
        "passing, kicking, fumbles and fatigue; domes are unaffected. Off plays every game in calm "
        "conditions.",
    "pass_tendency": "Shifts every coach's pass/run balance. Above 1 means more passing, below 1 more running. Coaches "
        "still follow their own systems and the game situation.",
    "pace": "Plays per game: how fast teams snap the ball and how much clock they use.",
    "fourth_down_aggression": "How willing coaches are to go for it on fourth down, on top of each coach's own nature. 1.0 is "
        "today's NFL; coaches still drift with results.",
    "completion_rate": "The share of all passes that are caught.",
    "run_efficiency": "Yards per carry on every run.",
    "big_play_rate": "The chance of long runs and deep completions. Most plays are ordinary ones, so yards per attempt "
        "move less than the slider does.",
    "turnover_rate": "How often passes are intercepted and the ball is fumbled.",
    "sack_rate": "How often pressure ends in a sack rather than a hurried throw or a scramble.",
    "penalty_rate": "How often officials throw flags, for both teams.",
    "fg_accuracy": "Lifts or lowers every kicker's range and accuracy. The kicker's own ratings, distance and weather "
        "still decide each kick.",
    "pat_distance": "Where the extra point is kicked from: 33 yards in the NFL since 2015 (20 yards before). Shorter "
        "makes extra points near automatic and two-point tries rarer.",
    "injury_rate": "How often players get hurt in games. It does not change how serious injuries are. 0 turns them off.",
    "injury_severity": "How long injuries keep players out. It does not change how often they happen.",
    "fatigue_rate": "How quickly players tire during a game. Higher makes rotation and depth matter more.",
    "fatigue_effect": "How much tiredness hurts a player's performance. 0 means tired players play as well as fresh ones.",
    # League
    "playoff_teams": "How many clubs from each conference get in. With 7, as in today's NFL, only the top seed gets a first-round bye. A change counts from the next "
        "playoffs to begin.",
    "overtime_rules": "Modern: both teams get a possession, then the next score wins (10-minute period in the regular "
        "season). Sudden death: the first score wins. Full period: the whole overtime period is played.",
    "salary_cap": "What each club may spend on players this season. In a running career this changes the cap at once, "
        "and it grows from there.",
    "cap_growth": "How much the league's revenue, and so the cap, grows in an average season. Single seasons differ: the cap "
        "jumps when a new television deal starts and can fall after a bad year. What players ask for moves with it.",
    "hard_cap": "On, no club can go over the cap to sign or trade for a player. Off, you can go over it, while CPU "
        "clubs still budget for it in free agency.",
    "roster_size": "The most players a club can have on its active roster in the season (53 in the NFL).",
    "trade_deadline_week": "No trades once this week of the regular season has been played, until the season is over.",
    "practice_squad_size": "How many players each club can keep on its practice squad (16 in the NFL). Lowering it takes effect "
        "from the next season.",
    # Development
    "growth_rate": "How fast young players improve toward their potential.",
    "decline_rate": "How fast veterans lose ability once they are past their prime.",
    "breakout_rate": "How often players develop far faster than expected: young breakouts, late bloomers and veterans who "
        "make a leap.",
    "bust_rate": "How often promising players stall short of their potential and veterans suddenly drop off.",
    "retirement_age_shift": "Players retire this many years later (+) or earlier (-) than usual.",
    "draft_class_strength": "How talented new draft classes are, the top prospects most of all. Classes still differ. Counts from "
        "the next class to be created.",
    "draft_class_variety": "How strongly each draft class has its own identity: a quarterback class, a defensive generation, a "
        "weak class carried by a few franchise talents. 0 makes every class a similar mix and turns draft "
        "eras off; above 1 the differences grow. League talent over many classes is the same.",
    # AI
    "ai_trade_willingness": "How readily CPU clubs trade with each other and with you. Lower makes them demand more before they "
        "say yes.",
    "ai_fa_aggression": "How hard CPU clubs chase free agents. Lower means they sign fewer of them; higher means they pay more "
        "and keep less cap space in hand.",
    "holdout_rate": "How often underpaid stars hold out for a new deal (normally 0-3 a season).",
    "coach_hot_seat": "How quickly owners fire head coaches after bad seasons. 0 means CPU clubs never do. Your own job "
        "doesn't depend on it.",
    "gm_hot_seat": "How quickly owners fire the general managers of CPU clubs. 0 means they never do.",
    "ai_personality_strength": "How different CPU general managers are from each other. 0 makes them think almost alike; higher "
        "makes their styles more extreme.",
    # Game
    "watch_games": "Opens the live game when you press Continue on a game week.",
    "watch_speed": "From about 9 seconds a play at 1, through 5 seconds at 5, to about 2 at 10.",
    "auto_roster_moves": "Your staff put injured players on injured reserve, bring them back and look after the practice "
        "squad.",
    "sim_stop_injury": "When you sim several weeks, stop if one of your starters will miss 3 weeks or more. If you let your "
        "staff run the club, they cover the injury and play on.",
    "sim_stop_offer": "When you sim several weeks, stop if a club offers you a trade; off turns offers down. You can still "
        "pick something else each time you start a sim.",
    "autosave": "Saves your career for you each time you play a week.",
    "autosave_slots": "How many autosaves to keep, counting all your careers. The oldest go first.",
    "confirm_actions": "Asks before you release or trade a player, hire or fire a coach, or move on with something "
        "undecided. You are always asked before a save is deleted or unsaved weeks would be lost.",
}

# Settings whose effect shows up in a league average: key -> (average, label, format, NFL reference)
SETTING_READINGS = {
    "turnover_rate": ("turnovers", "turnovers per team-game", "{:.2f}", "about 1.3"),
    "sack_rate": ("sack_rate", "% of dropbacks end in a sack", "{:.1f}", "about 6.8"),
    "penalty_rate": ("penalties", "accepted penalties per team-game", "{:.1f}", "about 6"),
    "fg_accuracy": ("fg_pct", "% of field goals made", "{:.1f}", "about 85"),
    "pass_tendency": ("pass_rate", "% of plays are dropbacks", "{:.1f}", "about 59"),
    "pace": ("plays", "plays per team-game", "{:.1f}", "about 63"),
    "completion_rate": ("comp_pct", "% completions", "{:.1f}", "about 64"),
    "run_efficiency": ("ypc", "yards per carry", "{:.2f}", "about 4.3"),
    "big_play_rate": ("ypa", "yards per pass attempt", "{:.2f}", "about 7.0"),
    "pat_distance": ("xp_pct", "% of extra points made", "{:.1f}", "about 95"),
    "home_field_strength": ("home_win", "% of games won by the home team", "{:.1f}", "about 56"),
    "home_field_advantage": ("home_win", "% of games won by the home team", "{:.1f}", "about 56"),
    "game_randomness": ("fav_win", "% of games won by the favourite", "{:.1f}", "about 66"),
    "injury_rate": ("injuries", "injuries costing a game or more, per team-game", "{:.2f}", None),
    "injury_severity": ("injury_weeks", "weeks out per injury that costs a game", "{:.1f}", None),
    "fourth_down_aggression": ("fourth_att", "4th-down attempts per team-game", "{:.2f}", "about 1.6"),
}


def league_readings(lg):
    """League averages behind SETTING_READINGS: this regular season once 4+ weeks are played,
    otherwise last season's. Returns (averages dict, 'this season' / 'last season' / '')."""
    from eras import season_averages
    if lg is None:                       # Settings opened from the main menu
        return {}, ""
    games = [g for w in sorted(lg.results) for g in lg.results[w]] if getattr(lg, "results", None) else []
    if len(games) >= 4 * max(1, len(lg.teams) // 2):
        avg = dict(season_averages(games))
        n = 2 * len(games)
        xpa = sum(line.get("xpa", 0) for g in games for line in g.player_stats.values())
        xpm = sum(line.get("xpm", 0) for g in games for line in g.player_stats.values())
        if xpa:
            avg["xp_pct"] = 100.0 * xpm / xpa
        avg["home_win"] = 100.0 * sum(1 for g in games if g.home_score > g.away_score) / len(games)
        hurt = [inj[4] for g in games for inj in g.injuries if len(inj) > 4 and inj[4] > 0]
        avg["injuries"] = len(hurt) / n
        if hurt:
            avg["injury_weeks"] = sum(hurt) / len(hurt)
        fav = [g for g in games if getattr(g, "pre_edge", None)]
        if fav:
            avg["fav_win"] = 100.0 * sum(1 for g in fav if g.winner == (g.home if g.pre_edge > 0 else g.away)) \
                / len(fav)
        avg["fourth_att"] = sum(g.team_stats[a]["fourth_att"] for g in games for a in (g.home, g.away)) / n
        return avg, "this season"
    if lg.history and lg.history[-1].get("averages"):
        return dict(lg.history[-1]["averages"]), "last season"
    return {}, ""


# Readings whose NFL figure comes from the historical reference table (nfl_history.LEAGUE, NFL 1999-2025:
# mean, lowest season, highest season). The others keep the figure in SETTING_READINGS: they need
# team-level data the table does not have, and extra points changed distance in 2015.
NFL_HISTORY_KEYS = {"turnover_rate": "turnovers", "sack_rate": "sack_rate", "fg_accuracy": "fg_pct",
                    "completion_rate": "comp_pct", "run_efficiency": "ypc", "big_play_rate": "ypa"}
# The 1999-2025 means, for when nfl_history.py is not there
NFL_HISTORY_FALLBACK = {"turnovers": 1.55, "sack_rate": 6.47, "fg_pct": 82.65, "comp_pct": 61.68,
                        "ypc": 4.21, "ypa": 7.01}


def nfl_reference(key):
    """(the NFL figure shown for a setting's reading, the span of seasons or '') or (None, '')."""
    spec = SETTING_READINGS.get(key)
    if not spec:
        return None, ""
    hist = NFL_HISTORY_KEYS.get(key)
    if hist is None:
        return spec[3], ""
    fmt = spec[2]
    try:
        import nfl_history
        mean, lo, hi = nfl_history.LEAGUE[hist]
        first, last = nfl_history.SPAN
        return f"about {fmt.format(mean)}", f"NFL seasons {first}-{last} ranged {fmt.format(lo)}-{fmt.format(hi)}"
    except (ImportError, KeyError, AttributeError, TypeError, ValueError):
        return f"about {fmt.format(NFL_HISTORY_FALLBACK[hist])}", "average of NFL seasons 1999-2025"


def setting_reading(key, avgs, when, detail=False):
    """One line showing how a slider's effect looks in this league next to the NFL figure, or ''.
    detail adds the span of NFL seasons behind the figure (for hover text)."""
    spec = SETTING_READINGS.get(key)
    if not spec:
        return ""
    stat, label, fmt, _nfl = spec
    nfl, span = nfl_reference(key)
    sep = "" if label.startswith("%") else " "
    pct = "%" if sep == "" else ""
    extra = f"; {span}{pct}" if detail and span and "ranged" in span else (f"; {span}" if detail and span else "")
    if stat not in avgs:
        # Nothing played yet: the NFL figure alone
        return f"NFL: {nfl}{sep}{label}{extra}" if nfl else ""
    out = f"{when.capitalize()}: {fmt.format(avgs[stat])}{sep}{label}"
    return out + (f" (NFL {nfl}{pct}{extra})" if nfl else "")


# ── Glossary screen listings ──────────────────────────────────────────────────

GROUP_NAMES = {"AdvPass": "Advanced passing", "AdvRush": "Advanced rushing", "AdvRec": "Advanced receiving",
               "RunDef": "Run defense", "PassRush": "Pass rush", "QBDecisions": "Quarterback decisions"}


def column_entries():
    """(name, text) for every column the glossary explains: labels that share a text are listed together
    ("Archetype / Arch"), then the stat-group meanings of ambiguous labels ("Coverage: Yds")."""
    by_text = {}
    for label, text in COLUMN_DESC.items():
        by_text.setdefault(text, []).append(label)
    out = [(" / ".join(labels), text) for text, labels in by_text.items()]
    for group, cols in GROUP_COLUMN_DESC.items():
        if group == "AdvRush":                     # the same columns as Rushing
            continue
        name = GROUP_NAMES.get(group, group)
        for col, text in cols.items():
            label = group_label(group, col)
            out.append((f"{name}: {col}" + (f" ({label} in career tables)" if label != col else ""), text))
    return out


def setting_entries(lg=None):
    """(name, text) for every setting: its tab and label, what it does, and for the match-engine
    settings what it produces in this league next to the NFL figure."""
    from settings import SPEC
    avgs, when = league_readings(lg) if lg is not None else ({}, "")
    out = []
    for key, (default, group, label, kind, extra) in SPEC.items():
        text = SETTING_DESC.get(key, "")
        reading = setting_reading(key, avgs, when, detail=True)
        if reading:
            text += " " + reading + "."
        out.append((f"{group} · {label}", text))
    return out


# The Depth Chart's Game Day tab (game-day inactives)
COLUMN_DESC.update({
    "Room role": "His part in the locker room (Captain, Leader, Mentor, Professional, Short fuse, Disruptive...).",
    "Voice": "How far his mood and words carry in the room: Loud, Heard or Quiet.",
    "With club": "Seasons with this club, this one included.",
    "Game Day": "Whether he dresses for the next game: Active, Inactive (hurt, holding out or a healthy "
                "scratch) or Emergency QB (inactive, doesn't count against the 48, and plays only if both "
                "active quarterbacks go down).",
    "Depth": "His place on the depth chart at his own position (WR #6 is the sixth receiver), counting "
             "injured players.",
    "ST": "Special-teams coverage value: speed, tackling, pursuit, strength and awareness, the same mix the "
          "game uses for coverage and return units. Staffs keep good special-teamers dressed.",
    "Reason": "Why he sits (injury, your choice, healthy scratch and where he is on the depth chart) or "
              "why he must dress (starter, package player, returner).",
})

# The Usage tab of a player's page (ui_usage.py)
for _k, _v in {
    "Split": "The kind of play. Click a row to see only those plays in the film room.",
    "Share": "Share of his plays that fall in this row.",
    "Lg Share": "The same share for everyone at his position this season, pooled together.",
    "DB": "Dropbacks: pass attempts, sacks and scrambles.",
    "Sk": "Sacks.",
    "1st": "Plays that gained a first down or a touchdown.",
    "YPC": "Yards per carry.",
    "Stuff%": "Share of runs stopped at or behind the line of scrimmage.",
    "Stuffed": "Runs stopped at or behind the line of scrimmage.",
    "10+": "Runs that gained 10 yards or more.",
    "Wins": "Plays where he was the one who got to the quarterback (a pressure or a sack).",
    "Routes": "Passing plays on which he went out for a pass instead of staying in to block.",
    "Tgt/Rt": "Targets per route run: how often the ball comes his way when he goes out for a pass.",
    "Y/Rt": "Receiving yards per route run.",
    "RZ Tgt": "Targets inside the opponent's 20.",
    "3rd Tgt": "Targets on 3rd and 4th down.",
    "Pressured": "Dropbacks on which the pass rush got to him.",
    "Succ%": "Share of plays with positive EPA.",
    "EPA/Play": "Average expected points added per play. Around 0 is average for an offense; for a cover man it "
                "is what he allowed, so lower is better.",
    "Lg EPA": "EPA a play in the same situation for everyone at his position this season.",
    "vs Lg": "His EPA a play minus his position's in the same situation. Colored once he has eight plays there.",
    "Setup": "Personnel, formation, where he lined up, his route or the play call, and the coverage.",
}.items():
    COLUMN_DESC.setdefault(_k, _v)

STATS_DESC += [
    ("Usage tab", "On every player's page: how he is being used this season, from every play he was part of. It "
     "covers passers, ball carriers, receivers, cover men and pass rushers, and compares him with everyone at his "
     "position. It starts again each season, and games played before this feature existed have no plays to show."),
    ("Alignment", "Where a receiver, tight end or back lines up: Wide (near the sideline), Slot (between the line "
     "and the widest man), Inline (next to the tackle or on a wing) or Backfield."),
    ("Staff read", "Your staff's opinion of a season's tape. Underused: productive, but the ball rarely comes his "
     "way. Used in the wrong places: his plays don't match where he does well or what his ratings are best at. "
     "Underperforming: below what his overall promises with normal usage. Overmatched: a low-rated player giving "
     "what you'd expect. Held back by the offense: the same plays fail for his team-mates too. Small samples are pulled toward the league average before they count."),
    ("Consistency", "How much a player's games differ from each other, from Very steady to Boom or bust. Two "
     "receivers can average 70 yards, one with 60 to 80 every week and the other with 20 or 140."),
]

# College careers (the draft board's College production view and the College tab of a player's page)
for _k, _v in {
    "School": "Where he played that season. A transfer shows the school he left.",
    "Finish": "How his team's season ended: a conference title, a bowl game, the 12-team playoff, a national title.",
    "Car": "Carries (rushing attempts). College counts sacks as quarterback runs, so a pocket passer's rushing "
           "yards can be low or below zero.",
    "FG%": "Share of field goal attempts made.",
    "Long": "His longest made field goal.",
    "SOS": "Strength of schedule that season: where his team's opponents ranked among all the programs (1 = the "
           "toughest). Numbers against a weak schedule are worth less.",
    "Last Season": "His most recent college season in a line. During the NFL season it fills in week by week.",
    "Production": "How his college numbers compare with every prospect at his position in this class, read straight "
                  "off the box score: Dominant (top 5%), Big, Solid, Modest or Little. It does not adjust for "
                  "competition, team-mates or the offense he played in.",
    "In Context": "Your scouts' read of his production once the competition, the help around him, his role and his "
                  "offense are taken into account, against what they see on film: Better than film, Matches film "
                  "or Worse than film. Better scouts read it better.",
}.items():
    COLUMN_DESC.setdefault(_k, _v)

RATING_DESC += [(f"Situation: {k}", v) for k, v in SITUATION_DESC.items()]
RATING_DESC += [
    ("College careers", "Every prospect played college football: a school in a conference, seasons as a starter, "
     "a backup or a redshirt, team records, injuries and transfers. His numbers come from how good he was then and "
     "from everything around him: the strength of his schedule (an FCS star faces much weaker players), his "
     "offensive line, quarterback or receivers, and how much his offense threw. So production is evidence, not a "
     "rating: a 1,500-yard receiver against weak competition can be a lesser pro than a 1,000-yard one in the SEC, "
     "and the best cover men are thrown at less, so they have fewer interceptions. Programmes rise and fall over the "
     "years and change offenses when coaches change."),
    ("Reading production", "Clubs read college numbers two ways. Old-school front offices take the box score at "
     "face value; analytics-minded ones put it back in context. Either way it only nudges what their scouts saw on "
     "film, and more for skill players than for linemen or kickers. Games missed with injuries in college are a real "
     "hint about how durable a player is, and clubs mark a prospect down for them. The media's big board likes big "
     "numbers, and college awards go to the best seasons on paper, which is not always the best pro."),
]

# Columns the player tables' column chooser can add (ui_columns.py)
COLUMN_DESC.update({
    "Ht": "Height in feet and inches.",
    "Wt": "Weight in pounds.",
    "Exp": "Seasons he has finished in the league (0 for a rookie).",
    "Drafted": "Draft year, round and pick, or Undrafted.",
    "Cap %": "His salary as a share of this season's salary cap.",
    "Durability": "Injury resistance, 1-99: how well his body holds up to hits and a season's wear.",
    "INT Thrown": "Interceptions thrown this season.",
    "Cmp %": "Completion percentage this season.",
    "Scrim Yds": "Yards from scrimmage this season: rushing plus receiving yards.",
    "Total TD": "Touchdowns scored this season: rushing, receiving, returns and on defense (not passes thrown).",
    "Def INT": "Interceptions made on defense this season.",
    "FG": "Field goals made out of field goals tried this season.",
    "Career GP": "Games played over his career, this season included.",
    "Career Pass Yds": "Passing yards over his career, this season included.",
    "Career Pass TD": "Touchdown passes over his career, this season included.",
    "Career Rush Yds": "Rushing yards over his career, this season included.",
    "Career Rec Yds": "Receiving yards over his career, this season included.",
    "Career TD": "Touchdowns scored over his career, this season included.",
    "Career Tkl": "Tackles over his career, this season included.",
    "Career Sacks": "Sacks over his career, this season included.",
    "Career INT": "Interceptions made over his career, this season included.",
    "All-Pro": "Times named All-Pro, the best player at his position in a season.",
})
