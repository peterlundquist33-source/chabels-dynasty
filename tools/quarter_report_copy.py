#!/usr/bin/env python3
"""Chabels Dynasty — editorial copy for quarter-report.html.

Every number in this file is lifted from data/quarter-report.json, which
tools/quarter_report.py builds from data/standings.json, data/projections.json
and Sleeper's real 2026 season-aggregate stats. tools/check-quarter-report.py
re-derives all of them independently and fails loudly on a mismatch — so if a
number here is wrong, the check script says so instead of the page shipping it.

DATA_SIGNATURE pins the copy to the fact packet it was written against. The
builder refuses to publish if the packet no longer hashes to this value, so
new numbers can never silently ship under old prose.

If ANTHROPIC_API_KEY is set, `python3 tools/quarter_report.py --ai` regenerates
this prose through tools/power.py's claude() helper with the VOICE prompt
extended for this report (see power.VOICE and REPORT_VOICE below) instead of
using the authored copy.
"""

# Extends tools/power.py's VOICE with this report's ESPN-desk framing. Keeps
# power.VOICE's bedrock rule intact: back every take with something concrete.
REPORT_VOICE_SUFFIX = (
    " This piece is a quarter-season report filed from the ESPN desk: a "
    "check-in on what the preseason preview got right and wrong. Write like a "
    "beat reporter who has the box scores open and is not afraid to be savage "
    "about what they show. Every over- or underperformance claim must cite the "
    "real per-game fantasy average and the preseason projection it is being "
    "measured against. If a team has no standout over- or underperformer, say "
    "that plainly instead of manufacturing one."
)

DATA_SIGNATURE = "e955689494c9a84e"

LEAD = """
<p class="lead">Fourteen games in. Twenty-six to go before the playoff bracket
locks, and the 2026-27 Chabels season has already spent its first act making a
liar out of almost everybody &mdash; this desk included.</p>

<p>Start with the number that frames the whole report: of the ten rosters in
this league, exactly <strong>one</strong> is producing more fantasy points than
it was projected to. Nolan's fourteen qualifying players are a combined
<strong>+9.5</strong> points per game above their preseason marks. The other
nine teams are underwater, six of them by more than forty points a night of
combined expectation. This isn't a few bad breaks. The entire league is
scoring under its own forecast, and the standings are just a record of who
handled it least badly.</p>

<p>The defending champion is 4-10 and dead last in points scored. The team that
drew the best draft grade in the league is 6-8 with the worst
production-versus-projection gap in the field. The team that drew the
second-worst grade is 9-5 with the best point differential anybody has. Fourteen
games is not a verdict, but it is long enough to stop calling this noise.</p>
"""

STANDINGS = """
<p class="lead">Here is the uncomfortable finding. We graded every team's 2026
rookie class back in the fall and published the results. Run the correlation
between those grade scores and wins today and you get
<strong>r = &minus;0.002</strong>. Not weak. Not inverted. <em>Zero.</em> The
draft grades and the standings are statistically unrelated to each other.</p>

<p>In fairness to the grades, they graded rookie hauls, not rosters &mdash; and
rookies were never going to decide a 40-game season. But the names at the two
ends of that list are still the story of the quarter.</p>

<p><strong>Christian/Mitch</strong> drew the only A+ in the league (91.8) and
sits <strong>6-8</strong>, carrying the worst production gap in the field: 19
qualifying players a combined <strong>&minus;57.9</strong> points per game under
projection. Shai Gilgeous-Alexander, the preview's cleanest format fit in the
whole league, is at <strong>48.73</strong> per game against a
<strong>58.55</strong> projection across 23 games. Andrew Wiggins, flagged in the
preview as a soft spot, has become the league's second-worst miss at
<strong>19.71</strong> against <strong>34.55</strong>. The draft was the best in
the league. Nothing else was.</p>

<p><strong>CJ</strong> drew a C&minus; (32.2) and is <strong>9-5</strong> with
the best point differential in the league (<strong>+286.5</strong>) and the
fewest points allowed (<strong>3098.5</strong>). The preview's verdict was "the
foundation is there, the house hasn't been built yet." The house is third in
the standings.</p>

<p><strong>Nolan</strong> drew a B&minus; (52.5), the fifth-worst grade on the
board, and is <strong>11-3</strong> with the most points scored
(<strong>3579.0</strong>) &mdash; while Tyrese Haliburton has played seven games,
Jaren Jackson Jr. four, and Lauri Markkanen nine. Three players with preseason
projections of 38 points a game or better have barely been on the floor, and
he's still running away with it.</p>

<p>And <strong>Logan</strong>, the reigning champion, drew the league's only
D+ (20.6) and is <strong>4-10</strong> with the lowest points total in the
league (<strong>3090.5</strong>). That is the one place where the grade and the
record agree, and it is not a coincidence &mdash; the preview noted he'd traded
away his 2026 first <em>and</em> second to win the title. The bill arrived.</p>
"""

