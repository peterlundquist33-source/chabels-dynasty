#!/usr/bin/env python3
"""Chabels Dynasty — "Quarter Season Report" page builder.

Builds data/quarter-report.json (the audited fact packet) and writes
quarter-report.html, a standalone week-8 check-in against the preseason
preview (preview.html) and the 2026 rookie draft grades (grades.html).

WHAT IT COMPARES
----------------
For every player on every current roster we line up two per-game fantasy
point numbers in the league's OWN scoring (data/league.json scoring_settings):

  PROJECTED  data/projections-preseason-2026.json — Hashtag Basketball 2026-27
             points-league per-game projections (updated 5 Sep 2026, preseason,
             top 200), PINNED. This is deliberately NOT data/projections.json:
             as of 28 Dec 2026 that file is refreshed to current in-season
             data for tools/power.py's win-now roster_score, which would make
             an "actual vs. projected" drift story meaningless (for most
             players "projected" would just be their own current-season pace,
             so actual - projected collapses to ~0 by construction). Quarter/
             half-season reports need a projection fixed BEFORE the season
             started so drift from it is a real signal over time — hence the
             separate pinned snapshot. See data/projections.json's own
             "source" string for the refresh/paywall history.
             Recomputed here from the raw per-game categories, NOT read off
             the file's own `total` field, so the formula is visible and
             auditable (the two agree to ~0.15 pt, pure display rounding).

  ACTUAL     Sleeper /stats/nba/regular/2026 season AGGREGATE totals divided
             by `gp` — REAL results so far this season, not projections.
             Reused via tools/roulette_data.season_player_stats(); see the
             comments at the top of that file for why the season-aggregate
             endpoint is used instead of the per-week one (the per-week
             endpoint is indexed by game-day, not by fantasy week).

Scoring: pts 1 / reb(treb) 1 / oreb +0.5 / ast 2 / stl 4 / blk 4 / tpm 1 /
fgm 2 / fga -1 / ftm 1 / fta -1 / to -2 / dd 5 / td 10. The two 40/50-point
game bonuses in league.json are per-GAME events and cannot be applied to a
per-game AVERAGE line, so they are excluded from both sides equally.

GUARDRAILS (so no claim rests on noise)
---------------------------------------
  * a player must appear in BOTH sources to be compared at all;
  * MIN_GP games played before any per-game actual is quoted;
  * overperformers need a real production floor (MIN_ACT_FOR_OVER) so a
    deep bench flier beating a tiny projection isn't "news";
  * underperformers need a real preseason expectation (MIN_PROJ_FOR_UNDER);
  * players under MIN_GP are reported separately as AVAILABILITY cases —
    "hasn't played" is a different story from "playing badly", and the page
    says so instead of scoring them as underperformers.

  python3 tools/quarter_report.py          # build data + page
  python3 tools/quarter_report.py --data    # rebuild the fact packet only
"""
import json
import pathlib
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))
import power            # noqa: E402  (VOICE + claude())
import roulette_data    # noqa: E402  (season_player_stats())

SEASON = 2026

# --- thresholds, all in fantasy points per game unless noted -------------
MIN_GP = 10                 # games played before we quote a per-game actual
MIN_ACT_FOR_OVER = 24.0     # an overperformer has to actually be productive
MIN_PROJ_FOR_UNDER = 22.0   # an underperformer had to be expected to matter
EDGE = 6.0                  # minimum |actual - projected| to call it out


# ------------------------------------------------------------------ scoring
# straight from data/league.json's scoring_settings; `treb` is the projections
# /Sleeper spelling of league.json's `reb`.
def scoring_from_league(lg):
    s = lg["scoring_settings"]
    return {"pts": s["pts"], "treb": s["reb"], "oreb": s["oreb"], "ast": s["ast"],
            "stl": s["stl"], "blk": s["blk"], "tpm": s["tpm"], "fgm": s["fgm"],
            "fga": s["fga"], "ftm": s["ftm"], "fta": s["fta"], "to": s["to"],
            "dd": s["dd"], "td": s["td"]}


def fp_per_game(line, scoring):
    """Per-game stat line -> per-game fantasy points in Chabels scoring."""
    return round(sum(float(line.get(k) or 0) * w for k, w in scoring.items()), 2)


