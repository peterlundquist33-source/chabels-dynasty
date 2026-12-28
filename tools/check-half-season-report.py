#!/usr/bin/env python3
"""Chabels Dynasty — independent audit of half-season-report.html.

Re-derives every claim-bearing number on the page FROM SOURCE, without reading
data/half-season-report.json's conclusions, and fails loudly on any mismatch.
Mirrors tools/check-quarter-report.py's structure for the halfway-point report:

  1. TRADE COUNT — this season's trades vs the all-time ledger.
  2. SCORING FORMULA — league scoring settings reproduce projections.json.
  3. STANDINGS — every record/PF/PA quoted on the page vs data/standings.json.
  4. PLAYER CLAIMS — every over/underperformer printed on the page, re-derived
     from Sleeper's raw season totals and projections.json's raw categories.
  5. SUPERLATIVES — the superlative claims that carry the piece.
  6. PAGE INTEGRITY — nav wiring, archived quarter-report banner, counts.

  python3 tools/check-half-season-report.py
"""
import json
import pathlib
import re
import sys
import unicodedata
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SEASON = 2026
MIN_GP = 10
FAILURES = []


def load(n):
    return json.loads((DATA / n).read_text())


def ok(cond, msg):
    print(f"   {'PASS' if cond else 'FAIL'}  {msg}")
    if not cond:
        FAILURES.append(msg)


def head(n, title):
    print(f"\n{'=' * 78}\n{n}. {title}\n{'=' * 78}")


SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}


def norm(name):
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("'", "").replace("-", " ").replace(".", " ")
    return " ".join(p for p in s.split() if p and p not in SUFFIXES)


# --------------------------------------------------------------------- 1
head(1, "TRADE COUNT")
tx = load("transactions.json")
all_tr = tx["trades"]
season_tr = sorted([t for t in all_tr if t["season"] == SEASON],
                   key=lambda t: t["created"])
print(f"   ALL SEASONS (2023-2026) : {len(all_tr)}")
print(f"   SEASON {SEASON} ONLY        : {len(season_tr)}   <-- the number the page uses")
ok(len(all_tr) == 32, "all-time trade ledger is 32")
ok(len(season_tr) == 6, f"season {SEASON} trade count is 6 (same six as the "
                        "quarter report — no new trades since)")

# --------------------------------------------------------------------- 2
head(2, "SCORING FORMULA")
league = load("league.json")
ss = league["scoring_settings"]
SCORING = {"pts": ss["pts"], "treb": ss["reb"], "oreb": ss["oreb"],
           "ast": ss["ast"], "stl": ss["stl"], "blk": ss["blk"],
           "tpm": ss["tpm"], "fgm": ss["fgm"], "fga": ss["fga"],
           "ftm": ss["ftm"], "fta": ss["fta"], "to": ss["to"],
           "dd": ss["dd"], "td": ss["td"]}


def fp(line):
    return round(sum(float(line.get(k) or 0) * w for k, w in SCORING.items()), 2)


proj_file = load("projections-preseason-2026.json")
diffs = [(abs(fp(p) - p["total"]), p["name"]) for p in proj_file["players"]]
diffs.sort(reverse=True)
ok(diffs[0][0] < 1.0,
   "every recomputed projection matches the file's stored total to <1.0 pt")

# --------------------------------------------------------------------- 3
head(3, "STANDINGS — every record/PF/PA quoted on the page, and week 10 claims")
st = load("standings.json")
page = (ROOT / "half-season-report.html").read_text()
print(f'   {"team":18s}{"W-L":8s}{"PF":>10s}{"PA":>10s}{"diff":>10s}   on page?')
for r in st["rows"]:
    rec = f'{r["wins"]}-{r["losses"]}'
    pfv, pav = f'{r["pf"]:.1f}', f'{r["pa"]:.1f}'
    found = rec in page and pfv in page and pav in page
    print(f'   {r["name"]:18s}{rec:8s}{pfv:>10s}{pav:>10s}'
          f'{r["pf"] - r["pa"]:>+10.1f}   {"yes" if found else "NO"}')
    ok(found, f'{r["name"]} {rec} / PF {pfv} / PA {pav} all appear on the page')
games = {r["wins"] + r["losses"] + r["ties"] for r in st["rows"]}
print(f"\n   games played, all teams: {games}")
ok(games == {20}, "every team has played exactly 20 games ('twenty games "
                  "played' / week-11 framing)")
league = load("league.json")
ok(league["week"] == 11, f"league.json reports week {league['week']} "
                         "(the page's 'week 11' framing)")
ok(league["playoff_week_start"] == 21,
   "playoff_week_start is 21, so week 10 is the regular season's numerical "
   "midpoint (weeks 1-20)")

# --------------------------------------------------------------------- 4
head(4, "PLAYER CLAIMS — actual vs projected, re-derived from raw source")
with urllib.request.urlopen(
        f"https://api.sleeper.app/v1/stats/nba/regular/{SEASON}", timeout=60) as r:
    raw = json.loads(r.read())
print(f"   fetched {len(raw)} player stat lines")

proj_by_name = {norm(p["name"]): p for p in proj_file["players"]}
rosters = load("rosters.json")["rosters"]


