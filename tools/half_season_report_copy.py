#!/usr/bin/env python3
"""Chabels Dynasty — editorial copy for half-season-report.html.

Every number in this file is lifted from data/half-season-report.json, which
tools/half_season_report.py builds (via tools/quarter_report.build()) from
data/standings.json, data/projections-preseason-2026.json (the PINNED Sept
2026 preseason snapshot — see quarter_report.py's docstring for why this is
deliberately not the live-refreshed data/projections.json) and Sleeper's real
2026 season-aggregate stats. The one exception is the win-now
roster_score/correlation callout in STANDINGS, which comes from
data/power.json and therefore DOES track the live-refreshed
data/projections.json — that's the number this file's own checks (below)
don't cover and that needs re-checking by hand whenever projections.json is
refreshed. tools/check-half-season-report.py re-derives all of
them independently and fails loudly on a mismatch — so if a number here is
wrong, the check script says so instead of the page shipping it.

DATA_SIGNATURE pins the copy to the fact packet it was written against. The
builder refuses to publish if the packet no longer hashes to this value, so
new numbers can never silently ship under old prose.

If ANTHROPIC_API_KEY is set, `python3 tools/half_season_report.py --ai`
regenerates this prose through tools/power.py's claude() helper with the
VOICE prompt extended for this report (see power.VOICE and
REPORT_VOICE_SUFFIX below) instead of using the authored copy.
"""

# Extends tools/power.py's VOICE with this report's ESPN-desk framing. Keeps
# power.VOICE's bedrock rule intact: back every take with something concrete.
REPORT_VOICE_SUFFIX = (
    " This piece is a half-season report filed from the ESPN desk: the second "
    "check-in of the year, now against a bigger sample than the quarter report. "
    "Write like a beat reporter who has the box scores open and is not afraid "
    "to be savage about what they show. Every over- or underperformance claim "
    "must cite the real per-game fantasy average and the preseason projection "
    "it is being measured against. Where a storyline has moved since the "
    "quarter report (a team crossing the overperformer line, a trade piece "
    "finally playing), say so explicitly. If a team has no standout over- or "
    "underperformer, say that plainly instead of manufacturing one."
)

DATA_SIGNATURE = "8752ff2bce741317"

LEAD = """
<p class="lead">Twenty of forty games are in the books for every roster
&mdash; the actual midpoint of the 20-week regular season &mdash; and the
finding that framed the quarter report has only hardened. At the quarter mark,
nine of ten teams were scoring under their own preseason forecast. Twenty
games in, it's all ten.</p>

<p>The biggest mover is the team that was supposed to be proving the opposite
point. Nolan was the only team in the league beating its own forecast at the
quarter mark, up <strong>+9.5</strong> combined. Twenty games in, Nolan is
<strong>&minus;35.2</strong> &mdash; the single largest swing of any team in
the league &mdash; after Jaren Jackson Jr.'s <strong>&minus;15.34</strong>
became the worst miss on the roster. Nolan is 13-7 anyway. The forecast just
caught up with the record instead of the other way around.</p>

<p>CJ remains the flattest team in the league relative to expectation
(<strong>&minus;4.6</strong>, a tick worse than the &minus;4.0 it carried at
the quarter mark) and has turned that into a share of the league's best
record and the best point differential in the league, comfortably clear of
the field. Christian/Mitch still owns the worst net in the league
(<strong>&minus;61.0</strong>, worse than the &minus;57.9 it carried at week
8) despite climbing from 6-8 to 9-11. Nobody is above water. Some teams are
just closer to the surface than others.</p>
"""