def fp_terms(line, scoring):
    """Same, but every term kept — this is what the check script prints."""
    return [(k, float(line.get(k) or 0), w, round(float(line.get(k) or 0) * w, 3))
            for k, w in scoring.items()]


# ------------------------------------------------------------- name matching
SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}


def norm(name):
    """Fold diacritics/punctuation/suffixes so 'Nikola Jokić' == 'Nikola Jokic'
    and 'Jaime Jaquez Jr.' == 'Jaime Jaquez'."""
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("'", "").replace("-", " ").replace(".", " ")
    parts = [p for p in s.split() if p and p not in SUFFIXES]
    return " ".join(parts)


# ------------------------------------------------------------------- loaders
def load(name):
    return json.loads((DATA / name).read_text())


def build():
    league = load("league.json")
    scoring = scoring_from_league(league)
    standings = load("standings.json")
    rosters = load("rosters.json")
    projections = load("projections-preseason-2026.json")
    players = load("players.json")
    transactions = load("transactions.json")
    power_board = load("power.json")

    # ---- projected per-game FP, recomputed from the raw categories ----
    proj = {}
    for p in projections["players"]:
        proj[norm(p["name"])] = {
            "name": p["name"], "team": p.get("team"), "line": p,
            "fp": fp_per_game(p, scoring), "file_total": p.get("total"),
            "proj_gp": p.get("gp"),
        }

    # ---- real per-game FP so far this season, from Sleeper ----
    print(f"fetching REAL {SEASON} season-aggregate stats from Sleeper ...")
    raw = roulette_data.season_player_stats(SEASON)
    print(f"  {len(raw)} players with gp > 0")
    actual = {pid: {"line": s, "fp": fp_per_game(s, scoring), "gp": s["gp"]}
              for pid, s in raw.items()}

    # ---- per-team player tables ----
    rec_by_name = {r["name"]: r for r in standings["rows"]}
    lineups = {b["name"]: b for b in power_board["board"]}

    teams = []
    for r in rosters["rosters"]:
        rows = []
        for p in r["players"]:
            pid, nm = p["id"], p["name"]
            pr = proj.get(norm(nm))
            ac = actual.get(pid)
            rows.append({
                "id": pid, "name": nm, "pos": p.get("pos"),
                "team": p.get("team"), "injury": p.get("injury"),
                "proj_fp": pr["fp"] if pr else None,
                "proj_name": pr["name"] if pr else None,
                "proj_gp": pr["proj_gp"] if pr else None,
                "act_fp": ac["fp"] if ac else None,
                "gp": ac["gp"] if ac else 0,
                "delta": round(ac["fp"] - pr["fp"], 2) if (pr and ac) else None,
            })

        comparable = [x for x in rows if x["proj_fp"] is not None
                      and x["act_fp"] is not None and x["gp"] >= MIN_GP]
        over = sorted([x for x in comparable
                       if x["delta"] >= EDGE and x["act_fp"] >= MIN_ACT_FOR_OVER],
                      key=lambda x: -x["delta"])
        under = sorted([x for x in comparable
                        if x["delta"] <= -EDGE and x["proj_fp"] >= MIN_PROJ_FOR_UNDER],
                       key=lambda x: x["delta"])
        # ghosts: real preseason expectation, but barely/never on the floor
        ghosts = sorted([x for x in rows if x["proj_fp"] is not None
                         and x["proj_fp"] >= MIN_PROJ_FOR_UNDER and x["gp"] < MIN_GP],
                        key=lambda x: -x["proj_fp"])

        row = rec_by_name[r["name"]]
        lu = lineups.get(r["name"], {})
        teams.append({
            "roster_id": r["roster_id"], "name": r["name"], "handle": r["handle"],
            "wins": row["wins"], "losses": row["losses"],
            "pf": row["pf"], "pa": row["pa"],
            "record": f"{row['wins']}-{row['losses']}",
            "power_rank": lu.get("rank"), "gaps": lu.get("gaps") or [],
            "lineup": [{"slot": s["slot"], "name": s["name"]} for s in (lu.get("lineup") or [])],
            "players": rows, "comparable": len(comparable),
            "over": over[:4], "under": under[:4], "ghosts": ghosts[:4],
        })
    teams.sort(key=lambda t: (-t["wins"], t["losses"], -t["pf"]))

    # ---- trades: THIS SEASON ONLY ----
    all_trades = transactions["trades"]
    season_trades = [t for t in all_trades if t.get("season") == SEASON]
    pname = {pid: v["name"] for pid, v in players.items()}
    trades = []
    for t in sorted(season_trades, key=lambda t: t["created"]):
        trades.append({
            "created": t["created"], "week": t.get("week"),
            "parties": t["parties"],
            "receives": {who: {
                "players": [{"id": pid, "name": pname.get(pid, f"Player {pid}")}
                            for pid in side["players"]],
                "picks": list(side["picks"]),
            } for who, side in t["receives"].items()},
        })

    packet = {
        "season": SEASON, "week": league["week"],
        "games_per_team": power_board.get("games_per_team"),
        "scoring": scoring,
        "thresholds": {"MIN_GP": MIN_GP, "MIN_ACT_FOR_OVER": MIN_ACT_FOR_OVER,
                       "MIN_PROJ_FOR_UNDER": MIN_PROJ_FOR_UNDER, "EDGE": EDGE},
        "proj_source": projections["source"], "proj_as_of": projections["as_of"],
        "act_source": f"Sleeper /stats/nba/regular/{SEASON} season aggregate / gp",
        "trade_counts": {"all_seasons": len(all_trades),
                         "this_season": len(season_trades)},
        "teams": teams, "trades": trades,
    }
    return packet


