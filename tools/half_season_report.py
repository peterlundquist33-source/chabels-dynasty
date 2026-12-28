#!/usr/bin/env python3
"""Chabels Dynasty — "Half Season Report" page builder.

Builds data/half-season-report.json (the audited fact packet) and writes
half-season-report.html, the halfway-point check-in against the preseason
preview (preview.html) and the 2026 rookie draft grades (grades.html) — the
successor to quarter-report.html (now archived; see its own ARCHIVED banner).

WHY WEEK 10 IS THE HALFWAY POINT
---------------------------------
The Chabels regular season runs league weeks (legs) 1-20 before the playoffs
start at leg 21 (data/league.json's playoff_week_start, confirmed identical
across 2023/2024/2025/2026 — see tools/roulette_data.py's docstring). Twenty
regular-season weeks split exactly in half at week 10, which is also where
every roster's games-played count (18 of 40 team-games) splits closest to
50% of the 40-game regular season. quarter-report.html was filed at week 8
as a "quarter" in spirit, not literally games/4; half-season-report.html is
filed at the actual numerical midpoint of the 20-week schedule.

WHAT IT COMPARES
----------------
Identical methodology to tools/quarter_report.py — see that file's docstring
for the full breakdown. In short: for every rostered player we line up two
per-game fantasy point numbers in the league's OWN scoring (data/league.json
scoring_settings): PROJECTED (Hashtag Basketball preseason, PINNED at
data/projections-preseason-2026.json — see quarter_report.py's docstring for
why this is deliberately not the live-refreshed data/projections.json)
vs ACTUAL (Sleeper real-season aggregate / gp, via
tools/roulette_data.season_player_stats()). All of the build/enrich/signature
plumbing is reused directly from tools/quarter_report.py so the two reports
can never silently drift onto different arithmetic.

  python3 tools/half_season_report.py          # build data + page
  python3 tools/half_season_report.py --data    # rebuild the fact packet only
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))
import quarter_report as qr   # noqa: E402  (build/enrich/signature/esc/VOICE helpers)

SEASON = 2026

# ------------------------------------------------------------------- the page

HEAD = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Half Season Report &mdash; Chabels Dynasty</title>
  <meta name="description" content="The halfway point of the 2026-27 Chabels Dynasty season: every team's real over- and underperformers measured against their preseason projections, all six trades of the season re-graded, and the preseason preview held to account at week 11.">
  <meta name="theme-color" content="#0b0d12">
  <link rel="icon" href="favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="css/style.css?v=20261202a">
<style>
.hs-grid{display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-top:1.5rem;}
@media(max-width:820px){.hs-grid{grid-template-columns:1fr;}}
.hs-card{background:var(--surface);border:var(--hair);border-radius:14px;padding:1rem 1.1rem;}
.hs-head{display:flex;align-items:baseline;gap:0.6rem;flex-wrap:wrap;margin-bottom:0.15rem;}
.hs-team{flex:1;font-family:var(--font-display);font-size:1.3rem;font-weight:700;color:var(--text);}
.hs-rec{font-family:var(--font-mono);font-size:0.9rem;font-weight:600;color:var(--accent-bright);}
.hs-meta{font-size:0.68rem;color:var(--text-3);font-family:var(--font-mono);letter-spacing:0.03em;margin-bottom:0.8rem;}
.hs-meta b{color:var(--text-2);}
.hs-ledger{margin:0.9rem 0 0.2rem;border-top:1px dashed var(--surface-3);padding-top:0.7rem;}
.hs-ledger-h{font-size:0.62rem;text-transform:uppercase;letter-spacing:0.09em;color:var(--text-3);margin-bottom:0.35rem;}
.hs-ledger-h.pos{color:var(--pos);} .hs-ledger-h.neg{color:var(--neg);}
.hs-row{display:flex;align-items:baseline;gap:0.5rem;font-size:0.76rem;padding:0.2rem 0;border-bottom:1px solid rgba(43,49,61,.5);}
.hs-row:last-child{border-bottom:0;}
.hs-row .nm{flex:1;color:var(--text);min-width:9rem;}
.hs-row .num{font-family:var(--font-mono);font-size:0.72rem;color:var(--text-2);white-space:nowrap;}
.hs-row .d{font-family:var(--font-mono);font-size:0.72rem;font-weight:600;white-space:nowrap;min-width:3.6rem;text-align:right;}
.hs-row .d.pos{color:var(--pos);} .hs-row .d.neg{color:var(--neg);}
.hs-none{font-size:0.74rem;color:var(--text-3);font-style:italic;padding:0.2rem 0;}
.hs-trade{background:var(--surface);border:var(--hair);border-left:2px solid var(--accent);border-radius:var(--r);padding:1.1rem 1.3rem;margin-bottom:1rem;}
.hs-trade-h{display:flex;align-items:baseline;gap:0.7rem;flex-wrap:wrap;margin-bottom:0.2rem;}
.hs-trade-n{font-family:var(--font-mono);font-size:0.7rem;color:var(--accent);letter-spacing:0.08em;}
.hs-trade-t{font-family:var(--font-display);font-size:1.15rem;font-weight:600;color:var(--text);flex:1;}
.hs-trade-d{font-family:var(--font-mono);font-size:0.68rem;color:var(--text-3);}
.hs-sides{display:grid;grid-template-columns:1fr 1fr;gap:0.8rem;margin:0.8rem 0;}
@media(max-width:720px){.hs-sides{grid-template-columns:1fr;}}
.hs-side{background:var(--bg-2);border:var(--hair);border-radius:var(--r-sm);padding:0.7rem 0.85rem;}
.hs-side-h{font-size:0.66rem;text-transform:uppercase;letter-spacing:0.08em;color:var(--text-3);margin-bottom:0.4rem;}
.hs-side-h b{color:var(--accent-bright);text-transform:none;letter-spacing:0.02em;font-size:0.85rem;}
.hs-asset{font-size:0.76rem;color:var(--text-2);padding:0.12rem 0;}
.hs-asset .pick{font-family:var(--font-mono);font-size:0.7rem;color:var(--text-3);}
.hs-asset .now{font-family:var(--font-mono);font-size:0.68rem;color:var(--text-3);}
.hs-rc{width:100%;}
.hs-rc .verdict{font-family:var(--font-display);font-size:1.5rem;font-weight:700;line-height:1;}
.article-body{margin-top:0.75rem;font-size:0.82rem;line-height:1.6;color:var(--text-2);}
.article-body .lead{color:var(--text);font-size:0.88rem;margin-bottom:0.7rem;}
.article-body p{margin-bottom:0.7rem;}
.article-body p:last-child{margin-bottom:0;}
.hs-method{font-size:0.74rem;line-height:1.6;color:var(--text-3);}
.hs-method b{color:var(--text-2);}
.hs-method code{font-family:var(--font-mono);font-size:0.95em;color:var(--accent-bright);}
</style>
</head>
<body>

  <div id="site-nav"></div>

  <section class="page-header">
    <h1><span class="gold">HALF SEASON</span> REPORT</h1>
    <p>Week 11. Twenty games played, twenty to go &mdash; the actual
       midpoint of the 20-week regular season. Every roster measured against
       its own preseason projection again, now that the sample is six games
       larger than it was at the
       <a href="quarter-report.html" style="color:var(--gold-light);">quarter mark</a>.</p>
  </section>
"""