def actual_line(pid):
    s = raw.get(pid)
    if not s or not s.get("gp"):
        return None
    gp = s["gp"]
    reb = s.get("reb")
    if reb is None:
        reb = (s.get("oreb") or 0) + (s.get("dreb") or 0)
    return {"gp": gp,
            "pts": round((s.get("pts") or 0) / gp, 2),
            "oreb": round((s.get("oreb") or 0) / gp, 2),
            "treb": round(reb / gp, 2),
            "ast": round((s.get("ast") or 0) / gp, 2),
            "stl": round((s.get("stl") or 0) / gp, 2),
            "blk": round((s.get("blk") or 0) / gp, 2),
            "to": round((s.get("to") or 0) / gp, 2),
            "tpm": round((s.get("tpm") or 0) / gp, 2),
            "fgm": round((s.get("fgm") or 0) / gp, 2),
            "fga": round((s.get("fga") or 0) / gp, 2),
            "ftm": round((s.get("ftm") or 0) / gp, 2),
            "fta": round((s.get("fta") or 0) / gp, 2),
            "dd": round((s.get("dd") or 0) / gp, 3),
            "td": round((s.get("td") or 0) / gp, 3)}


truth = {}
for r in rosters:
    for p in r["players"]:
        a = actual_line(p["id"])
        pr = proj_by_name.get(norm(p["name"]))
        truth[p["name"]] = {
            "team": r["name"], "id": p["id"], "injury": p.get("injury"),
            "gp": a["gp"] if a else 0,
            "act": fp(a) if a else None,
            "proj": fp(pr) if pr else None,
            "delta": round(fp(a) - fp(pr), 2) if (a and pr) else None,
        }

ROW = re.compile(
    r'<div class="hs-row"><span class="nm">(?P<nm>[^<]+)</span>'
    r'<span class="num">(?P<act>[\d.]+) vs (?P<proj>[\d.]+) proj &middot; '
    r'(?P<gp>\d+) GP</span><span class="d (?:pos|neg)">(?P<d>[-+][\d.]+)</span>')
GHOST = re.compile(
    r'<div class="hs-row"><span class="nm">(?P<nm>[^<]+)</span>'
    r'<span class="num">(?P<gp>\d+) GP &middot; (?P<proj>[\d.]+) proj')

claims = list(ROW.finditer(page))
print(f"\n   {len(claims)} over/underperformer claims rendered on the page.")
unresolved = 0
for m in claims:
    nm = (m["nm"].replace("&#350;", "Ş").replace("&uuml;", "ü")
          .replace("&#263;", "ć").replace("&#269;", "č")
          .replace("&eacute;", "é").replace("&euml;", "ë")
          .replace("&#326;", "ņ").replace("&#291;", "ģ")
          .replace("&amp;", "&").replace("&#39;", "'"))
    t = truth.get(nm)
    if t is None:
        FAILURES.append(f"page claim for unrostered player {nm}")
        unresolved += 1
        continue
    pa, pp, pd, pg = float(m["act"]), float(m["proj"]), float(m["d"]), int(m["gp"])
    good = (abs(pa - t["act"]) < 0.01 and abs(pp - t["proj"]) < 0.01
            and abs(pd - t["delta"]) < 0.02 and pg == int(t["gp"]))
    if not good:
        FAILURES.append(f"page claim mismatch for {nm}")
ok(unresolved == 0 and not any("mismatch" in f for f in FAILURES
                                if "page claim" in f),
   f"all {len(claims)} rendered over/underperformer numbers re-derive exactly "
   f"from Sleeper + projections.json")

ghosts = list(GHOST.finditer(page))
print(f"   {len(ghosts)} 'projected to matter, hasn't played' rows rendered.")
for m in ghosts:
    nm = (m["nm"].replace("&#326;", "ņ").replace("&#291;", "ģ")
          .replace("&#263;", "ć").replace("&amp;", "&"))
    t = truth.get(nm)
    if t is None:
        FAILURES.append(f"ghost row for unrostered player {nm}")
        continue
    pg, pp = int(m["gp"]), float(m["proj"])
    good = pg == int(t["gp"]) and abs(pp - t["proj"]) < 0.01
    if not good:
        FAILURES.append(f"ghost row mismatch for {nm}")
ok(not any("ghost row" in f for f in FAILURES),
   f"all {len(ghosts)} ghost rows re-derive from source")

# --------------------------------------------------------------------- 5
head(5, "SUPERLATIVES")
qual = {nm: t for nm, t in truth.items()
        if t["delta"] is not None and t["gp"] >= MIN_GP}
pwr = load("power.json")
nets = {}
for r in rosters:
    nets[r["name"]] = round(sum(qual[p["name"]]["delta"]
                                for p in r["players"] if p["name"] in qual), 1)
print("   net (actual - projected) summed over qualifying players, per team:")
for k, v in sorted(nets.items(), key=lambda x: -x[1]):
    print(f"     {k:18s}{v:+8.1f}")