DRAFT_GRADES = {  # from grades.html — 2026 ROOKIE CLASS grades, not roster grades
    "Christian/Mitch": ("A+", 91.8), "Peter": ("B+", 70.4),
    "Schommer": ("B+", 70.3), "Austin": ("B+", 68.8), "Schu": ("B+", 66.0),
    "Nolan": ("B-", 52.5), "Noah": ("B-", 50.5), "Kaleb": ("C", 36.8),
    "CJ": ("C-", 32.2), "Logan": ("D+", 20.6),
}

# ------------------------------------------------------------------- the page

HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Quarter Season Report &mdash; Chabels Dynasty</title>
  <meta name="description" content="Fourteen games into the 2026-27 Chabels Dynasty season: every team's real over- and underperformers measured against their preseason projections, all six trades of the season graded, and the preseason preview held to account.">
  <meta name="theme-color" content="#0b0d12">
  <link rel="icon" href="favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="css/style.css?v=20261202a">
<style>
.qr-grid{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-top:1.5rem;}
@media(max-width:820px){.qr-grid{grid-template-columns:1fr;}}
.qr-card{background:var(--surface);border:var(--hair);border-radius:14px;padding:1rem 1.1rem;}
.qr-head{display:flex;align-items:baseline;gap:0.6rem;flex-wrap:wrap;margin-bottom:0.15rem;}
.qr-team{flex:1;font-family:var(--font-display);font-size:1.3rem;font-weight:700;color:var(--text);}
.qr-rec{font-family:var(--font-mono);font-size:0.9rem;font-weight:600;color:var(--accent-bright);}
.qr-meta{font-size:0.68rem;color:var(--text-3);font-family:var(--font-mono);letter-spacing:0.03em;margin-bottom:0.8rem;}
.qr-meta b{color:var(--text-2);}
.qr-ledger{margin:0.9rem 0 0.2rem;border-top:1px dashed var(--surface-3);padding-top:0.7rem;}
.qr-ledger-h{font-size:0.62rem;text-transform:uppercase;letter-spacing:0.09em;color:var(--text-3);margin-bottom:0.35rem;}
.qr-ledger-h.pos{color:var(--pos);} .qr-ledger-h.neg{color:var(--neg);}
.qr-row{display:flex;align-items:baseline;gap:0.5rem;font-size:0.76rem;padding:0.2rem 0;border-bottom:1px solid rgba(43,49,61,.5);}
.qr-row:last-child{border-bottom:0;}
.qr-row .nm{flex:1;color:var(--text);min-width:9rem;}
.qr-row .num{font-family:var(--font-mono);font-size:0.72rem;color:var(--text-2);white-space:nowrap;}
.qr-row .d{font-family:var(--font-mono);font-size:0.72rem;font-weight:600;white-space:nowrap;min-width:3.6rem;text-align:right;}
.qr-row .d.pos{color:var(--pos);} .qr-row .d.neg{color:var(--neg);}
.qr-none{font-size:0.74rem;color:var(--text-3);font-style:italic;padding:0.2rem 0;}
.qr-trade{background:var(--surface);border:var(--hair);border-left:2px solid var(--accent);border-radius:var(--r);padding:1.1rem 1.3rem;margin-bottom:1rem;}
.qr-trade-h{display:flex;align-items:baseline;gap:0.7rem;flex-wrap:wrap;margin-bottom:0.2rem;}
.qr-trade-n{font-family:var(--font-mono);font-size:0.7rem;color:var(--accent);letter-spacing:0.08em;}
.qr-trade-t{font-family:var(--font-display);font-size:1.15rem;font-weight:600;color:var(--text);flex:1;}
.qr-trade-d{font-family:var(--font-mono);font-size:0.68rem;color:var(--text-3);}
.qr-sides{display:grid;grid-template-columns:1fr 1fr;gap:0.8rem;margin:0.8rem 0;}
@media(max-width:720px){.qr-sides{grid-template-columns:1fr;}}
.qr-side{background:var(--bg-2);border:var(--hair);border-radius:var(--r-sm);padding:0.7rem 0.85rem;}
.qr-side-h{font-size:0.66rem;text-transform:uppercase;letter-spacing:0.08em;color:var(--text-3);margin-bottom:0.4rem;}
.qr-side-h b{color:var(--accent-bright);text-transform:none;letter-spacing:0.02em;font-size:0.85rem;}
.qr-asset{font-size:0.76rem;color:var(--text-2);padding:0.12rem 0;}
.qr-asset .pick{font-family:var(--font-mono);font-size:0.7rem;color:var(--text-3);}
.qr-asset .now{font-family:var(--font-mono);font-size:0.68rem;color:var(--text-3);}
.qr-rc{width:100%;}
.qr-rc .verdict{font-family:var(--font-display);font-size:1.5rem;font-weight:700;line-height:1;}
.article-body{margin-top:0.75rem;font-size:0.82rem;line-height:1.6;color:var(--text-2);}
.article-body .lead{color:var(--text);font-size:0.88rem;margin-bottom:0.7rem;}
.article-body p{margin-bottom:0.7rem;}
.article-body p:last-child{margin-bottom:0;}
.qr-method{font-size:0.74rem;line-height:1.6;color:var(--text-3);}
.qr-method b{color:var(--text-2);}
.qr-method code{font-family:var(--font-mono);font-size:0.95em;color:var(--accent-bright);}
</style>
</head>
<body>

  <div id="site-nav"></div>

  <section class="page-header">
    <h1><span class="gold">QUARTER SEASON</span> REPORT</h1>
    <p>Week 8. Fourteen games played, twenty-six to go. Every roster measured
       against its own preseason projection &mdash; real numbers, not vibes.</p>
  </section>