STANDINGS = """
<p class="lead">The headline comparison this time is win-now roster talent,
not the rookie class. Our Lock-In power model's <strong>roster_score</strong>
values every rostered player at his weekly ceiling and sums the best 16 on
the roster &mdash; a read on the whole roster as it stands today, not this
year's draft picks. Set against actual wins, it comes out to <strong>r =
+0.4689</strong> &mdash; a real, moderate signal, and by a wide margin the
strongest link between any grade we've run this season and the actual
standings. <strong>Schommer</strong> owns the single best win-now roster in
the league (<strong>90.6</strong>) and is <strong>11-9</strong>.
<strong>Kaleb</strong>, who's spent the year near the bottom of nearly every
column, now owns the single worst win-now roster score in the league too
(<strong>42.5</strong>) at <strong>7-13</strong>. Twenty games in, roster
talent is finally explaining more of who's winning than the rookie class
ever did &mdash; just not perfectly.</p>

<p style="font-size:0.8rem;color:var(--text-3);font-style:italic;">Aside, for
the record: the 2026-draft-grade-to-wins correlation we led with at the
quarter mark (r = &minus;0.002) has drifted to <strong>r =
&minus;0.0584</strong>. Still statistically nothing &mdash; but that was never
much of a finding to begin with. This is a dynasty league, so the 2026 grade
measures only this year's incoming rookie class; as expected in a dynasty
format, this year's rookie class isn't moving the needle on 2026 record,
since the established vets already on the roster do most of the heavy
lifting in their first season.</p>

<p><strong>Christian/Mitch</strong>'s A+ (91.8) sits at <strong>9-11</strong>,
up three wins since the quarter report (6-8 to 9-11), and still dead last in
production-versus-projection (<strong>&minus;61.0</strong>) despite the
league's best draft grade on paper. The two teams that bookended the draft board
at the quarter mark are still, by this report's more honest measure,
bookending the league too.</p>

<p><strong>Peter</strong> is outscoring the entire league:
<strong>5050.5</strong> points for, the most of any roster, good for a share
of the league's best record at <strong>14-6</strong> (tied with CJ). His
win-now roster score (<strong>51.4</strong>) is back of the pack, seventh in
the league &mdash; the one real outlier against a correlation that otherwise
holds up, a record this good from a roster the model likes this little. He
also carries one of the league's deeper nets in the red, the fourth-worst
(<strong>&minus;50.6</strong>) and, same as the quarter report, not one
qualifying overperformer. Alperen &#350;eng&uuml;n's +5.54 is still the best
mark on the roster.</p>

<p>And <strong>Logan</strong>, in the bottom half of nearly every column that
matters, has quietly allowed fewer points than anyone in the league
(<strong>4345.5</strong>) while scoring near the bottom of the league too.
The league's worst offense belongs to <strong>Kaleb</strong> (4417.5, 7-13);
its stingiest defense belongs to a team that's itself just 8-12. Points
allowed and the standings are not telling the same story either.</p>
"""