# --------------------------------------------------------------- team cards
# "take" = the card's prose. Over/under player rows are rendered from the fact
# packet, not written here, so the numbers on the page cannot drift from it.
TEAMS = {
    "Nolan": """
<p class="lead">The only team in the league beating its own forecast, and it
isn't close. Victor Wembanyama is producing <strong>73.15</strong> fantasy
points a game &mdash; the highest mark of any player on any roster in this
league &mdash; against a preseason projection of 61.30. Nobody else is within
nine points of him.</p>
<p>The quieter half of the story is Davion Mitchell, who is the single biggest
overperformer in the entire league: <strong>41.12</strong> per game against a
<strong>27.15</strong> projection, across all 23 of his games. Nolan is 11-3
with Haliburton, Jaren Jackson Jr. and Markkanen having combined for 20 games
all season. When those three come back, there is no honest argument left.</p>
<p>And remember where this started: Nolan went <strong>10-30</strong> last
season, third-worst in the league. He is 11-3 now with the most points scored
in the field, off a B&minus; draft class.</p>
<p>What's actually wrong here: John Collins at 24.31 against a 33.05 projection
and Darius Garland at 32.66 against 39.80, both over a full 23-game sample.
Two of his nine starters are the problem, and he's the best team in the league
anyway.</p>
""",
    "Peter": """
<p class="lead">10-4, second in points scored, and <strong>not one player on
this roster is beating his preseason projection by even six points a
game</strong>. The best Peter has is Alperen &#350;eng&uuml;n at
<strong>54.63</strong> against a <strong>49.40</strong> projection &mdash;
+5.23, good, not a story. This is the most impressive 10-4 in the league and
the least explicable.</p>
<p>Because the misses are enormous. Zach Edey has produced
<strong>22.41</strong> per game against a <strong>37.20</strong> projection
over 19 games. Deandre Ayton is at <strong>10.55</strong> against
<strong>24.90</strong> over 22 &mdash; he's been available all season and
produced less than half of what he was forecast to. Add Brandon Miller
(&minus;8.00) and Quentin Grimes (&minus;7.65) and Peter's 14 qualifying
players are a combined <strong>&minus;56.7</strong> under projection, second
worst in the league.</p>
<p>The preview called Giannis "the single most dominant format fit in the whole
league." He's at <strong>60.10</strong> against a <strong>65.85</strong>
projection &mdash; fourth-highest actual output in the league, behind
Wembanyama, Joki&#263; and Don&#269;i&#263;. Still a monster. Not the monster.
Kristaps Porzi&#326;&#291;is (projected 35.40) has played zero games.</p>
""",
    "CJ": """
<p class="lead">The best-run team nobody picked. A C&minus; draft grade in the
fall, 9-5 now, the league's best point differential (+286.5) and its lowest
points allowed (3098.5) &mdash; and he's doing it without a single enormous
overperformance. Jaden McDaniels at <strong>39.93</strong> against
<strong>33.75</strong> is his only player clearing the +6 bar.</p>
<p>What CJ actually has is the flattest roster in the league relative to
expectation: 17 qualifying players a combined <strong>&minus;4.0</strong> under
projection, closer to forecast than anyone. Nothing has broken. Derrick White (<strong>30.43</strong> vs
<strong>38.60</strong>) and Kel'el Ware (<strong>29.18</strong> vs
<strong>36.70</strong>) are real misses, but they're the only ones, and the
rebuild's young core is quietly fine &mdash; Cedric Coward +5.50, Stephon
Castle +3.85, Keyonte George +2.52.</p>
<p>The Zion Williamson gamble, the defining trade of the rebuild, is holding:
<strong>43.90</strong> per game against a <strong>42.30</strong> projection
across 22 games, after the preview warned he projected for the fewest games of
anyone on the roster. Jimmy Butler III (projected 36.50) and Shaedon Sharpe
(25.60) have played zero games between them. CJ is 9-5 anyway.</p>
""",
    "Schommer": """
<p class="lead">Third in points scored, dead even at 7-7, and the reason is the
other column: <strong>3551.0 points allowed, the most in the league</strong>.
Schommer is scoring like a contender and losing like a .500 team because his
schedule has been a meat grinder.</p>
<p>The find of the season is his own first-round rookie. Darius Acuff Jr., taken
1.05 and graded a <em>reach</em> on our own draft board, is producing
<strong>38.88</strong> fantasy points a game against a <strong>26.85</strong>
projection &mdash; the third-biggest overperformance in the league, over 21
games. Ausar Thompson (<strong>41.21</strong> vs <strong>35.15</strong>) and
Karl-Anthony Towns (<strong>53.30</strong> vs <strong>47.95</strong>) are the
other two genuine wins.</p>
<p>And then the damage. Santi Aldama is the worst miss in the entire league:
<strong>12.73</strong> per game against a <strong>29.65</strong> projection.
Joki&#263; is producing <strong>64.20</strong> against a <strong>77.85</strong>
projection &mdash; still the second-best actual output in the league, and still a
13.65-point hole relative to what this roster was built around. Jalen Suggs
(&minus;10.35) and Jalen Green (&minus;8.76) pile on.</p>
<p>The preview's one instruction was "fix the point guard spot." Payton
Pritchard has played 24 games at <strong>25.66</strong> against a
<strong>34.15</strong> projection. It did not get fixed. Schommer has made zero
trades this season.</p>
""",
    "Noah": """
<p class="lead">7-7 with the second-worst starting-lineup gap in the league
(&minus;43.8 combined, nine starters), rescued almost entirely by players who
weren't supposed to matter. Yaxel Lendeborg, his own 1.10 rookie, is the
league's second-biggest overperformer at <strong>36.52</strong> against a
<strong>22.80</strong> projection over 21 games.</p>
<p>Kyshawn George (<strong>36.45</strong> vs <strong>27.80</strong>) and Ayo
Dosunmu (<strong>34.22</strong> vs <strong>26.80</strong>) are the other two
pieces holding this up &mdash; three players the preview filed under "depth at
best."</p>
<p>The top of the roster is where it hurts. Ivica Zubac is at
<strong>28.60</strong> against a <strong>41.45</strong> projection. Josh Giddey,
called the quiet upgrade in the preview, is at <strong>34.86</strong> against
<strong>45.80</strong>. Trae Young is 7.27 under. And Scoot Henderson &mdash;
acquired in April for a pick upgrade &mdash; has played all 24 games at
<strong>16.55</strong> against a <strong>24.75</strong> projection. The preview
said the power forward hole was the thing to fix; the actual problem turned out
to be everywhere else.</p>
""",
    "Kaleb": """
<p class="lead">7-7, and like Peter, <strong>zero players beating projection by
six or more</strong> &mdash; except Kaleb isn't 10-4 to cover for it. The best
he has is Daniel Gafford at <strong>30.71</strong> against
<strong>25.70</strong>. Luka Don&#269;i&#263; is doing exactly his job
(<strong>61.45</strong> vs <strong>63.35</strong>) and nothing more is going
right.</p>
<p>Rudy Gobert has produced <strong>26.54</strong> per game against a
<strong>37.60</strong> projection over 23 games. DeMar DeRozan, who arrived on
this roster after Peter moved on from him, is at <strong>16.30</strong> against
<strong>27.10</strong>. Anfernee Simons is at <strong>15.92</strong> against
<strong>24.60</strong> across <strong>25</strong> games &mdash; as many as any
player in this league has played, for less production than almost all of
them.</p>
<p>Worth remembering what this roster was a year ago: Kaleb went
<strong>37-3</strong> in 2025, the best regular season in league history, and
still didn't win it. He's 7-7.</p>
<p>Then there's the waiting room. Jalen Duren (projected <strong>43.05</strong>,
the highest unmet projection on the roster) has played <strong>two games</strong>
and is listed day-to-day. Paolo Banchero: two games, out. Mark Williams and
Dereck Lively II: zero games, both out. Four players projected for 26+ points a
night, 4 games between them. And on <strong>6 December</strong> Kaleb spent two
future first-round picks to add more of this. See the trade desk below.</p>
""",
    "Christian/Mitch": """
<p class="lead">The A+ draft class and the worst production gap in the league:
19 qualifying players a combined <strong>&minus;57.9</strong> per game under
projection. 6-8, and the 2023 champion's "retool, don't rebuild" answer is
getting harder to defend every week.</p>
<p>Shai Gilgeous-Alexander is at <strong>48.73</strong> against a
<strong>58.55</strong> projection over 23 games. He is still a top-ten producer
in this league; he is also a 9.82-point hole in a roster that was built on the
premise that he'd be the best fit in the format. Anthony Davis has actually
held up (<strong>53.00</strong> vs <strong>52.00</strong>) &mdash; the one
preseason bet that paid.</p>
<p>Andrew Wiggins is the league's second-worst miss: <strong>19.71</strong>
against <strong>34.55</strong>, over a full 23 games. Bobby Portis Jr. is at
<strong>18.13</strong> against <strong>29.90</strong>. James Harden is 8.48
under. The preview said the wings were the soft spot and that low-stocks,
middling-efficiency profiles don't get rewarded here. It was right, and then
some.</p>
<p>The one bright spot is a name nobody wrote about: Moussa Diabat&eacute; at
<strong>36.19</strong> against a <strong>27.40</strong> projection, on 104
offensive rebounds in 19 games. In a format that pays a bonus for offensive
boards, that's the only thing on this roster beating its forecast.</p>
""",
    "Austin": """
<p class="lead">The cleanest diagnosis in the league, and the bleakest.
<strong>Every player on this roster with a 22+ preseason projection has played
at least ten games</strong> &mdash; the only team in the league that can say
that. Every other team in this report is carrying someone with a real
projection who's barely dressed. Austin's guys have been available. They've
just been worse.</p>
<p>No player clears +6 over projection &mdash; the best is Isaiah Joe at
<strong>29.79</strong> against <strong>24.30</strong>, and rookie Cameron Boozer
is +3.27 over 16 games before going out. Meanwhile his ten
starters are a combined <strong>&minus;44.9</strong> under projection, the worst
starting lineup gap in the league, and it is spread evenly across the top of
the roster: Jayson Tatum <strong>47.39</strong> vs
<strong>51.50</strong>, Domantas Sabonis <strong>40.76</strong> vs
<strong>47.30</strong>, Amen Thompson <strong>35.63</strong> vs
<strong>43.15</strong>, De'Aaron Fox <strong>29.23</strong> vs
<strong>37.55</strong>.</p>
<p>Dejounte Murray is the headline miss at <strong>29.65</strong> against
<strong>40.75</strong>, though only over 10 games. Ryan Rollins
(&minus;9.70 over 23) is the fuller sample. The preview's read was "the pieces
for a real format-fit core are already here, somebody just needs to commit to a
direction." Fourteen games later, the pieces are here, the direction is still
undeclared, and the record is 6-8. Austin has made no trades this season.</p>
""",
    "Logan": """
<p class="lead">The defending champion is <strong>4-10</strong> with the lowest
points total in the league (<strong>3090.5</strong>), and the cause is not
subtle. Anthony Edwards &mdash; the preview's "#1 shooting guard in the entire
league" &mdash; has played <strong>four games</strong> and is out. Jalen
Williams, the player Logan paid Zion Williamson plus a 2026 second, a 2027
first and a 2027 fourth to pry out of CJ last February, has played
<strong>three</strong> and is out.
That's two pieces projected for 45.65 and 41.05 points a game, combining for
seven appearances.</p>
<p>Scottie Barnes is doing everything he can: <strong>54.80</strong> per game
against a <strong>47.45</strong> projection, the only real overperformance on
the roster. It has produced four wins.</p>
<p>Behind him the floor fell out. Keegan Murray <strong>23.54</strong> vs
<strong>34.00</strong>. Egor D&euml;min <strong>16.58</strong> vs
<strong>26.95</strong>. Matas Buzelis <strong>26.60</strong> vs
<strong>34.80</strong> over 23 games. LaMelo Ball 6.71 under. Tyrese Maxey
(<strong>42.41</strong> vs <strong>45.95</strong>), Kevin Durant
(<strong>36.51</strong> vs <strong>43.10</strong>) and Isaiah Hartenstein
(<strong>30.91</strong> vs <strong>37.25</strong>) are all down too. Of the five
starters the preview named, those three are under water across full 24-game
samples, Edwards has four games to his name, and Barnes is the only one with
both a real sample and a number above his projection.</p>
<p>The preview's warning was that defending a title with no 2026 draft capital
was a hard ask, and the draft board bears it out: Logan's entire 2026 class was
<strong>two picks</strong>, a 3.30 (Richie Saunders, already off the roster) and
a 4.40 (Aaron Wiggins). No first, no second, league-worst D+ grade. It turns out
the harder ask was defending the title with the two best players unavailable.
<strong>34-6 and a championship last season. 4-10 now.</strong></p>
""",
    "Schu": """
<p class="lead">3-11, last place, the worst point differential in the league
(<strong>&minus;325.5</strong>) &mdash; and the tank is unambiguously working.
All three of the young pieces that matter are beating their projections: Cooper
Flagg <strong>53.85</strong> vs <strong>45.35</strong>, Jeremiah Fears
<strong>32.10</strong> vs <strong>24.55</strong>, and AJ Dybantsa &mdash; his own
1.02 pick &mdash; <strong>30.41</strong> vs <strong>23.45</strong>.</p>
<p>That's the most over-projection young talent on any roster in this league,
and it's why the record is misleading. Schu's 14 qualifying players are a
combined <strong>&minus;9.0</strong> under projection, second-closest to
forecast in the field behind only CJ. This roster isn't underperforming. It was simply never built to
win games this year, and it is dutifully not winning them.</p>
<p>The misses are the veterans he keeps collecting. Evan Mobley, acquired on
6 December, is at <strong>36.89</strong> against a <strong>46.85</strong>
projection over 13 games. Mikal Bridges is at <strong>23.74</strong> against
<strong>31.25</strong>. Jalen Johnson, the preview's #1 power forward in the
league, is 6.35 under at <strong>44.10</strong>. Chet Holmgren (projected 41.75)
has played three games.</p>
<p>The thing that needs saying: <strong>Schu was a party to five of the six
trades in this league this season</strong>. He has traded away first-round picks
and acquired them in the same calendar year, bought a 41-year-old LeBron James
while running the youngest elite core in the league, and taken in five veterans
from a 7-7 team in December. The picks are hitting. The trade desk is a
different question.</p>
""",
}