"""

TAIL = """
  <div id="site-footer"></div>
  <script src="js/site.js?v=20261202a"></script>
</body>
</html>
"""


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def fmt_delta(d):
    cls = "pos" if d > 0 else "neg"
    return f'<span class="d {cls}">{d:+.2f}</span>'


def player_row(x):
    return (f'<div class="qr-row"><span class="nm">{esc(x["name"])}</span>'
            f'<span class="num">{x["act_fp"]:.2f} vs {x["proj_fp"]:.2f} proj '
            f'&middot; {int(x["gp"])} GP</span>{fmt_delta(x["delta"])}</div>')


def ghost_row(x):
    inj = f' &middot; {esc(x["injury"])}' if x.get("injury") else ""
    return (f'<div class="qr-row"><span class="nm">{esc(x["name"])}</span>'
            f'<span class="num">{int(x["gp"])} GP &middot; '
            f'{x["proj_fp"]:.2f} proj{inj}</span>'
            f'<span class="d neg">&mdash;</span></div>')


def render(pkt, copy):
    g = pkt["draft_grades"]
    out = [HEAD]

    # ---- the lead ----
    out.append('  <section class="section">\n'
               '    <h2 class="section-title">The Lead</h2>\n'
               '    <div class="gold-line"></div>\n'
               f'    <div class="article-body" style="max-width:74ch;">{copy.LEAD}</div>\n'
               '  </section>\n')

    # ---- standings check-in ----
    rows = []
    for i, t in enumerate(pkt["teams"], 1):
        gr = g[t["name"]]
        net = t["net_qualifying"]
        cls = "pos" if net > 0 else "neg"
        rows.append(
            f'<tr><td>{i}</td><td class="strong">{esc(t["name"])}</td>'
            f'<td>{t["record"]}</td><td>{t["pf"]:.1f}</td><td>{t["pa"]:.1f}</td>'
            f'<td>{t["pf"] - t["pa"]:+.1f}</td>'
            f'<td>{gr["grade"]} <span style="color:var(--text-3)">({gr["score"]})</span></td>'
            f'<td class="{cls}" style="color:var({"--pos" if net > 0 else "--neg"})">'
            f'{net:+.1f}</td></tr>')
    out.append(
        '  <section class="section">\n'
        '    <h2 class="section-title">Standings Check-In</h2>\n'
        '    <div class="gold-line"></div>\n'
        '    <p class="section-sub">Records and points straight from the league. '
        '<b>Grade</b> is that team\'s 2026 rookie-class grade from our own draft '
        'board. <b>Net vs proj</b> sums every qualifying player\'s per-game '
        'fantasy output minus his preseason projection &mdash; one number for '
        'how far a roster is from the season it was forecast to have.</p>\n'
        '    <div class="table-scroll"><table class="data-table">\n'
        '      <thead><tr><th>#</th><th>Team</th><th>Rec</th><th>PF</th>'
        '<th>PA</th><th>Diff</th><th>Draft grade</th><th>Net vs proj</th></tr></thead>\n'
        f'      <tbody>{"".join(rows)}</tbody>\n'
        '    </table></div>\n'
        f'    <div class="article-body" style="max-width:74ch;">{copy.STANDINGS}</div>\n'
        '  </section>\n')

    # ---- team by team ----
    cards = []
    for t in pkt["teams"]:
        gr = g[t["name"]]
        over, under, ghosts = t["over"], t["under"], t["ghosts"]
        note = copy.TEAM_HONESTY_NOTE.get(t["name"])
        ob = ("".join(player_row(x) for x in over) if over
              else f'<div class="qr-none">{note or "Nobody clears the bar."}</div>')
        ub = ("".join(player_row(x) for x in under) if under
              else '<div class="qr-none">Nothing worth calling out. Rare.</div>')
        gb = ("".join(ghost_row(x) for x in ghosts) if ghosts
              else '<div class="qr-none">None &mdash; every player with a 22+ '
                   'projection has played 10 or more games.</div>')
        cards.append(
            '    <div class="qr-card">\n'
            f'      <div class="qr-head"><div class="qr-team">{esc(t["name"])}</div>'
            f'<div class="qr-rec">{t["record"]}</div></div>\n'
            f'      <div class="qr-meta">PF <b>{t["pf"]:.1f}</b> &middot; '
            f'PA <b>{t["pa"]:.1f}</b> &middot; power <b>#{t["power_rank"]}</b> '
            f'&middot; draft grade <b>{gr["grade"]}</b> &middot; '
            f'net vs proj <b>{t["net_qualifying"]:+.1f}</b></div>\n'
            f'      <div class="article-body">{copy.TEAMS[t["name"]]}</div>\n'
            '      <div class="qr-ledger"><div class="qr-ledger-h pos">'
            'Beating the projection</div>'
            f'{ob}</div>\n'
            '      <div class="qr-ledger"><div class="qr-ledger-h neg">'
            'Missing the projection</div>'
            f'{ub}</div>\n'
            '      <div class="qr-ledger"><div class="qr-ledger-h">'
            'Projected to matter, hasn\'t played</div>'
            f'{gb}</div>\n'
            '    </div>\n')
    out.append(
        '  <section class="section">\n'
        '    <h2 class="section-title">Team by Team</h2>\n'
        '    <div class="gold-line"></div>\n'
        '    <p class="section-sub">Every number below is a real per-game '
        'fantasy average in this league\'s scoring, set against that player\'s '
        'preseason per-game projection in the same scoring. A player needs '
        f'{int(pkt["thresholds"]["MIN_GP"])} games played to appear at all; '
        'overperformers need a real production floor and underperformers a real '
        'preseason expectation, so nothing here rests on a four-game sample. '
        'Where a team has no standout, it says so.</p>\n'
        f'    <div class="qr-grid">\n{"".join(cards)}    </div>\n'
        '  </section>\n')

    # ---- trade desk ----
    tr_html = []
    for i, tr in enumerate(pkt["trades"], 1):
        sides = []
        for who in tr["parties"]:
            side = tr["receives"].get(who, {"players": [], "picks": []})
            assets = []
            for pl in side["players"]:
                loc = pl.get("now_on")
                now = (f' <span class="now">&mdash; now on {esc(loc)}</span>'
                       if loc else
                       ' <span class="now">&mdash; no longer rostered</span>')
                assets.append(f'<div class="qr-asset">{esc(pl["name"])}{now}</div>')
            for pk in side["picks"]:
                assets.append(f'<div class="qr-asset"><span class="pick">'
                              f'{esc(pk)}</span></div>')
            if not assets:
                assets.append('<div class="qr-asset"><span class="pick">'
                              'nothing</span></div>')
            sides.append('<div class="qr-side"><div class="qr-side-h">'
                         f'<b>{esc(who)}</b> receives</div>{"".join(assets)}</div>')
        tr_html.append(
            '    <div class="qr-trade">\n'
            f'      <div class="qr-trade-h"><span class="qr-trade-n">TRADE {i}/6</span>'
            f'<span class="qr-trade-t">{copy.TRADE_TITLES[tr["created"]]}</span>'
            f'<span class="qr-trade-d">{tr["date"]}</span></div>\n'
            f'      <div class="qr-sides">{"".join(sides)}</div>\n'
            f'      <div class="article-body">{copy.TRADES[tr["created"]]}</div>\n'
            '    </div>\n')
    out.append(
        '  <section class="section">\n'
        '    <h2 class="section-title">The Trade Desk</h2>\n'
        '    <div class="gold-line"></div>\n'
        f'    <p class="section-sub">All <b>{pkt["trade_counts"]["this_season"]}'
        f'</b> trades of the {pkt["season"]} season, oldest first. (The league\'s '
        f'all-time ledger runs to {pkt["trade_counts"]["all_seasons"]} trades '
        'across four seasons &mdash; these six are this year\'s.) '
        '<b>Schu is a party to five of the six.</b> Five teams &mdash; Schommer, '
        'CJ, Christian/Mitch, Austin and Logan &mdash; haven\'t made one.</p>\n'
        f'{"".join(tr_html)}'
        '  </section>\n')

    # ---- preview report card ----
    rc = []
    for team, verdict, claim, ruling in copy.REPORT_CARD:
        col = ("var(--pos)" if verdict.startswith("A")
               else "var(--accent-bright)" if verdict.startswith("B")
               else "var(--accent)" if verdict.startswith("C") else "var(--neg)")
        rc.append(
            f'<tr><td class="strong">{esc(team)}</td>'
            f'<td class="verdict" style="color:{col}">{verdict}</td>'
            f'<td style="color:var(--text-2)">{claim}</td>'
            f'<td style="color:var(--text-2)">{ruling}</td></tr>')
    out.append(
        '  <section class="section">\n'
        '    <h2 class="section-title">Preview Report Card</h2>\n'
        '    <div class="gold-line"></div>\n'
        '    <p class="section-sub">We published a '
        '<a href="preview.html" style="color:var(--accent-bright)">season '
        'preview</a> in the fall and closed every team\'s section with a verdict. '
        'Here are seven of them, graded against fourteen games of reality.</p>\n'
        '    <div class="table-scroll"><table class="data-table qr-rc">\n'
        '      <thead><tr><th>Team</th><th>Grade</th><th>What we said</th>'
        '<th>What happened</th></tr></thead>\n'
        f'      <tbody>{"".join(rc)}</tbody>\n'
        '    </table></div>\n'
        '  </section>\n')

    # ---- method ----
    out.append(
        '  <section class="section">\n'
        '    <h2 class="section-title">How This Was Measured</h2>\n'
        '    <div class="gold-line"></div>\n'
        '    <div class="qr-method" style="max-width:80ch;">\n'
        f'      <p><b>Actual</b> &mdash; {esc(pkt["act_source"])}. Real NBA '
        'regular-season totals through today, divided by games played. Not '
        'projections.</p>\n'
        f'      <p><b>Projected</b> &mdash; {esc(pkt["proj_as_of"])}, per game, '
        'recomputed here from the raw stat categories rather than read off a '
        'stored total, so the arithmetic is auditable.</p>\n'
        '      <p><b>Scoring</b> &mdash; this league\'s own settings applied '
        'identically to both sides: <code>PTS 1 &middot; REB 1 &middot; OREB '
        '+0.5 &middot; AST 2 &middot; STL 4 &middot; BLK 4 &middot; 3PM 1 '
        '&middot; FGM 2 &middot; FGA &minus;1 &middot; FTM 1 &middot; FTA '
        '&minus;1 &middot; TO &minus;2 &middot; DD 5 &middot; TD 10</code>. The '
        '40- and 50-point game bonuses are single-game events and cannot be '
        'applied to a per-game average, so they are excluded from both sides.</p>\n'
        f'      <p><b>Thresholds</b> &mdash; a player needs '
        f'{int(pkt["thresholds"]["MIN_GP"])} games played before any per-game '
        'number is quoted. To be called an overperformer he must also be '
        f'producing at least {pkt["thresholds"]["MIN_ACT_FOR_OVER"]:.0f} points a '
        'game; to be called an underperformer he must have been projected for at '
        f'least {pkt["thresholds"]["MIN_PROJ_FOR_UNDER"]:.0f}. Either way the gap '
        f'has to be at least {pkt["thresholds"]["EDGE"]:.0f} points a game. '
        'Players under the games-played line are listed separately &mdash; '
        'hasn\'t played is a different story from playing badly.</p>\n'
        f'      <p><b>Trades</b> &mdash; filtered to season {pkt["season"]}: '
        f'{pkt["trade_counts"]["this_season"]} trades, not the '
        f'{pkt["trade_counts"]["all_seasons"]} in the all-time ledger.</p>\n'
        '      <p>Every figure on this page is re-derived from source by '
        '<code>tools/check-quarter-report.py</code>.</p>\n'
        '    </div>\n'
        '  </section>\n')

    out.append(TAIL)
    return "".join(out)


def enrich(pkt):
    """Fields the page needs that are derived from the packet itself."""
    import datetime
    th = pkt["thresholds"]
    for t in pkt["teams"]:
        q = [x for x in t["players"]
             if x["delta"] is not None and x["gp"] >= th["MIN_GP"]]
        t["net_qualifying"] = round(sum(x["delta"] for x in q), 1)
        t["n_qualifying"] = len(q)
        lu = {s["name"] for s in t["lineup"]}
        ql = [x for x in q if x["name"] in lu]
        t["net_starters"] = round(sum(x["delta"] for x in ql), 1)
        t["n_starters_qualifying"] = len(ql)
    where = {x["name"]: t["name"] for t in pkt["teams"] for x in t["players"]}
    for tr in pkt["trades"]:
        tr["date"] = datetime.datetime.fromtimestamp(
            tr["created"] / 1000, datetime.UTC).strftime("%d %b %Y")
        for side in tr["receives"].values():
            for pl in side["players"]:
                pl["now_on"] = where.get(pl["name"])
    return pkt


def signature(pkt):
    """Hash of every claim-bearing fact, so copy can't drift from the data."""
    import hashlib
    facts = {
        "season": pkt["season"], "week": pkt["week"],
        "trades": pkt["trade_counts"],
        "teams": [[t["name"], t["record"], t["pf"], t["pa"], t["net_qualifying"],
                   [[x["name"], x["act_fp"], x["proj_fp"], x["gp"]]
                    for x in t["over"] + t["under"]],
                   [[x["name"], x["proj_fp"], x["gp"]] for x in t["ghosts"]]]
                  for t in pkt["teams"]],
        "trade_ids": [t["created"] for t in pkt["trades"]],
    }
    blob = json.dumps(facts, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def ai_copy(pkt):
    """Regenerate the prose through tools/power.py's claude() helper.

    Only used with --ai. Returns None (and says why) when the key is absent,
    so a failed call can never silently ship placeholder text.
    """
    import os
    import types
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("  ! ANTHROPIC_API_KEY is not set — cannot generate AI copy.")
        return None
    system = power.VOICE + quarter_report_copy.REPORT_VOICE_SUFFIX
    mod = types.SimpleNamespace(
        LEAD=None, STANDINGS=None, TEAMS={}, TRADES={},
        TRADE_TITLES=quarter_report_copy.TRADE_TITLES,
        TEAM_HONESTY_NOTE=quarter_report_copy.TEAM_HONESTY_NOTE,
        REPORT_CARD=quarter_report_copy.REPORT_CARD)

    def ask(label, facts, words):
        print(f"  claude: {label} ...")
        txt = power.claude(
            system,
            f"Write {words} for the Chabels Dynasty quarter-season report, "
            f"section: {label}. Output HTML paragraphs only (<p>...</p>, first "
            f"one class=\"lead\"), no headings, no markdown. Use ONLY these "
            f"facts — invent nothing, and quote numbers exactly as given:\n\n"
            + json.dumps(facts, indent=1), max_tokens=1400)
        if txt is None:
            raise SystemExit("Claude call failed — refusing to write the page "
                             "with missing copy.")
        return txt.strip()

    lean = {t["name"]: {k: t[k] for k in
                        ("record", "pf", "pa", "power_rank", "net_qualifying",
                         "over", "under", "ghosts")} for t in pkt["teams"]}
    mod.LEAD = ask("the lead", {"week": pkt["week"], "teams": lean,
                                "grades": pkt["draft_grades"]}, "3 paragraphs")
    mod.STANDINGS = ask("standings check-in",
                        {"teams": lean, "grades": pkt["draft_grades"]},
                        "4-5 paragraphs")
    for t in pkt["teams"]:
        mod.TEAMS[t["name"]] = ask(
            f"team card: {t['name']}",
            {"team": lean[t["name"]], "name": t["name"],
             "grade": pkt["draft_grades"][t["name"]]}, "2-3 paragraphs")
    for tr in pkt["trades"]:
        mod.TRADES[tr["created"]] = ask(
            f"trade {tr['date']}: {' / '.join(tr['parties'])}",
            {"trade": tr, "teams": {p: lean[p] for p in tr["parties"]}},
            "2 paragraphs")
    return mod


if __name__ == "__main__":
    import quarter_report_copy  # noqa: E402

    args = sys.argv[1:]
    pkt = build()
    pkt["draft_grades"] = {k: {"grade": v[0], "score": v[1]}
                           for k, v in DRAFT_GRADES.items()}
    pkt = enrich(pkt)
    pkt["signature"] = signature(pkt)
    (DATA / "quarter-report.json").write_text(json.dumps(pkt, indent=2) + "\n")
    print(f"wrote data/quarter-report.json  "
          f"({pkt['trade_counts']['this_season']} trades this season of "
          f"{pkt['trade_counts']['all_seasons']} all-time)  "
          f"signature={pkt['signature']}")

    if "--data" in args:
        sys.exit(0)

    copy = quarter_report_copy
    if "--ai" in args:
        gen = ai_copy(pkt)
        if gen is None:
            sys.exit("refusing to write the page: --ai requested but "
                     "ANTHROPIC_API_KEY is unavailable")
        copy = gen
    else:
        want = quarter_report_copy.DATA_SIGNATURE
        if want != pkt["signature"]:
            print(f"\n  !! STALE COPY: tools/quarter_report_copy.py was written "
                  f"against signature {want}, the data now hashes to "
                  f"{pkt['signature']}.\n     Re-check every number in the copy "
                  f"(tools/check-quarter-report.py), update it, then set "
                  f"DATA_SIGNATURE = \"{pkt['signature']}\".")
            sys.exit(1)

    (ROOT / "quarter-report.html").write_text(render(pkt, copy))
    print("wrote quarter-report.html")