# --------------------------------------------------------------- team cards
# "take" = the card's prose. Over/under player rows are rendered from the fact
# packet, not written here, so the numbers on the page cannot drift from it.
TEAMS = {
    "Nolan": """
<p class="lead">The reversal of the season. Fourteen games ago Nolan was the
only team in the league beating its own forecast. Twenty games in, nobody
is above water, and Nolan's own swing is the largest of any team in the
league. Jaren Jackson Jr. has played just 11 games and produced
<strong>24.21</strong> fantasy points a night against a <strong>39.55</strong>
projection &mdash; a 15.34-point hole that alone outweighs almost everything
else on this roster going right.</p>
<p>Victor Wembanyama is still the headline: <strong>72.57</strong> a game
against a <strong>61.30</strong> projection, still the highest actual output
of any player in this league. Davion Mitchell is right behind at
<strong>+11.38</strong> (<strong>38.53</strong> vs <strong>27.15</strong>)
across 31 games, and Franz Wagner has joined the overperformer column at
<strong>+6.98</strong> (<strong>47.23</strong> vs <strong>40.25</strong>).</p>
<p>Everywhere else has cooled. Kevin Porter Jr. (&minus;9.31), John Collins
(&minus;8.32, over a full 31 games) and Darius Garland (&minus;7.40) are all
underwater, and Tyrese Haliburton (8 games) and Cason Wallace (3 games),
both still listed <strong>Out</strong>, remain largely unseen. Nolan is
<strong>13-7</strong> anyway, still firmly in the league's top tier.</p>
""",
    "CJ": """
<p class="lead">Still the flattest roster in the league relative to
expectation, and now with a share of the league's best record to show for
it. Fourteen wins, the best point differential in the league at
<strong>+335.0</strong> &mdash; comfortably clear of the field &mdash; built
on a C&minus; draft grade.</p>
<p>Cedric Coward is the only player clearing the bar in either direction:
<strong>+6.28</strong> (<strong>37.23</strong> vs <strong>30.95</strong>)
over 33 games. Derrick White is the one real miss, <strong>&minus;6.04</strong>
(<strong>32.56</strong> vs <strong>38.60</strong>) across 29 games. Everyone
else on this roster is within six points of forecast &mdash; exactly the
profile of a team that hasn't needed a hero to win.</p>
<p>Jimmy Butler III and Shaedon Sharpe are both still at zero games played,
exactly as they were at the quarter mark &mdash; more weeks, zero more
appearances between them &mdash; and CJ hasn't needed either one.</p>
""",
    "Peter": """
<p class="lead"><strong>14-6</strong>, tied for the league's best record and
outscoring everyone (<strong>5050.5</strong>), and still not one player
beating his preseason projection by six points a game. Dyson Daniels
(<strong>+5.30</strong>) and Alperen &#350;eng&uuml;n (<strong>+5.54</strong>)
are the closest anyone on this roster gets.</p>
<p>The misses are a mixed bag since the quarter report. Zach Edey:
<strong>24.04</strong> against a <strong>37.20</strong> projection over 28
games (<strong>&minus;13.16</strong>) &mdash; actually a tighter gap than the
&minus;14.79 he carried at the quarter mark. Deandre Ayton:
<strong>11.76</strong> against <strong>24.90</strong> over 25 games
(<strong>&minus;13.14</strong>), also a little closer than his &minus;14.35
at the quarter mark &mdash; still a top pick producing less than half his
forecast, available all season. Reed Sheppard (&minus;9.06, worse than
&minus;7.06 at the quarter mark) and Allen Graves (&minus;7.27, a newly
qualifying miss) pile on.</p>
<p>Giannis Antetokounmpo is at <strong>59.64</strong> against a
<strong>65.85</strong> projection &mdash; still the fourth-highest actual
output in the league, behind Wembanyama, Jok&iacute;c and Don&#269;i&#263;,
the same order as the quarter report. A great player having a very good
season, on a team that's somehow still outscoring everyone anyway.</p>
""",
    "Noah": """
<p class="lead"><strong>12-8</strong>, propped up by the same names that
saved the quarter report. Yaxel Lendeborg, his own 1.10 rookie, is now tied
for the single biggest overperformer in the league: <strong>+14.03</strong>
(<strong>36.83</strong> vs <strong>22.80</strong>) across 32 games.</p>
<p>Ayo Dosunmu (<strong>+7.46</strong>) and Kyshawn George
(<strong>+7.42</strong>) round out a trio the preview filed under "depth at
best." The top of the roster is still the problem: Josh Giddey
(<strong>34.77</strong> vs <strong>45.80</strong>), Ivica Zubac
(<strong>30.59</strong> vs <strong>41.45</strong>), Trae Young
(<strong>&minus;7.97</strong> across 33 games) and Scoot Henderson &mdash;
acquired in April for a pick upgrade &mdash; still short of his forecast at
<strong>17.09</strong> against <strong>24.75</strong> over 32 games.</p>
<p>Kawhi Leonard (2 games, still <strong>Out</strong>) is the one real
unknown left on this roster.</p>
""",
    "Schommer": """
<p class="lead"><strong>11-9</strong>, and the damage keeps growing. Nikola
Jok&iacute;c is producing <strong>62.34</strong> against a
<strong>77.85</strong> projection &mdash; still the second-best actual output
in the league, and now a <strong>15.51</strong>-point hole, the third-largest
individual miss in the league this week, behind only Austin's Dejounte
Murray and Christian/Mitch's Andrew Wiggins.</p>
<p>Darius Acuff Jr., the 1.05 pick we graded a reach, keeps climbing:
<strong>39.80</strong> against a <strong>26.85</strong> projection
(<strong>+12.95</strong>) over 30 games, still the third-biggest
overperformer in the league. Ausar Thompson (<strong>+6.13</strong>) is the
only other player clearing the bar.</p>
<p>Santi Aldama (<strong>&minus;13.54</strong>), Brandon Ingram
(<strong>&minus;11.44</strong>, over just 14 games) and Josh Hart
(<strong>&minus;8.63</strong>) make up the rest of the damage. Payton
Pritchard &mdash; the preview's one instruction, "fix the point guard spot"
&mdash; is at <strong>25.84</strong> against a <strong>34.15</strong>
projection over 28 games. Still not fixed. Schommer has made zero trades this
season.</p>
""",
    "Christian/Mitch": """
<p class="lead">Up three wins since the quarter report &mdash; 6-8 to
<strong>9-11</strong> &mdash; and still carrying the worst production gap in
the league: 19 qualifying players a combined <strong>&minus;61.0</strong>
under projection, worse than the &minus;57.9 it carried at week 8. The A+
draft class isn't the problem on paper; the real players wearing it are.</p>
<p>Andrew Wiggins has gotten worse, not better: <strong>17.44</strong> against
a <strong>34.55</strong> projection (<strong>&minus;17.11</strong>) over 30
games, now the second-worst single miss in the league. Bobby Portis Jr.
(<strong>&minus;12.26</strong>) and Shai Gilgeous-Alexander &mdash; still a
top-ten real producer at <strong>48.97</strong>, but <strong>9.58</strong>
under his own forecast &mdash; pile on, with Collin Sexton
(<strong>&minus;7.15</strong>) behind them.</p>
<p>Anthony Davis is still the one preseason bet that's paying off
(<strong>53.07</strong> vs <strong>52.00</strong>). Moussa Diabat&eacute;
remains the name nobody wrote about: <strong>+7.10</strong>
(<strong>34.50</strong> vs <strong>27.40</strong>) on an offensive-rebounding
profile this format pays for.</p>
""",
    "Austin": """
<p class="lead">Still the cleanest diagnosis in the league, and it has only
gotten bleaker. Zero qualifying overperformers again &mdash; the best anyone
can point to is Isaiah Joe at <strong>+3.74</strong> (<strong>28.04</strong>
vs <strong>24.30</strong>), under the bar this report sets. Austin's players
have been available all season; they've just kept producing less than
forecast.</p>
<p>Dejounte Murray is now the single worst miss in the entire league:
<strong>22.84</strong> against a <strong>40.75</strong> projection, a
<strong>17.91</strong>-point hole across 18 games. De'Aaron Fox
(<strong>&minus;8.32</strong>), Amen Thompson (<strong>&minus;7.58</strong>)
and Ryan Rollins (<strong>&minus;7.19</strong>) round out a starting lineup
that is, at <strong>&minus;50.9</strong>, the worst in the league relative to
forecast. Austin has made no trades this season.</p>
""",
    "Kaleb": """
<p class="lead"><strong>7-13</strong>, but Kaleb finally has one player
clearing the bar: Cam Spencer, a waiver add, at <strong>34.35</strong> against
a <strong>27.50</strong> projection (<strong>+6.85</strong>) over 34 games
&mdash; the first qualifying overperformer this roster has had all season.</p>
<p>It isn't close to enough. Anfernee Simons (<strong>&minus;9.07</strong>),
Rudy Gobert (<strong>&minus;8.05</strong>) and Trey Murphy III
(<strong>&minus;7.83</strong>) are all still well under. And the December 6th
trade still hasn't paid off: Jalen Duren has played exactly one more game
(<strong>3</strong>, still listed <strong>Out</strong>) than he had when the
quarter report went to press, carrying a <strong>43.05</strong> projection
that remains almost entirely theoretical. Paolo Banchero (2 games), Mark
Williams (0) and Dereck Lively II (0, now <strong>DTD</strong>) round out four
players projected for 26-plus points a night with a combined
<strong>five</strong> games played between them, weeks later.</p>
""",
    "Logan": """
<p class="lead">The defending champion is <strong>8-12</strong>, up four wins
since the quarter report, but still allowing fewer points than any team in
the league (<strong>4345.5</strong>) while scoring near the bottom of the
league too. Anthony Edwards and Jalen Williams &mdash; the two pieces this
roster and the trade below were built around &mdash; have played
<strong>4</strong> games and <strong>3</strong> games respectively, exactly the
same as they had at the quarter mark. Neither has suited up since.</p>
<p>Scottie Barnes is still the bright spot, but has cooled just enough to
fall out of qualifying range: <strong>53.12</strong> against a
<strong>47.45</strong> projection (<strong>+5.67</strong>), under this
report's +6 bar for the first time. That makes Logan a zero-overperformer
team for the first time this season.</p>
<p>Keegan Murray (<strong>&minus;12.09</strong>, over just 17 games), Gui
Santos (<strong>&minus;10.40</strong>) and Egor D&euml;min
(<strong>&minus;8.45</strong>) make up the rest of the collapse. Kevin Durant
is <strong>7.34</strong> under across 31 games. The preview's warning about
defending a title with no 2026 draft capital hasn't gotten any less true.</p>
""",
    "Schu": """
<p class="lead"><strong>4-16</strong>, last place, and still the
second-closest roster to its own forecast in the entire league
(<strong>&minus;7.9</strong>, behind only CJ). The tank keeps working exactly
as advertised: Cooper Flagg is now at <strong>59.37</strong> against a
<strong>45.35</strong> projection, a <strong>14.02</strong>-point
overperformance that's grown since the quarter report and ties Yaxel
Lendeborg for the single biggest miss, in either direction, in the league.</p>
<p>AJ Dybantsa (<strong>+7.61</strong>) and Jeremiah Fears
(<strong>+6.50</strong>) are both still clearing the bar too &mdash; one of
the deepest clusters of over-projection young talent in the league, tied
with Nolan and Noah at three qualifying overperformers, for a second straight
report.</p>
<p>The veterans Schu keeps collecting remain the drag, though less of one than
they looked at the quarter mark. Evan Mobley is at <strong>37.09</strong>
against a <strong>46.85</strong> projection (<strong>&minus;9.76</strong>).
Jalen Johnson is <strong>8.29</strong> under. Kyrie Irving, Damian Lillard,
Miles Bridges and Mikal Bridges are all within six points of their own
projections now &mdash; none of them qualifies as a miss by this report's own
bar, about as clean a verdict as a five-player, two-first-round-pick trade
gets this early. Chet Holmgren (3 games, still <strong>Out</strong>) is the
one true unknown left on this roster.</p>
""",
}