TEAM_HONESTY_NOTE = {
    "Peter": "No qualifying overperformer. Best mark: &#350;eng&uuml;n, +5.23.",
    "Kaleb": "No qualifying overperformer. Best mark: Daniel Gafford, +5.01.",
    "Austin": "No qualifying overperformer. Best mark: Isaiah Joe, +5.49 (13 games).",
}

# ------------------------------------------------------------------- trades
# keyed by the trade's `created` epoch-ms so a re-ordering can't mismatch copy
TRADES = {
    1777399942596: """
<p>The season's first move, six months before a game was played: a first-round
pick each way, with a player attached to Noah's side. Schu paid the player.</p>
<p>The player has not worked. Scoot Henderson has played all
<strong>24</strong> of his games for Noah at <strong>16.55</strong> fantasy
points a night against a <strong>24.75</strong> preseason projection &mdash; the
third-biggest miss on a 7-7 roster. <strong>The signal:</strong> Noah taking a
swing on a young guard he could get for pick-position alone, which only works if
the guard produces; he hasn't. Schu shedding a body in a pick-for-pick swap,
which is what a team now sitting at 3-11 should be doing. Both sides were honest
about who they were. Neither of them got paid.</p>
""",
    1782852815919: """
<p>A first-and-second-for-first-and-second swap in which only one side also got
a player. That makes it the cleanest piece of asset work on this season's
ledger: Nolan moved his 2026 picks sideways and took a body for the trouble.</p>
<p>The body hasn't helped much &mdash; Jaime Jaquez Jr. is at
<strong>26.38</strong> per game against a <strong>31.15</strong> projection over
23 games. It also hasn't mattered, because Nolan is 11-3.
<strong>The signal:</strong> Schu reshuffling draft position in the offseason,
defensible for a rebuild. Nolan absorbing a free player on the side, which is
what the best team in the league gets to do. Nolan is the only team in this
league currently producing above its own projection; this trade is a footnote to
that, not a cause of it.</p>
""",
    1783558340308: """
<p>No players at all. Two picks out, one pick back. Pure draft-capital
philosophy, and the two teams involved have gone opposite directions since.</p>
<p><strong>The signal:</strong> Noah accumulating picks &mdash; he is a party to
three of the six trades this season, more than anyone except Schu, and every
one of them brought a pick in. He's 7-7, carrying the second-worst
starting-lineup gap in the league (<strong>&minus;43.8</strong>), and
stockpiling for a future he hasn't committed to. Peter took fewer, bigger
swings: he came out of this one down a pick and is <strong>10-4</strong>. Only
one of the two approaches is showing up in the standings &mdash; though Peter is
10-4 with nobody on his roster beating their projection, so neither plan has
really been tested yet.</p>
""",
    1792532200812: """
<p>The strangest trade of the season, and the one that says the most about its
buyer. A 3-11 rebuilding team running the youngest elite core in the league
traded for a 41-year-old LeBron James.</p>
<p>LeBron is producing <strong>41.91</strong> fantasy points a game over 19
games against a <strong>46.10</strong> projection. That's genuinely useful
output, on a team that has won three games. Noah's side &mdash; RJ Barrett at
<strong>35.04</strong> against a <strong>36.10</strong> projection, plus a 2028
second &mdash; is almost exactly a wash in production with a free future asset
attached. <strong>The signal:</strong> Noah took the pick and the younger
player. Schu took the name. For a team whose entire identity is Cooper Flagg,
AJ Dybantsa and Jeremiah Fears all beating their projections, buying LeBron
James is the one move on the ledger that doesn't fit the plan at all.</p>
""",
    1793647417595: """
<p>Peter's only player trade of the season, and it has quietly worked. He gave
up a name and got the format fit.</p>
<p>Dyson Daniels is now one of Peter's three best players relative to
expectation: <strong>40.90</strong> per game against a <strong>36.60</strong>
projection across 23 games, in a format that pays 4 points per steal. The 2028
first is free upside. Khaman Maluach is on the roster at 20.16 a night with no
preseason projection to measure against. DeMar DeRozan, the third player in the
deal, is already gone from Peter's roster &mdash; he's on Kaleb's now, producing
<strong>16.30</strong> against a <strong>27.10</strong> projection.</p>
<p><strong>The signal:</strong> Peter buying production that fits this exact
scoring system rather than production that sounds impressive, which is the whole
reason a 10-4 record survives having nobody beat their projection. Schu's half
is harder to read: Fred VanVleet is fine (<strong>32.05</strong> vs
<strong>30.65</strong>), and Jaylen Brown lasted <strong>34 days</strong> before
being flipped again &mdash; see below.</p>
""",
    1796591789116: """
<p>Dated <strong>6 December</strong> &mdash; the newest trade on the ledger, the
biggest of the season by volume, and far too new to judge on results. So judge
it on the asset logic, where it is already indefensible for one side.</p>
<p>Kaleb &mdash; <strong>7-7</strong>, with <strong>not one player beating his
preseason projection by six points a game</strong> and four players
(Gobert &minus;11.06, DeRozan &minus;10.80, Simons &minus;8.68, Murphy
&minus;6.54) underwater &mdash; sent out five rotation players <em>and his own
2027 and 2029 first-round picks</em> to a last-place team. What came back:
Jaylen Brown, listed day-to-day, at <strong>38.15</strong> over 16 games; and
Jalen Duren, who has played <strong>two games all season</strong>, is listed
day-to-day, and carries the highest unmet projection on the roster
(<strong>43.05</strong>).</p>
<p>That is a .500 team mortgaging the next three drafts to win now, built around
a center who has been on the floor twice. <strong>The signal from the other
side:</strong> Schu, 3-11, added two more first-round picks to a rebuild that is
already working, and took on five veterans he has no reason to start &mdash;
Kyrie Irving (<strong>37.43</strong> vs <strong>38.70</strong>), Damian Lillard
(<strong>31.25</strong> vs <strong>34.50</strong>), Evan Mobley
(<strong>36.89</strong> vs <strong>46.85</strong>), Miles Bridges
(<strong>33.16</strong> vs <strong>33.50</strong>) and Mikal Bridges
(<strong>23.74</strong> vs <strong>31.25</strong>). Every one of them is at or
below projection. He didn't buy production. He bought two firsts and agreed to
hold the inventory.</p>
""",
}