TAIL = """
  <div id="site-footer"></div>
  <script src="js/site.js?v=20261202a"></script>
</body>
</html>
"""


def player_row(x):
    """Same as quarter_report.player_row but scoped to this page's hs- CSS."""
    return (f'<div class="hs-row"><span class="nm">{qr.esc(x["name"])}</span>'
            f'<span class="num">{x["act_fp"]:.2f} vs {x["proj_fp"]:.2f} proj '
            f'&middot; {int(x["gp"])} GP</span>{qr.fmt_delta(x["delta"])}</div>')


def ghost_row(x):
    """Same as quarter_report.ghost_row but scoped to this page's hs- CSS."""
    inj = f' &middot; {qr.esc(x["injury"])}' if x.get("injury") else ""
    return (f'<div class="hs-row"><span class="nm">{qr.esc(x["name"])}</span>'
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
            f'<tr><td>{i}</td><td class="strong">{qr.esc(t["name"])}</td>'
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
              else f'<div class="hs-none">{note or "Nobody clears the bar."}</div>')
        ub = ("".join(player_row(x) for x in under) if under
              else '<div class="hs-none">Nothing worth calling out. Rare.</div>')
        gb = ("".join(ghost_row(x) for x in ghosts) if ghosts
              else '<div class="hs-none">None &mdash; every player with a 22+ '
                   'projection has played 10 or more games.</div>')
        cards.append(
            '    <div class="hs-card">\n'
            f'      <div class="hs-head"><div class="hs-team">{qr.esc(t["name"])}</div>'
            f'<div class="hs-rec">{t["record"]}</div></div>\n'
            f'      <div class="hs-meta">PF <b>{t["pf"]:.1f}</b> &middot; '
            f'PA <b>{t["pa"]:.1f}</b> &middot; power <b>#{t["power_rank"]}</b> '
            f'&middot; draft grade <b>{gr["grade"]}</b> &middot; '
            f'net vs proj <b>{t["net_qualifying"]:+.1f}</b></div>\n'
            f'      <div class="article-body">{copy.TEAMS[t["name"]]}</div>\n'
            '      <div class="hs-ledger"><div class="hs-ledger-h pos">'
            'Beating the projection</div>'
            f'{ob}</div>\n'
            '      <div class="hs-ledger"><div class="hs-ledger-h neg">'
            'Missing the projection</div>'
            f'{ub}</div>\n'
            '      <div class="hs-ledger"><div class="hs-ledger-h">'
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
        'preseason expectation, so nothing here rests on a short sample. '
        'Where a team has no standout, it says so.</p>\n'
        f'    <div class="hs-grid">\n{"".join(cards)}    </div>\n'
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
                now = (f' <span class="now">&mdash; now on {qr.esc(loc)}</span>'
                       if loc else
                       ' <span class="now">&mdash; no longer rostered</span>')
                assets.append(f'<div class="hs-asset">{qr.esc(pl["name"])}{now}</div>')
            for pk in side["picks"]:
                assets.append(f'<div class="hs-asset"><span class="pick">'
                              f'{qr.esc(pk)}</span></div>')
            if not assets:
                assets.append('<div class="hs-asset"><span class="pick">'
                              'nothing</span></div>')
            sides.append('<div class="hs-side"><div class="hs-side-h">'
                         f'<b>{qr.esc(who)}</b> receives</div>{"".join(assets)}</div>')
        tr_html.append(
            '    <div class="hs-trade">\n'
            f'      <div class="hs-trade-h"><span class="hs-trade-n">TRADE {i}/'
            f'{len(pkt["trades"])}</span>'
            f'<span class="hs-trade-t">{copy.TRADE_TITLES[tr["created"]]}</span>'
            f'<span class="hs-trade-d">{tr["date"]}</span></div>\n'
            f'      <div class="hs-sides">{"".join(sides)}</div>\n'
            f'      <div class="article-body">{copy.TRADES[tr["created"]]}</div>\n'
            '    </div>\n')
    out.append(
        '  <section class="section">\n'
        '    <h2 class="section-title">The Trade Desk</h2>\n'
        '    <div class="gold-line"></div>\n'
        f'    <p class="section-sub">All <b>{pkt["trade_counts"]["this_season"]}'
        f'</b> trades of the {pkt["season"]} season, oldest first &mdash; the '
        'same six trades as the quarter report, re-graded with twice the '
        'sample. (The league\'s all-time ledger runs to '
        f'{pkt["trade_counts"]["all_seasons"]} trades across four seasons.) '
        '<b>Schu is a party to five of the six.</b> Five teams &mdash; Schommer, '
        'CJ, Christian/Mitch, Austin and Logan &mdash; still haven\'t made one.</p>\n'
        f'{"".join(tr_html)}'
        '  </section>\n')

    # ---- preview report card ----
    rc = []
    for team, verdict, claim, ruling in copy.REPORT_CARD:
        col = ("var(--pos)" if verdict.startswith("A")
               else "var(--accent-bright)" if verdict.startswith("B")
               else "var(--accent)" if verdict.startswith("C") else "var(--neg)")
        rc.append(
            f'<tr><td class="strong">{qr.esc(team)}</td>'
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
        'Here are the same seven, graded again against twenty games of reality '
        '&mdash; up from fourteen at the quarter mark.</p>\n'
        '    <div class="table-scroll"><table class="data-table hs-rc">\n'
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
        '    <div class="hs-method" style="max-width:80ch;">\n'
        f'      <p><b>Actual</b> &mdash; {qr.esc(pkt["act_source"])}. Real NBA '
        'regular-season totals through today, divided by games played. Not '
        'projections.</p>\n'
        f'      <p><b>Projected</b> &mdash; {qr.esc(pkt["proj_as_of"])}, per game, '
        'recomputed here from the raw stat categories rather than read off a '
        'stored total, so the arithmetic is auditable.</p>\n'
        '      <p><b>Scoring</b> &mdash; this league\'s own settings applied '
        'identically to both sides: <code>PTS 1 &middot; REB 1 &middot; OREB '
        '+0.5 &middot; AST 2 &middot; STL 4 &middot; BLK 4 &middot; 3PM 1 '
        '&middot; FGM 2 &middot; FGA &minus;1 &middot; FTM 1 &middot; FTA '
        '&minus;1 &middot; TO &minus;2 &middot; DD 5 &middot; TD 10</code>. The '
        '40- and 50-point game bonuses are single-game events and cannot be '
        'applied to a per-game average, so they are excluded from both sides.</p>\n'
        f'      <p><b>Thresholds</b> &mdash; identical to the quarter report, so '
        'the two are directly comparable: a player needs '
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
        '      <p><b>Why week 10</b> &mdash; the regular season runs league '
        'weeks 1-20 before the playoffs (<code>playoff_week_start: 21</code> in '
        'data/league.json), so week 10 is the actual numerical midpoint, not a '
        'round-number guess.</p>\n'
        '      <p>Every figure on this page is re-derived from source by '
        '<code>tools/check-half-season-report.py</code>.</p>\n'
        '    </div>\n'
        '  </section>\n')

    out.append(TAIL)
    return "".join(out)


def ai_copy(pkt):
    """Regenerate the prose through tools/power.py's claude() helper.

    Only used with --ai. Returns None (and says why) when the key is absent,
    so a failed call can never silently ship placeholder text.
    """
    import os
    import types
    import power  # noqa: E402  (VOICE + claude())
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("  ! ANTHROPIC_API_KEY is not set — cannot generate AI copy.")
        return None
    system = power.VOICE + half_season_report_copy.REPORT_VOICE_SUFFIX
    mod = types.SimpleNamespace(
        LEAD=None, STANDINGS=None, TEAMS={}, TRADES={},
        TRADE_TITLES=half_season_report_copy.TRADE_TITLES,
        TEAM_HONESTY_NOTE=half_season_report_copy.TEAM_HONESTY_NOTE,
        REPORT_CARD=half_season_report_copy.REPORT_CARD)

    def ask(label, facts, words):
        print(f"  claude: {label} ...")
        txt = power.claude(
            system,
            f"Write {words} for the Chabels Dynasty half-season report, "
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
    import half_season_report_copy  # noqa: E402

    args = sys.argv[1:]
    pkt = qr.build()
    pkt["draft_grades"] = {k: {"grade": v[0], "score": v[1]}
                           for k, v in qr.DRAFT_GRADES.items()}
    pkt = qr.enrich(pkt)
    pkt["signature"] = qr.signature(pkt)
    (DATA / "half-season-report.json").write_text(json.dumps(pkt, indent=2) + "\n")
    print(f"wrote data/half-season-report.json  "
          f"({pkt['trade_counts']['this_season']} trades this season of "
          f"{pkt['trade_counts']['all_seasons']} all-time)  "
          f"signature={pkt['signature']}")

    if "--data" in args:
        sys.exit(0)

    copy = half_season_report_copy
    if "--ai" in args:
        gen = ai_copy(pkt)
        if gen is None:
            sys.exit("refusing to write the page: --ai requested but "
                     "ANTHROPIC_API_KEY is unavailable")
        copy = gen
    else:
        want = half_season_report_copy.DATA_SIGNATURE
        if want != pkt["signature"]:
            print(f"\n  !! STALE COPY: tools/half_season_report_copy.py was written "
                  f"against signature {want}, the data now hashes to "
                  f"{pkt['signature']}.\n     Re-check every number in the copy "
                  f"(tools/check-half-season-report.py), update it, then set "
                  f"DATA_SIGNATURE = \"{pkt['signature']}\".")
            sys.exit(1)

    (ROOT / "half-season-report.html").write_text(render(pkt, copy))
    print("wrote half-season-report.html")