TEAM_HONESTY_NOTE = {
    "Peter": "No qualifying overperformer. Best mark: &#350;eng&uuml;n, +5.54.",
    "Austin": "No qualifying overperformer. Best mark: Isaiah Joe, +3.74 (21 games).",
    "Logan": "No qualifying overperformer. Best mark: Scottie Barnes, +5.67 — just under the bar.",
}

# ------------------------------------------------------------------- trades
# keyed by the trade's `created` epoch-ms so a re-ordering can't mismatch copy
# — the same six trades as quarter-report.html, re-graded with a bigger sample.
TRADES = {
    1777399942596: """
<p>Still hasn't worked, six games more than it hadn't at the quarter mark.
Scoot Henderson has played <strong>32</strong> of Noah's games this season at
<strong>17.09</strong> fantasy points a night against a <strong>24.75</strong>
preseason projection &mdash; the gap has actually narrowed slightly since the
quarter report (&minus;8.20 then, &minus;7.66 now), not widened.
<strong>The signal:</strong> Noah's swing on a young guard still hasn't
produced much, but it's inching closer, and Noah is 12-8 despite it rather
than because of it. Schu, now 4-16, is exactly where a team that gave up only
a body for pick position should expect to be.</p>
""",
    1782852815919: """
<p>Jaime Jaquez Jr. is at <strong>26.70</strong> per game against a
<strong>31.15</strong> projection (<strong>&minus;4.45</strong>) across 24
games &mdash; a cleaner trade in hindsight than it looked at the quarter mark,
since the gap has actually narrowed as he's played more. It still hasn't
mattered much either way: Nolan is <strong>13-7</strong>, in the thick of the
league's top tier, with or without him. <strong>The signal:</strong> same as
it was &mdash; a footnote, not a cause, for one of the best teams in the
league.</p>
""",
    1783558340308: """
<p>No players, so no numbers to re-run on this trade itself &mdash; only the
standings behind it. Noah is <strong>12-8</strong> and still carrying one of
the league's larger starting-lineup gaps (<strong>&minus;38.0</strong>);
Peter is <strong>14-6</strong>, the league's highest-scoring team and tied for
its best record, with one of the league's deeper nets in the red
(<strong>&minus;50.6</strong>). <strong>The signal:</strong> neither pure-picks
approach has definitively outperformed the other &mdash; both teams are still
searching for the production the picks were supposed to buy time toward.</p>
""",
    1792532200812: """
<p>LeBron James is producing <strong>42.39</strong> fantasy points a game
over 24 games against a <strong>46.10</strong> projection
(<strong>&minus;3.71</strong>) &mdash; a tighter gap than the
<strong>&minus;4.19</strong> he carried at the quarter mark, still real,
useful output for a 4-16 team. RJ Barrett is at <strong>32.16</strong> against
a <strong>36.10</strong> projection (<strong>&minus;3.94</strong>) over 22
games for Noah &mdash; a wider gap than the <strong>&minus;1.06</strong> he
carried at the quarter mark. <strong>The signal:</strong> Barrett has drifted
further under water since week 8; LeBron has actually tightened his gap.
Neither has changed who actually won the deal.</p>
""",
    1793647417595: """
<p>Still Peter's best player trade of the season. Dyson Daniels is at
<strong>41.90</strong> per game against a <strong>36.60</strong> projection
(<strong>+5.30</strong>) over 31 games &mdash; one of only two players on
Peter's roster within shouting distance of this report's +6 bar, and the
closest anyone gets. Khaman Maluach has no preseason projection to be measured
against (<strong>21.47</strong> a night and counting). DeMar DeRozan, the
third player in the deal, is no longer rostered anywhere in the league.
<strong>The signal:</strong> Fred VanVleet is modestly over for Schu
(<strong>+1.05</strong>); Jaylen Brown has since moved again &mdash; see
below.</p>
""",
    1796591789116: """
<p>Still too lopsided to defend on the numbers, a bigger sample in. Kaleb
received Jaylen Brown, who is at <strong>34.70</strong> against a
<strong>37.55</strong> projection (<strong>&minus;2.85</strong>) over 21
games, and Jalen Duren, who has played exactly <strong>one more game</strong>
(3, still listed <strong>Out</strong>) than he had when the quarter report
went to press, still carrying the highest unmet projection on the roster
(<strong>43.05</strong>). <strong>The signal from the other side:</strong>
Schu's half has actually held up better than it looked at the time &mdash;
Kyrie Irving (<strong>&minus;2.68</strong>), Damian Lillard
(<strong>&minus;3.25</strong>), Miles Bridges (<strong>&minus;0.45</strong>)
and Mikal Bridges (<strong>&minus;4.60</strong>) are all within six points of
their own forecasts now, and only Evan Mobley
(<strong>&minus;9.76</strong>) is a real miss. Kaleb is 7-13. Schu is 4-16 and
still holding two future first-round picks for the trouble.</p>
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
     "Doubled down and then some. Wembanyama is at <strong>72.57</strong> "
     "against a <strong>61.30</strong> projection &mdash; still the highest "
     "actual output in the league &mdash; but the quarter report's momentum "
     "reversed hard: Jaren Jackson Jr. (11 games, <strong>&minus;15.34</strong>) "
     "turned Nolan from the league's only team above projection into one of "
     "its worst (<strong>&minus;35.2</strong>). Nolan is 13-7 anyway."),
    ("Schommer", "A",
     "&ldquo;Fix the point guard spot and this team's ceiling is as high as "
     "anyone's.&rdquo;",
     "Still unfixed. Payton Pritchard is at <strong>25.84</strong> against a "
     "<strong>34.15</strong> projection over 28 games. Schommer has made zero "
     "trades all season and is 11-9, with one of the league's biggest "
     "individual misses this week: Jok&iacute;c at <strong>62.34</strong> "
     "against a <strong>77.85</strong> projection."),
    ("Schu", "A",
     "&ldquo;The tank worked. Now comes the part where the picks actually have "
     "to hit.&rdquo;",
     "They're hitting harder. Cooper Flagg is <strong>+14.02</strong> over "
     "projection, AJ Dybantsa <strong>+7.61</strong>, Jeremiah Fears "
     "<strong>+6.50</strong> &mdash; one of the deepest over-projection young "
     "cores in the league for a second straight report. It has produced four "
     "wins in twenty games. Both halves of that sentence are still the "
     "point."),
    ("Logan", "B",
     "&ldquo;Repeat or reload &mdash; and reload isn't really an option this "
     "year.&rdquo;",
     "The risk was undersold, not overstated. Anthony Edwards (4 games) and "
     "Jalen Williams (3 games) have each played exactly as many games as they "
     "had at the quarter mark &mdash; zero more, both still &ldquo;Out.&rdquo; "
     "Logan is 8-12, has the league's lowest points allowed (4345.5), and "
     "still hasn't gotten either of its two best players back."),
    ("Peter", "B-",
     "&ldquo;Giannis might be the single most dominant format fit in the whole "
     "league.&rdquo;",
     "Still not quite &mdash; Giannis is at <strong>59.64</strong> against a "
     "<strong>65.85</strong> projection, the fourth-highest actual output in "
     "the league behind Wembanyama, Jok&iacute;c and Don&#269;i&#263;, the "
     "same order as the quarter report. Peter is 14-6, tied for the league's "
     "best record and outscoring everyone, and, again, not one player beating "
     "projection by six or more."),
    ("Christian/Mitch", "C",
     "&ldquo;SGA and AD are still good enough to answer &lsquo;retool or "
     "rebuild?&rsquo; with retool.&rdquo;",
     "Half credit, same as before. Anthony Davis is still holding up "
     "(<strong>53.07</strong> vs <strong>52.00</strong>). Shai "
     "Gilgeous-Alexander is still not (<strong>48.97</strong> vs "
     "<strong>58.55</strong>, <strong>&minus;9.58</strong>). The team has "
     "climbed to 9-11 but still owns the worst production gap in the league "
     "(<strong>&minus;61.0</strong>, worse than it was at week 8)."),
    ("CJ", "D",
     "&ldquo;The foundation is there. The house hasn't been built yet.&rdquo;",
     "The house has a second floor now. CJ is tied for the league's best "
     "record (14-6) with the best point differential in the league "
     "(<strong>+335.0</strong>), comfortably clear of the field &mdash; still "
     "on the league's second-worst draft grade, still without a single "
     "enormous overperformance to point to. Jimmy Butler III and Shaedon "
     "Sharpe remain at zero games played between them, exactly as they were "
     "at the quarter mark."),
]