TRADE_TITLES = {
    1777399942596: "The First Domino",
    1782852815919: "The Free Player",
    1783558340308: "Picks for Picks",
    1792532200812: "The 41-Year-Old Rebuild Piece",
    1793647417595: "Peter Buys the Format, Not the Name",
    1796591789116: "Kaleb Sells the Next Three Drafts",
}

# ------------------------------------------------------- preview report card
REPORT_CARD = [
    ("Nolan", "A+",
     "&ldquo;Wemby buys this franchise patience either way.&rdquo;",
     "Understated it. Wembanyama is producing <strong>73.15</strong> fantasy "
     "points a game against a 61.30 projection &mdash; the highest actual "
     "output of any player in this league &mdash; and Nolan is 11-3 while "
     "Haliburton (7 games), Jaren Jackson Jr. (4) and Markkanen (9) have "
     "barely played. He didn't need patience."),
    ("Schommer", "A",
     "&ldquo;Fix the point guard spot and this team's ceiling is as high as "
     "anyone's.&rdquo;",
     "Dead right, and nothing was fixed. Payton Pritchard has played 24 games "
     "at <strong>25.66</strong> against a <strong>34.15</strong> projection. "
     "Schommer has made zero trades. He's third in points scored, 7-7, and "
     "allowing more points than anyone in the league (3551.0)."),
    ("Schu", "A",
     "&ldquo;The tank worked. Now comes the part where the picks actually have "
     "to hit.&rdquo;",
     "The picks hit. Cooper Flagg <strong>+8.50</strong> over projection, "
     "Jeremiah Fears <strong>+7.55</strong>, AJ Dybantsa <strong>+6.96</strong> "
     "&mdash; the deepest cluster of over-projection young talent in the "
     "league. It has produced three wins. Both halves of that sentence are the "
     "point."),
    ("Logan", "B",
     "&ldquo;Repeat or reload &mdash; and reload isn't really an option this "
     "year.&rdquo;",
     "Right about the risk, nowhere near savage enough about the size of it. "
     "The defending champion is 4-10 and last in the league in points scored "
     "(3090.5), with Anthony Edwards (4 games) and Jalen Williams (3) both "
     "out. The preview said the cupboard was empty. It did not say the two "
     "best players would be too."),
    ("Peter", "B-",
     "&ldquo;Giannis might be the single most dominant format fit in the whole "
     "league.&rdquo;",
     "Close, but Wembanyama took that title outright. Giannis is at "
     "<strong>60.10</strong> against a <strong>65.85</strong> projection "
     "&mdash; fourth-highest actual output in the league. A top-four producer, "
     "not the best one, and slightly under his own forecast."),
    ("Christian/Mitch", "C",
     "&ldquo;SGA and AD are still good enough to answer &lsquo;retool or "
     "rebuild?&rsquo; with retool.&rdquo;",
     "Half credit. Anthony Davis has held up (<strong>53.00</strong> vs a "
     "52.00 projection). Shai Gilgeous-Alexander has not (<strong>48.73</strong> "
     "vs <strong>58.55</strong>). The team is 6-8 with the worst "
     "production-versus-projection gap in the league. &ldquo;Retool&rdquo; is "
     "looking like the wrong answer."),
    ("CJ", "D",
     "&ldquo;The foundation is there. The house hasn't been built yet.&rdquo;",
     "The house got built while we were still sketching it. CJ took the "
     "second-worst draft grade in the league (C&minus;, 32.2) and turned it "
     "into <strong>9-5</strong>, the best point differential in the field "
     "(<strong>+286.5</strong>) and the fewest points allowed "
     "(<strong>3098.5</strong>) &mdash; with Jimmy Butler III and Shaedon "
     "Sharpe having played zero games between them."),
]