pos = [k for k, v in nets.items() if v > 0]
ok(pos == [], f"EVERY team is below its own projection this week (positive: {pos})")
ok(max(nets, key=nets.get) == "CJ", "CJ is the flattest roster (closest to zero)")
ok(min(nets, key=nets.get) == "Christian/Mitch",
   f"Christian/Mitch has the worst net ({nets['Christian/Mitch']:+.1f})")

pfs = {r["name"]: r["pf"] for r in st["rows"]}
pas = {r["name"]: r["pa"] for r in st["rows"]}
diff = {k: pfs[k] - pas[k] for k in pfs}
ok(max(diff, key=diff.get) == "CJ",
   f"CJ has the best point differential ({diff['CJ']:+.1f})")
ok(max(pfs, key=pfs.get) == "Peter", f"Peter has the league-high PF ({pfs['Peter']})")
ok(min(pas, key=pas.get) == "Logan", f"Logan allows the fewest points ({pas['Logan']})")

no_over = [r["name"] for r in rosters
           if not [p for p in r["players"] if p["name"] in qual
                   and qual[p["name"]]["delta"] >= 6.0
                   and qual[p["name"]]["act"] >= 24.0]]
print(f"   teams with NO qualifying overperformer (+6 and 24+ fp/g): {no_over}")
ok(set(no_over) == {"Peter", "Austin", "Logan"},
   "Peter, Austin and Logan are the three teams with no qualifying "
   "overperformer this week")

wins = {r["name"]: r["wins"] for r in st["rows"]}

# roster_score (win-now talent, tools/power.py) vs wins — this is now the
# page's HEADLINE comparison in the Standings Check-In section.
roster_score = {b["name"]: b["roster_score"] for b in pwr["board"]}
teams = list(roster_score)
xs = [roster_score[n] for n in teams]
ys = [wins[n] for n in teams]
mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5
rr = num / den
print(f"   Pearson r(roster_score win-now talent, wins) = {rr:.4f}  "
      "<-- the page's headline number")
ok(abs(rr - 0.4689) < 0.001, "the page's headline r = +0.4689 (roster_score "
                            "vs wins) is correct")
ok(max(roster_score, key=roster_score.get) == "Schommer",
   f"Schommer has the single best win-now roster_score "
   f"({roster_score['Schommer']})")
ok(min(roster_score, key=roster_score.get) == "Kaleb",
   f"Kaleb has the single worst win-now roster_score ({roster_score['Kaleb']})")
ok(roster_score["Peter"] == sorted(roster_score.values(), reverse=True)[6],
   f"Peter's roster_score ({roster_score['Peter']}) is 7th in the league, "
   "back of the pack despite the league-best record share")

# 2026 draft grade vs wins — this was last report's headline, now a
# de-emphasized aside (see STANDINGS copy). Keep verifying the real number.
GRADES = {"Christian/Mitch": 91.8, "Peter": 70.4, "Schommer": 70.3,
          "Austin": 68.8, "Schu": 66.0, "Nolan": 52.5, "Noah": 50.5,
          "Kaleb": 36.8, "CJ": 32.2, "Logan": 20.6}
xs = [GRADES[n] for n in GRADES]
ys = [wins[n] for n in GRADES]
mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5
rr = num / den
print(f"   Pearson r(2026 draft grade score, wins) = {rr:.4f}  "
      "<-- now the page's de-emphasized aside, not the headline")
ok(abs(rr - (-0.0584)) < 0.001, "the page's aside r = -0.0584 is correct")

# --------------------------------------------------------------------- 6
head(6, "PAGE INTEGRITY")
pkt = load("half-season-report.json")
ok(page.count('<div class="hs-card">') == 10, "all 10 teams have a card")
ok(page.count('<div class="hs-trade">') == 6, "all 6 trades are rendered")
for tag in ('<div id="site-nav"></div>', '<div id="site-footer"></div>',
            'js/site.js', 'css/style.css'):
    ok(tag in page, f"site shell present: {tag}")
site = (ROOT / "js" / "site.js").read_text()
ok(re.search(r'\{\s*href:\s*"half-season-report\.html",\s*label:\s*'
             r'"Half Season Report"\s*\}', site) is not None,
   "half-season-report.html is in site.js NAV")
ok('"half-season-report.html"' in site.split("UNDER_ANALYTICS")[1][:300],
   "half-season-report.html is in site.js UNDER_ANALYTICS")
ok(pkt["signature"] in (ROOT / "tools" / "half_season_report_copy.py").read_text(),
   f'copy is pinned to the current data signature ({pkt["signature"]})')

qrpage = (ROOT / "quarter-report.html").read_text()
ok("ARCHIVED" in qrpage and "half-season-report.html" in qrpage,
   "quarter-report.html carries an ARCHIVED banner forward to the half "
   "season report")
ok(page.count("quarter-report.html") >= 1,
   "half-season-report.html links back to the now-archived quarter report")

print(f"\n{'=' * 78}")
if FAILURES:
    print(f"{len(FAILURES)} FAILURE(S):")
    for f in FAILURES:
        print(f"  - {f}")
    sys.exit(1)
print("ALL CHECKS PASSED — every number on half-season-report.html re-derives "
      "from source.")
print(f"{'=' * 78}")
