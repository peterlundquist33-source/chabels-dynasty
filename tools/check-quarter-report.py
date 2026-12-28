#!/usr/bin/env python3
"""Chabels Dynasty — independent audit of quarter-report.html.

Re-derives every claim-bearing number on the page FROM SOURCE, without reading
data/quarter-report.json's conclusions, and fails loudly on any mismatch:

  1. TRADE COUNT — prints the season filter and both counts, and lists all of
     this season's trades with their exact contents.
  2. SCORING FORMULA — proves the league's scoring settings reproduce
     data/projections.json's own stored per-game totals.
  3. STANDINGS — every record/PF/PA quoted on the page vs data/standings.json.
  4. PLAYER CLAIMS — every over/underperformer printed on the page, with the
     real per-game actual re-derived from Sleeper's raw season totals (totals
     divided by gp, scored by hand) and the preseason projection re-derived
     from projections.json's raw categories.
  5. SUPERLATIVES — the "only team above projection", "biggest overperformer",
     "highest actual in the league" style claims that carry the piece.
  6. PAGE SCRAPE — every number rendered in quarter-report.html's data rows is
     matched back to a verified fact.

  python3 tools/check-quarter-report.py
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
MIN_GP_EARLY = 10   # games-played floor, same as the page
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
head(1, "TRADE COUNT — the mistake this script exists to prevent")
tx = load("transactions.json")
all_tr = tx["trades"]
print(f'   filter applied:  [t for t in transactions.json["trades"] '
      f'if t["season"] == {SEASON}]')
by_season = {}
for t in all_tr:
    by_season[t["season"]] = by_season.get(t["season"], 0) + 1
print(f"   trades per season: "
      + ", ".join(f"{s}: {by_season[s]}" for s in sorted(by_season)))
print(f"   ALL SEASONS (2023-2026) : {len(all_tr)}")
season_tr = sorted([t for t in all_tr if t["season"] == SEASON],
                   key=lambda t: t["created"])
print(f"   SEASON {SEASON} ONLY        : {len(season_tr)}   <-- the number the page uses")
ok(len(all_tr) == 32, "all-time trade ledger is 32 (the figure that must NOT be "
                      "called 'this season')")
ok(len(season_tr) == 6, f"season {SEASON} trade count is 6")

players = load("players.json")
pname = {k: v["name"] for k, v in players.items()}
import datetime  # noqa: E402

print()
for i, t in enumerate(season_tr, 1):
    d = datetime.datetime.fromtimestamp(t["created"] / 1000,
                                        datetime.UTC).strftime("%Y-%m-%d")
    print(f"   TRADE {i}/6  {d}  (created={t['created']}, league leg field "
          f"{t.get('week')})  {' <-> '.join(t['parties'])}")
    for who in t["parties"]:
        side = t["receives"][who]
        got = [pname.get(p, f"id {p}") for p in side["players"]] + list(side["picks"])
        print(f"        {who:17s} receives: {', '.join(got) if got else 'nothing'}")
    print()

# --------------------------------------------------------------------- 2
head(2, "SCORING FORMULA — league settings reproduce the projections file")
league = load("league.json")
ss = league["scoring_settings"]
SCORING = {"pts": ss["pts"], "treb": ss["reb"], "oreb": ss["oreb"],
           "ast": ss["ast"], "stl": ss["stl"], "blk": ss["blk"],
           "tpm": ss["tpm"], "fgm": ss["fgm"], "fga": ss["fga"],
           "ftm": ss["ftm"], "fta": ss["fta"], "to": ss["to"],
           "dd": ss["dd"], "td": ss["td"]}
print(f'   data/league.json scoring_settings -> {json.dumps(SCORING)}')
print(f'   excluded (single-game events, cannot apply to a per-game average): '
      f'bonus_pt_40p={ss["bonus_pt_40p"]}, bonus_pt_50p={ss["bonus_pt_50p"]}')


def fp(line):
    return round(sum(float(line.get(k) or 0) * w for k, w in SCORING.items()), 2)


proj_file = load("projections-preseason-2026.json")
print(f'\n   projections source: {proj_file["as_of"]}')
diffs = []
for p in proj_file["players"]:
    diffs.append((abs(fp(p) - p["total"]), p["name"], fp(p), p["total"]))
diffs.sort(reverse=True)
print(f"   recomputed vs the file's own stored total, across all "
      f"{len(proj_file['players'])} projections:")
print(f"     mean abs diff {sum(d[0] for d in diffs) / len(diffs):.4f}   "
      f"max abs diff {diffs[0][0]:.3f} ({diffs[0][1]})")
ok(diffs[0][0] < 1.0,
   "every recomputed projection matches the file's stored total to <1.0 pt "
   "(residual = the file's 1-decimal display rounding across 14 categories)")

print("\n   worked example, Nikola Jokic's projected line, term by term:")
jok = [p for p in proj_file["players"] if p["name"] == "Nikola Jokic"][0]
tot = 0.0
for k, w in SCORING.items():
    v = float(jok.get(k) or 0)
    tot += v * w
    print(f"     {k:5s} {v:7.2f} x {w:5.1f} = {v * w:8.2f}   running {tot:8.2f}")
print(f"     -> {tot:.2f} projected fantasy points per game "
      f"(file stores {jok['total']})")

# --------------------------------------------------------------------- 3
head(3, "STANDINGS — every record/PF/PA quoted on the page")
st = load("standings.json")
page = (ROOT / "quarter-report.html").read_text()
print(f'   source: data/standings.json (season {st["season"]})\n')
print(f'   {"team":18s}{"W-L":8s}{"PF":>10s}{"PA":>10s}{"diff":>10s}   on page?')
for r in st["rows"]:
    rec = f'{r["wins"]}-{r["losses"]}'
    pf, pa = f'{r["pf"]:.1f}', f'{r["pa"]:.1f}'
    found = rec in page and pf in page and pa in page
    print(f'   {r["name"]:18s}{rec:8s}{pf:>10s}{pa:>10s}'
          f'{r["pf"] - r["pa"]:>+10.1f}   {"yes" if found else "NO"}')
    ok(found, f'{r["name"]} {rec} / PF {pf} / PA {pa} all appear on the page')
games = {r["wins"] + r["losses"] + r["ties"] for r in st["rows"]}
print(f"\n   games played, all teams: {games}")
ok(games == {14}, "every team has played exactly 14 games (the page's "
                  "'fourteen games in' framing)")
hist = load("history.json")["seasons"]
prior = {s["season"]: {r["name"]: (r["wins"], r["losses"])
                       for r in s["standings"]} for s in hist}
full = {s["season"]: {r["wins"] + r["losses"] + r["ties"]
                      for r in s["standings"]} for s in hist if s["season"] != SEASON}
print(f"   prior completed seasons, games per team: {full}")
ok(all(g == {40} for g in full.values()),
   "regular season is 40 games, so 14 played leaves 26 to go (page's framing)")
champ25 = [s.get("champion") for s in hist if s["season"] == 2025][0]
print(f"   2025 champion: {champ25}; 2025 records "
      f"Logan {prior[2025]['Logan']}, Kaleb {prior[2025]['Kaleb']}, "
      f"Nolan {prior[2025]['Nolan']}")
ok(champ25 == "Logan", "Logan is the defending champion (page calls him that)")
ok(prior[2025]["Logan"] == (34, 6), "Logan went 34-6 last season")
ok(prior[2025]["Kaleb"] == (37, 3), "Kaleb went 37-3 last season")
ok(prior[2025]["Nolan"] == (10, 30), "Nolan went 10-30 last season")
best = max((r["wins"], s["season"], r["name"]) for s in hist
           if s["season"] != SEASON for r in s["standings"])
print(f"   best single regular season in league history: {best}")
ok(best[2] == "Kaleb" and best[0] == 37,
   "Kaleb's 37-3 is the best regular season in league history")

# --------------------------------------------------------------------- 4
head(4, "PLAYER CLAIMS — actual vs projected, re-derived from raw source")
print(f"   actual source: https://api.sleeper.app/v1/stats/nba/regular/{SEASON}")
print("   (season-aggregate TOTALS; per-game = total / gp, then scored by hand)")
with urllib.request.urlopen(
        f"https://api.sleeper.app/v1/stats/nba/regular/{SEASON}", timeout=60) as r:
    raw = json.loads(r.read())
print(f"   fetched {len(raw)} player stat lines\n")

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


# independent table: every rostered player, actual + projected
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

# the claims the page actually renders, scraped out of the HTML
ROW = re.compile(
    r'<div class="qr-row"><span class="nm">(?P<nm>[^<]+)</span>'
    r'<span class="num">(?P<act>[\d.]+) vs (?P<proj>[\d.]+) proj &middot; '
    r'(?P<gp>\d+) GP</span><span class="d (?:pos|neg)">(?P<d>[-+][\d.]+)</span>')
GHOST = re.compile(
    r'<div class="qr-row"><span class="nm">(?P<nm>[^<]+)</span>'
    r'<span class="num">(?P<gp>\d+) GP &middot; (?P<proj>[\d.]+) proj')

claims = list(ROW.finditer(page))
print(f"   {len(claims)} over/underperformer claims rendered on the page.")
print("   Each re-derived below: ACTUAL = Sleeper totals/gp scored by the "
      "league formula,")
print("   PROJECTED = projections.json raw categories scored by the same "
      "formula.\n")
print(f'   {"player":26s}{"team":17s}{"page act":>9s}{"true act":>9s}'
      f'{"page proj":>10s}{"true proj":>10s}{"page d":>8s}{"true d":>8s}{"gp":>4s}')
print("   " + "-" * 93)
unresolved = 0
for m in claims:
    nm = (m["nm"].replace("&#350;", "Ş").replace("&uuml;", "ü")
          .replace("&#263;", "ć").replace("&#269;", "č")
          .replace("&eacute;", "é").replace("&euml;", "ë")
          .replace("&#326;", "ņ").replace("&#291;", "ģ")
          .replace("&amp;", "&").replace("&#39;", "'"))
    t = truth.get(nm)
    if t is None:
        print(f"   {nm:26s}{'??? NOT ON ANY ROSTER':>40s}")
        FAILURES.append(f"page claim for unrostered player {nm}")
        unresolved += 1
        continue
    pa, pp, pd, pg = float(m["act"]), float(m["proj"]), float(m["d"]), int(m["gp"])
    good = (abs(pa - t["act"]) < 0.01 and abs(pp - t["proj"]) < 0.01
            and abs(pd - t["delta"]) < 0.02 and pg == int(t["gp"]))
    print(f'   {nm:26s}{t["team"]:17s}{pa:9.2f}{t["act"]:9.2f}{pp:10.2f}'
          f'{t["proj"]:10.2f}{pd:+8.2f}{t["delta"]:+8.2f}{pg:4d}'
          f'{"" if good else "   <-- MISMATCH"}')
    if not good:
        FAILURES.append(f"page claim mismatch for {nm}")
ok(unresolved == 0 and not any("mismatch" in f for f in FAILURES),
   f"all {len(claims)} rendered over/underperformer numbers re-derive exactly "
   f"from Sleeper + projections.json")

ghosts = [m for m in GHOST.finditer(page)]
print(f"\n   {len(ghosts)} 'projected to matter, hasn't played' rows:")
print(f'   {"player":26s}{"team":17s}{"page gp":>8s}{"true gp":>8s}'
      f'{"page proj":>10s}{"true proj":>10s}  injury')
print("   " + "-" * 83)
for m in ghosts:
    nm = (m["nm"].replace("&#326;", "ņ").replace("&#291;", "ģ")
          .replace("&#263;", "ć").replace("&amp;", "&"))
    t = truth.get(nm)
    if t is None:
        FAILURES.append(f"ghost row for unrostered player {nm}")
        continue
    pg, pp = int(m["gp"]), float(m["proj"])
    good = pg == int(t["gp"]) and abs(pp - t["proj"]) < 0.01
    print(f'   {nm:26s}{t["team"]:17s}{pg:8d}{int(t["gp"]):8d}{pp:10.2f}'
          f'{t["proj"]:10.2f}  {t["injury"]}{"" if good else "  <-- MISMATCH"}')
    if not good:
        FAILURES.append(f"ghost row mismatch for {nm}")

print("\n   worked example, Davion Mitchell (the page's biggest overperformer),"
      " term by term:")
dm = actual_line(truth["Davion Mitchell"]["id"])
rawdm = raw[truth["Davion Mitchell"]["id"]]
print(f'     raw season totals over {int(dm["gp"])} games: pts {rawdm["pts"]:.0f}'
      f' ast {rawdm["ast"]:.0f} reb {rawdm["reb"]:.0f} stl {rawdm["stl"]:.0f}'
      f' blk {rawdm["blk"]:.0f} fgm {rawdm["fgm"]:.0f} fga {rawdm["fga"]:.0f}'
      f' to {rawdm["to"]:.0f} dd {rawdm["dd"]:.0f}')
tot = 0.0
for k, w in SCORING.items():
    tot += dm[k] * w
    print(f"     {k:5s} {dm[k]:7.2f} x {w:5.1f} = {dm[k] * w:8.2f}   "
          f"running {tot:8.2f}")
print(f"     -> actual {fp(dm):.2f} fp/g   vs projected "
      f"{fp(proj_by_name[norm('Davion Mitchell')]):.2f}   delta "
      f"{truth['Davion Mitchell']['delta']:+.2f}")

# --------------------------------------------------------------------- 4b
head("4b", "PROSE CLAIMS — numbers that appear only in the written copy")
print("   The rendered ledger rows above are machine-generated from the fact")
print("   packet. These figures are written into the prose by hand, so each is")
print("   listed here with the value re-derived from source and the page is")
print("   searched for the exact string.\n")
# (player, claimed actual or None, claimed projection or None, claimed gp or None)
PROSE = [
    # team cards
    ("Alperen Şengün", 54.63, 49.40, 22), ("Giannis Antetokounmpo", 60.10, 65.85, 21),
    ("Payton Pritchard", 25.66, 34.15, 24), ("Karl-Anthony Towns", 53.30, 47.95, None),
    ("Zion Williamson", 43.90, 42.30, 22),
    ("Daniel Gafford", 30.71, 25.70, None), ("Luka Dončić", 61.45, 63.35, None),
    ("Shai Gilgeous-Alexander", 48.73, 58.55, 23), ("Anthony Davis", 53.00, 52.00, None),
    ("Isaiah Joe", 29.79, 24.30, None), ("Jayson Tatum", 47.39, 51.50, None),
    ("Domantas Sabonis", 40.76, 47.30, None), ("Amen Thompson", 35.63, 43.15, None),
    ("De'Aaron Fox", 29.23, 37.55, None), ("Tyrese Maxey", 42.41, 45.95, None),
    ("Kevin Durant", 36.51, 43.10, None), ("Isaiah Hartenstein", 30.91, 37.25, None),
    ("Chet Holmgren", None, 41.75, 3), ("Kristaps Porziņģis", None, 35.40, 0),
    ("Jimmy Butler III", None, 36.50, 0), ("Shaedon Sharpe", None, 25.60, 0),
    ("Anthony Edwards", None, 45.65, 4), ("Jalen Williams", None, 41.05, 3),
    ("Jalen Duren", None, 43.05, 2),
    # trade desk
    ("Jaime Jaquez Jr.", 26.38, 31.15, 23), ("LeBron James", 41.91, 46.10, 19),
    ("RJ Barrett", 35.04, 36.10, None), ("Dyson Daniels", 40.90, 36.60, 23),
    ("Khaman Maluach", 20.16, None, None), ("Fred VanVleet", 32.05, 30.65, None),
    ("Jaylen Brown", 38.15, None, 16), ("Kyrie Irving", 37.43, 38.70, None),
    ("Damian Lillard", 31.25, 34.50, None), ("Miles Bridges", 33.16, 33.50, None),
    ("Scoot Henderson", 16.55, 24.75, 24),
]
print(f'   {"player":26s}{"team":17s}{"claimed":>9s}{"true":>9s}'
      f'{"cl.proj":>9s}{"true":>9s}{"cl.gp":>6s}{"true":>5s}  in page?')
print("   " + "-" * 94)
for nm, cact, cproj, cgp in PROSE:
    t = truth.get(nm)
    if t is None:
        print(f"   {nm:26s}  NOT ON ANY ROSTER")
        FAILURES.append(f"prose claim for unrostered player {nm}")
        continue
    bad = []
    if cact is not None and abs(cact - (t["act"] or -1)) >= 0.01:
        bad.append("actual")
    if cproj is not None and abs(cproj - (t["proj"] or -1)) >= 0.01:
        bad.append("proj")
    if cgp is not None and cgp != int(t["gp"]):
        bad.append("gp")
    strs = [f"{v:.2f}" for v in (cact, cproj) if v is not None]
    inpage = all(s in page for s in strs)
    if not inpage:
        bad.append("string-not-on-page")
    print(f'   {nm:26s}{t["team"]:17s}'
          f'{(f"{cact:.2f}" if cact is not None else "-"):>9s}'
          f'{(f"{t["act"]:.2f}" if t["act"] is not None else "-"):>9s}'
          f'{(f"{cproj:.2f}" if cproj is not None else "-"):>9s}'
          f'{(f"{t["proj"]:.2f}" if t["proj"] is not None else "-"):>9s}'
          f'{(str(cgp) if cgp is not None else "-"):>6s}{int(t["gp"]):5d}'
          f'  {"yes" if inpage else "NO"}{"" if not bad else "   <-- " + ",".join(bad)}')
    if bad:
        FAILURES.append(f"prose claim mismatch for {nm}: {','.join(bad)}")
ok(not any("prose claim" in f for f in FAILURES),
   f"all {len(PROSE)} hand-written prose figures re-derive from source and "
   f"appear on the page")

print("\n   bare +/- deltas quoted in the prose (no actual/projection alongside):")
DELTA_PROSE = [
    ("Cedric Coward", 5.50), ("Stephon Castle", 3.85), ("Keyonte George", 2.52),
    ("Cameron Boozer", 3.27), ("Alperen Şengün", 5.23), ("Daniel Gafford", 5.01),
    ("Isaiah Joe", 5.49),
]
for nm, cd in DELTA_PROSE:
    t = truth[nm]
    s = f"{cd:+.2f}".replace("+", "").replace("-", "&minus;")
    good = abs(cd - t["delta"]) < 0.01
    print(f'   {nm:26s}{t["team"]:17s}claimed {cd:+6.2f}   true {t["delta"]:+6.2f}'
          f'   gp {int(t["gp"]):2d}{"" if good else "   <-- MISMATCH"}')
    ok(good, f"{nm}: prose delta {cd:+.2f} matches source")
    ok(s in page or f"{cd:.2f}" in page, f"{nm}: the delta string appears on the page")

print("\n   counts asserted in the prose:")
hal = int(truth["Tyrese Haliburton"]["gp"]) + int(truth["Jaren Jackson Jr."]["gp"]) \
    + int(truth["Lauri Markkanen"]["gp"])
print(f"     Nolan: Haliburton + Jaren Jackson Jr. + Markkanen games = {hal}")
ok(hal == 20, "page says those three have combined for 20 games")
lg = int(truth["Anthony Edwards"]["gp"]) + int(truth["Jalen Williams"]["gp"])
print(f"     Logan: Edwards + Jalen Williams games = {lg}")
ok(lg == 7, "page says those two have combined for seven appearances")
kb = [("Jalen Duren", 43.05), ("Paolo Banchero", 41.80),
      ("Mark Williams", 34.90), ("Dereck Lively II", 26.75)]
kbg = sum(int(truth[n]["gp"]) for n, _ in kb)
print(f"     Kaleb: four 26+-projection players ("
      f"{', '.join(f'{n} {truth[n]['proj']:.2f}' for n, _ in kb)}) = {kbg} games")
ok(kbg == 4 and all(truth[n]["proj"] >= 26 for n, _ in kb),
   "page says four players projected 26+ have 4 games between them")
lgs = ["Tyrese Maxey", "Anthony Edwards", "Kevin Durant", "Scottie Barnes",
       "Isaiah Hartenstein"]  # preview.html's named Logan starting five
print("     Logan: the preview's five named starters, delta vs projection:")
for n in lgs:
    print(f'       {n:22s}{truth[n]["delta"]:+7.2f}  ({int(truth[n]["gp"])} GP)')
ok([n for n in lgs if truth[n]["delta"] > 0 and truth[n]["gp"] >= MIN_GP_EARLY]
   == ["Scottie Barnes"],
   "Barnes is the only one of the preview's five Logan starters with a real "
   "sample AND a number above projection")
ok([n for n in lgs if truth[n]["delta"] < 0 and int(truth[n]["gp"]) == 24]
   == ["Tyrese Maxey", "Kevin Durant", "Isaiah Hartenstein"],
   "Maxey, Durant and Hartenstein are all under projection across 24 games")
ok(int(truth["Anthony Edwards"]["gp"]) == 4,
   "Edwards has four games to his name (so his +7.10 is not a qualifying claim)")

or_ = raw[truth["Moussa Diabaté"]["id"]]
print(f'     Christian/Mitch: Diabaté offensive rebounds = {or_["oreb"]:.0f} '
      f'in {or_["gp"]:.0f} games')
ok(or_["oreb"] == 104 and or_["gp"] == 19,
   "page says 104 offensive rebounds in 19 games")
print("     qualifying-player counts quoted per team:")
for team, n in (("Nolan", 14), ("Peter", 14), ("CJ", 17), ("Schu", 14),
                ("Christian/Mitch", 19), ("Noah", 18), ("Austin", 16)):
    real = len([p for p in next(r for r in rosters if r["name"] == team)["players"]
                if truth[p["name"]]["delta"] is not None
                and truth[p["name"]]["gp"] >= 10])
    print(f"       {team:18s} page says {n:3d}   true {real:3d}")
    ok(real == n, f"{team}: {n} qualifying players")
print("     starting-lineup qualifying counts quoted per team:")
_lu = {b["name"]: {s["name"] for s in b["lineup"]}
       for b in load("power.json")["board"]}
for team, n in (("Noah", 9), ("Austin", 10)):
    real = len([p for p in next(r for r in rosters if r["name"] == team)["players"]
                if truth[p["name"]]["delta"] is not None
                and truth[p["name"]]["gp"] >= 10 and p["name"] in _lu[team]])
    print(f"       {team:18s} page says {n:3d}   true {real:3d}")
    ok(real == n, f"{team}: {n} qualifying starters")

# --------------------------------------------------------------------- 5
head(5, "SUPERLATIVES — the claims that carry the piece")
MIN_GP = 10
qual = {nm: t for nm, t in truth.items()
        if t["delta"] is not None and t["gp"] >= MIN_GP}
nets = {}
for r in rosters:
    nets[r["name"]] = round(sum(qual[p["name"]]["delta"]
                                for p in r["players"] if p["name"] in qual), 1)
print("   net (actual - projected) summed over qualifying players, per team:")
for k, v in sorted(nets.items(), key=lambda x: -x[1]):
    print(f"     {k:18s}{v:+8.1f}")
pos = [k for k, v in nets.items() if v > 0]
ok(pos == ["Nolan"], f'Nolan is the ONLY team above its projection (positive: {pos})')
ok(nets["Nolan"] == 9.5, "Nolan's net is +9.5")
ok(nets["Christian/Mitch"] == min(nets.values()),
   f'Christian/Mitch has the worst net ({nets["Christian/Mitch"]:+.1f})')
ok(sorted(nets.values())[1] == nets["Peter"],
   f'Peter has the second-worst net ({nets["Peter"]:+.1f})')
ok(len([v for v in nets.values() if v < -40]) == 6,
   "six teams are worse than -40 net")
closest = sorted(nets.items(), key=lambda x: abs(x[1]))
print(f"   closest to forecast by |net|: {closest[0][0]} ({closest[0][1]:+.1f}), "
      f"{closest[1][0]} ({closest[1][1]:+.1f})")
ok(closest[0][0] == "CJ", "CJ is the flattest roster relative to expectation")
ok(closest[1][0] == "Schu", "Schu is second-closest to forecast")

lineups = {b["name"]: {s["name"] for s in b["lineup"]}
           for b in load("power.json")["board"]}
snets = {t: round(sum(v["delta"] for nm, v in qual.items()
                      if v["team"] == t and nm in lineups[t]), 1) for t in nets}
print(f"   starting-lineup nets: "
      + ", ".join(f"{k} {v:+.1f}" for k, v in sorted(snets.items(), key=lambda x: x[1])))
ok(min(snets, key=snets.get) == "Austin",
   f'Austin has the worst starting-lineup net ({snets["Austin"]:+.1f})')
ok(sorted(snets.values())[3] == snets["Noah"],
   f'Noah has the fourth-worst starting-lineup net ({snets["Noah"]:+.1f})')

top_over = sorted(qual.items(), key=lambda x: -x[1]["delta"])[:4]
top_under = sorted(qual.items(), key=lambda x: x[1]["delta"])[:3]
print("   biggest overperformers league-wide: "
      + ", ".join(f"{n} {v['delta']:+.2f}" for n, v in top_over))
print("   biggest underperformers league-wide: "
      + ", ".join(f"{n} {v['delta']:+.2f}" for n, v in top_under))
ok(top_over[0][0] == "Davion Mitchell", "Davion Mitchell is the league's #1 overperformer")
ok(top_over[1][0] == "Yaxel Lendeborg", "Lendeborg is #2 overperformer")
ok(top_over[2][0] == "Darius Acuff Jr.", "Darius Acuff Jr. is #3 overperformer")
ok(top_under[0][0] == "Santi Aldama", "Santi Aldama is the league's worst miss")
ok(top_under[1][0] == "Andrew Wiggins", "Andrew Wiggins is the second-worst miss")

by_act = sorted(qual.items(), key=lambda x: -x[1]["act"])[:5]
print("   highest ACTUAL fp/g on any roster: "
      + ", ".join(f"{n} {v['act']:.2f}" for n, v in by_act))
ok(by_act[0][0] == "Victor Wembanyama",
   "Wembanyama has the highest actual output in the league (73.15)")
ok(by_act[1][0] == "Nikola Jokić", "Jokić is second-highest actual")
ok([n for n, _ in by_act].index("Giannis Antetokounmpo") == 3,
   "Giannis is the FOURTH-highest actual output, not the best "
   "(the preview's claim the page downgrades)")

no_over = [r["name"] for r in rosters
           if not [p for p in r["players"] if p["name"] in qual
                   and qual[p["name"]]["delta"] >= 6.0
                   and qual[p["name"]]["act"] >= 24.0]]
print(f"   teams with NO qualifying overperformer (+6 and 24+ fp/g): {no_over}")
ok(set(no_over) == {"Peter", "Kaleb", "Austin"},
   "Peter, Kaleb and Austin are the three teams with no qualifying overperformer")

ghost_counts = {r["name"]: len([p for p in r["players"]
                                if truth[p["name"]]["proj"] is not None
                                and truth[p["name"]]["proj"] >= 22.0
                                and truth[p["name"]]["gp"] < MIN_GP])
                for r in rosters}
print(f"   players with a 22+ projection and under 10 games, per team: "
      f"{ghost_counts}")
ok(ghost_counts["Austin"] == 0 and all(v >= 1 for k, v in ghost_counts.items()
                                       if k != "Austin"),
   "Austin is the only team where every 22+-projection player has played 10+ games")

pfs = {r["name"]: r["pf"] for r in st["rows"]}
pas = {r["name"]: r["pa"] for r in st["rows"]}
ok(min(pfs, key=pfs.get) == "Logan", f'Logan has the league-low PF ({pfs["Logan"]})')
ok(max(pas, key=pas.get) == "Schommer",
   f'Schommer allows the most points ({pas["Schommer"]})')
ok(min(pas, key=pas.get) == "CJ", f'CJ allows the fewest points ({pas["CJ"]})')
diff = {k: pfs[k] - pas[k] for k in pfs}
ok(max(diff, key=diff.get) == "CJ", f'CJ has the best differential ({diff["CJ"]:+.1f})')
ok(min(diff, key=diff.get) == "Schu",
   f'Schu has the worst differential ({diff["Schu"]:+.1f})')

GRADES = {"Christian/Mitch": 91.8, "Peter": 70.4, "Schommer": 70.3,
          "Austin": 68.8, "Schu": 66.0, "Nolan": 52.5, "Noah": 50.5,
          "Kaleb": 36.8, "CJ": 32.2, "Logan": 20.6}
gh = (ROOT / "grades.html").read_text()
missing = [t for t, s in GRADES.items() if f">{s}<" not in gh]
ok(not missing, f"all 10 draft-grade scores appear verbatim in grades.html "
                f"(missing: {missing})")
xs = [GRADES[r["name"]] for r in st["rows"]]
ys = [r["wins"] for r in st["rows"]]
mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
den = (sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys)) ** 0.5
rr = num / den
print(f"   Pearson r(2026 draft grade score, wins) = {rr:.4f}")
ok(abs(rr - (-0.002)) < 0.0005, "the page's r = -0.002 is correct")
asc = [t for t, _ in sorted(GRADES.items(), key=lambda x: x[1])]
print(f"   draft grades worst to best: {asc}")
ok(asc[0] == "Logan", "Logan has the worst draft grade (page: 'the league's only D+')")
ok(asc[1] == "CJ", "CJ has the second-worst draft grade (page says so)")
ok(asc[4] == "Nolan", "Nolan has the fifth-worst draft grade (page says so)")
ok(max(GRADES, key=GRADES.get) == "Christian/Mitch"
   and len([t for t, s in GRADES.items() if s >= 90]) == 1,
   "Christian/Mitch has the only A+ (91.8)")
hal3 = ["Tyrese Haliburton", "Jaren Jackson Jr.", "Lauri Markkanen"]
print("   Nolan's three absent stars, projections: "
      + ", ".join(f"{n} {truth[n]['proj']:.2f}" for n in hal3))
ok(all(truth[n]["proj"] >= 38 for n in hal3),
   "all three are projected 38 fp/g or better (page's claim)")
_d26 = [d for d in load("drafts.json")["drafts"]
        if str(d.get("season")) == "2026"][0]
lp = [p["round"] for p in _d26["picks"] if p["owner"] == "Logan"]
print(f"   rounds in which Logan owned a 2026 pick: {sorted(set(lp))}")
ok(1 not in lp and 2 not in lp,
   "Logan held no 2026 first- or second-round pick (page: 'traded away his "
   "2026 first and second to win the title')")

parties = [p for t in season_tr for p in t["parties"]]
cnt = {p: parties.count(p) for p in set(parties)}
no_trade = sorted(set(pfs) - set(cnt))
print(f"   trades per team this season: {cnt}")
print(f"   teams with zero trades this season: {no_trade}")
ok(cnt.get("Schu") == 5, "Schu is a party to five of the six trades")
ok(cnt.get("Noah") == 3, "Noah is a party to three of the six trades")
ok(set(no_trade) == {"Schommer", "CJ", "Christian/Mitch", "Austin", "Logan"},
   "Schommer, CJ, Christian/Mitch, Austin and Logan have made no trade")

draft26 = [d for d in load("drafts.json")["drafts"]
           if str(d.get("season")) == "2026"][0]
logan = [(f'{p["round"]}.{p["pick"]:02d}',
          pname.get(str(p["player_id"]), "?")) for p in draft26["picks"]
         if p["owner"] == "Logan"]
print(f"   Logan's entire 2026 draft class: {logan}")
ok(logan == [("3.30", "Richie Saunders"), ("4.40", "Aaron Wiggins")],
   "Logan's 2026 class is exactly 3.30 Richie Saunders + 4.40 Aaron Wiggins "
   "(no first, no second)")
acuff = [p for p in draft26["picks"] if p["owner"] == "Schommer"
         and p["round"] == 1][0]
print(f'   Schommer\'s 2026 first: {acuff["round"]}.{acuff["pick"]:02d} '
      f'{pname.get(str(acuff["player_id"]))}')
ok(pname.get(str(acuff["player_id"])) == "Darius Acuff Jr." and acuff["pick"] == 5,
   "Darius Acuff Jr. is Schommer's own 1.05 pick")
ok("Darius Acuff" in gh and "reach (-1)" in gh,
   "grades.html graded Acuff a reach (-1), as the page says")
dyb = [p for p in draft26["picks"] if p["owner"] == "Schu" and p["round"] == 1]
ok(pname.get(str(dyb[0]["player_id"])) == "AJ Dybantsa" and dyb[0]["pick"] == 2,
   "AJ Dybantsa is Schu's own 1.02 pick")
lend = [p for p in draft26["picks"] if p["owner"] == "Noah" and p["round"] == 1]
ok(any(pname.get(str(p["player_id"])) == "Yaxel Lendeborg" and p["pick"] == 10
       for p in lend), "Yaxel Lendeborg is Noah's own 1.10 pick")

jw = [t for t in all_tr if t["season"] == 2025
      and set(t["parties"]) == {"CJ", "Logan"}]
if jw:
    j = jw[0]
    print(f'   last season\'s Jalen Williams trade: Logan receives '
          f'{[pname.get(p) for p in j["receives"]["Logan"]["players"]]} + '
          f'{j["receives"]["Logan"]["picks"]}; CJ receives '
          f'{[pname.get(p) for p in j["receives"]["CJ"]["players"]]} + '
          f'{j["receives"]["CJ"]["picks"]}')
    ok(set(j["receives"]["CJ"]["picks"]) == {"2026 R2 (via Logan)",
                                             "2027 R1 (via Logan)",
                                             "2027 R4 (via Logan)"},
       "Logan paid Zion + a 2026 second, 2027 first and 2027 fourth for Jalen "
       "Williams last February")

gap = (season_tr[5]["created"] - season_tr[4]["created"]) / 86400000
print(f"   days between the Peter/Schu trade and the Kaleb/Schu trade: {gap:.0f}")
ok(round(gap) == 34, "Jaylen Brown was flipped again 34 days later")
age = (datetime.datetime.now(datetime.UTC)
       - datetime.datetime.fromtimestamp(season_tr[5]["created"] / 1000,
                                         datetime.UTC)).days
print(f"   the Kaleb/Schu trade is {age} full days old "
      f"(page cites the date, 6 December, not a day count)")
ok("06 Dec 2026" in page and "6 December" in page,
   "the page dates the Kaleb/Schu trade rather than counting days")

# --------------------------------------------------------------------- 6
head(6, "PAGE INTEGRITY")
pkt = load("quarter-report.json")
ok(f'<b>{len(season_tr)}</b> trades of the {SEASON} season' in page
   or f'All <b>{len(season_tr)}</b>' in page,
   "the page states 6 trades for this season")
ok("32 trades" in page, "the page distinguishes the 32-trade all-time ledger")
ok(page.count('<div class="qr-card">') == 10, "all 10 teams have a card")
ok(page.count('<div class="qr-trade">') == 6, "all 6 trades are rendered")
for tag in ('<div id="site-nav"></div>', '<div id="site-footer"></div>',
            'js/site.js', 'css/style.css'):
    ok(tag in page, f"site shell present: {tag}")
site = (ROOT / "js" / "site.js").read_text()
ok(re.search(r'\{\s*href:\s*"quarter-report\.html",\s*label:\s*'
             r'"Quarter Season Report"\s*\}', site) is not None,
   "quarter-report.html is in site.js NAV")
ok('"quarter-report.html"' in site.split("UNDER_ANALYTICS")[1][:300],
   "quarter-report.html is in site.js UNDER_ANALYTICS")
prev = (ROOT / "preview.html").read_text()
ok("quarter-report.html" in prev, "preview.html links to the new report")
ok("prospect-note" in prev, "preview.html's archive banner uses the existing "
                            ".prospect-note style")
ok(pkt["signature"] in (ROOT / "tools" / "quarter_report_copy.py").read_text(),
   f'copy is pinned to the current data signature ({pkt["signature"]})')

print(f"\n{'=' * 78}")
if FAILURES:
    print(f"{len(FAILURES)} FAILURE(S):")
    for f in FAILURES:
        print(f"  - {f}")
    sys.exit(1)
print("ALL CHECKS PASSED — every number on quarter-report.html re-derives "
      "from source.")
print(f"{'=' * 78}")
