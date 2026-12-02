#!/usr/bin/env python3
"""Chabels Dynasty — "Dynasty Roulette" mini-game data -> data/roulette-rosters.json.

Dynasty Roulette (inspired by better-82-0.com) spins a manager + a past
completed season (2023, 2024 or 2025 — never the in-progress 2026 season) and
hands the player that manager's REAL roster as it stood at a specific
snapshot point in that season, to draft into a 5-slot classic lineup
(PG/SG/SF/PF/C) and grade.

SNAPSHOT POINT: each season's fantasy regular season runs leg 1-20 before
playoffs (leg 21-23) — confirmed identical across 2023/2024/2025/2026 via each
season's own league settings (`playoff_week_start: 21`). We snapshot at the
END of the regular season, leg 20, just before playoffs: a roster is "whole"
there (no playoff-only stash moves yet) and it's the same, defensible cutoff
every year.

RECONSTRUCTING THE ROSTER: Chabels is a continuous dynasty — a manager's
roster is NOT reset each season. We replay the *entire* ownership history
once, oldest to newest:
  1. the 2023 startup draft (25 rounds / 250 picks) seeds every roster from
     nothing;
  2. every later rookie/supplemental draft that season adds its picks;
  3. every transaction that season (trade, waiver add/drop, free agent, or
     commissioner edit — not just trades) replays in chronological `created`
     order, roster_id by roster_id.
Snapshots are lifted off this single running timeline at the end of leg 20 of
each of 2023/2024/2025, so a trade made mid-way through, say, the 2024 season
correctly shows up in the 2024-snapshot (and every snapshot after) but not
the 2023 one.

roster_id -> manager identity is recomputed PER SEASON from that season's own
/rosters + /users (same approach as tools/snapshot.py's _roster_owner, which
already resolves prior-season accounts via data/owners.json's user_ids) —
never assumed stable. For this league it in fact IS stable across all four
seasons (verified below, printed as part of the run).

PER-SEASON PLAYER SCORING: average fantasy points/game for that REAL season,
not a projection. Sleeper's season-aggregate stats endpoint
(/stats/nba/regular/{season}, no week) returns real NBA-regular-season
per-player TOTALS plus `gp` (games played) in the same raw categories
tools/power.py's model expects (pts, oreb, treb, ast, stl, blk, to, tpm, fgm,
fga, ftm, fta, dd, td) — dividing each by `gp` gives the same per-game shape
as data/projections.json, so tools/power.py's weekly Lock-In value function
(`player_sigma` / `player_availability` / `weekly_value`) is reused UNCHANGED
on real historical rates instead of projected ones. (The raw per-WEEK stats
endpoint, `/stats/nba/regular/{season}/{week}`, turns out to be indexed by
individual game-day, not by fantasy league week — confirmed against Luka
Doncic's single-game box scores — so it is not used here; the season
aggregate is the correct, simpler source for a season average.)

League scoring settings are identical across 2023/2024/2025/2026 (checked
live per season below), so one scoring constant is used throughout.

  python3 tools/roulette_data.py
"""
import datetime
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))
import power  # noqa: E402  (reuse player_sigma / player_availability / weekly_value)

BASE = "https://api.sleeper.app/v1"
OWNERS = json.loads((DATA / "owners.json").read_text())
TARGET_SEASONS = [2023, 2024, 2025]  # never 2026 — still in progress


def get(path, tries=4):
    url = BASE + path
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.loads(r.read())
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            if i == tries - 1:
                print(f"  ! {path}: {e}")
                return None
            time.sleep(1.5 * (i + 1))


# ---------------------------------------------------------------- identity
# (same approach as tools/snapshot.py's _roster_owner / _user_to_name)

def _user_to_name(users_by_id):
    uid_to_name = {}
    for rid, o in OWNERS["rosters"].items():
        for uid in o["user_ids"]:
            uid_to_name[uid] = o["name"]
    out = {}
    for uid, u in users_by_id.items():
        out[uid] = uid_to_name.get(uid) or u.get("display_name") or f"User {uid[:5]}"
    return out


def roster_owner(league_id):
    """This league's roster_id -> owner name, resolved fresh for THIS season."""
    users = get(f"/league/{league_id}/users") or []
    ubi = {u["user_id"]: u for u in users}
    name_of = _user_to_name(ubi)
    rosters = get(f"/league/{league_id}/rosters") or []
    out, unresolved = {}, []
    for r in rosters:
        rid = r["roster_id"]
        owner = r.get("owner_id")
        co = r.get("co_owners") or []
        nm = name_of.get(owner)
        if not nm:
            for c in co:
                if name_of.get(c):
                    nm = name_of[c]
                    break
        if not nm:
            nm = OWNERS["rosters"].get(str(rid), {}).get("name")
        if not nm:
            unresolved.append(rid)
        out[rid] = nm or f"Team {rid}"
    return out, unresolved


def league_chain():
    """season -> (league_id, league_obj), newest first, walking previous_league_id."""
    chain, lid = {}, OWNERS["current_league"]
    order = []
    while lid:
        lg = get(f"/league/{lid}")
        if not lg:
            break
        season = int(lg["season"])
        chain[season] = (lid, lg)
        order.append(season)
        lid = lg.get("previous_league_id")
    return chain, order


# -------------------------------------------------------------- transactions

def all_transactions(league_id, max_week=26):
    """Every transaction (trade, waiver, free_agent, commissioner — any type)
    for a league, chronological by `created`. Skips non-'complete' status
    (e.g. a failed/vetoed waiver claim never actually changed a roster)."""
    out = []
    for wk in range(1, max_week + 1):
        txns = get(f"/league/{league_id}/transactions/{wk}")
        if not txns:
            continue
        for t in txns:
            if t.get("status") != "complete":
                continue
            out.append(t)
    out.sort(key=lambda t: t.get("created") or 0)
    return out


def drafts_for_league(league_id):
    """All draft pick events for a league, each tagged with a sort timestamp
    (last_picked, falling back to start_time) so multiple drafts in one
    league (e.g. 2025 ran a rookie draft in July, then a 7-round supplemental
    snake draft in August) replay in the order they actually happened."""
    out = []
    for d in (get(f"/league/{league_id}/drafts") or []):
        did = d["draft_id"]
        meta = get(f"/draft/{did}") or {}
        picks = get(f"/draft/{did}/picks") or []
        ts = meta.get("last_picked") or meta.get("start_time") or meta.get("created") or 0
        out.append({"draft_id": did, "ts": ts, "type": meta.get("type"),
                     "picks": picks})
    out.sort(key=lambda d: d["ts"])
    return out


# ------------------------------------------------------------- the replay

def build_snapshots(chain, order_oldest_first):
    """Walk the full ownership timeline oldest -> newest ONCE; return
    {season: {manager_name: set(player_id)}} at the end of leg 20 of each
    target season (leg 20 = just before playoffs, see module docstring),
    plus a diagnostics dict. A season's FULL transaction list (every leg,
    not just <= cutoff) is applied before moving to the next season, since
    the next season's starting roster must reflect everything that happened
    by the time that league rolled over — the leg-20 snapshot itself is
    lifted mid-walk, at the moment the first leg-21+ transaction appears."""
    diag = {"roster_owner_by_season": {}, "unresolved": {}, "playoff_week_start": {},
            "scoring_settings": {}, "drafts": {}}
    roster = {}  # manager_name -> set(player_id), persists across seasons
    snapshots = {}

    for season in order_oldest_first:
        if season > max(TARGET_SEASONS):
            break
        lid, lg = chain[season]
        owner_map, unresolved = roster_owner(lid)
        diag["roster_owner_by_season"][season] = dict(owner_map)
        diag["unresolved"][season] = unresolved
        for m in owner_map.values():
            roster.setdefault(m, set())

        pws = (lg.get("settings") or {}).get("playoff_week_start") or 21
        diag["playoff_week_start"][season] = pws
        diag["scoring_settings"][season] = lg.get("scoring_settings") or {}
        cutoff_week = pws - 1

        drafts = drafts_for_league(lid)
        diag["drafts"][season] = [(d["draft_id"], d["type"], len(d["picks"])) for d in drafts]
        for d in drafts:
            for p in d["picks"]:
                rid, pid = p.get("roster_id"), str(p.get("player_id"))
                m = owner_map.get(rid)
                if m and pid and pid != "None":
                    roster[m].add(pid)

        txns = all_transactions(lid)
        snap_taken = False
        for t in txns:
            wk = t.get("leg") or 1
            if wk > cutoff_week and not snap_taken and season in TARGET_SEASONS:
                snapshots[season] = {m: set(ps) for m, ps in roster.items()}
                snap_taken = True
            for pid, rid in (t.get("adds") or {}).items():
                m = owner_map.get(rid)
                if m:
                    roster[m].add(str(pid))
            for pid, rid in (t.get("drops") or {}).items():
                m = owner_map.get(rid)
                if m:
                    roster[m].discard(str(pid))
        if not snap_taken and season in TARGET_SEASONS:
            snapshots[season] = {m: set(ps) for m, ps in roster.items()}

    return snapshots, diag


# ------------------------------------------------------------ player stats

def season_player_stats(season):
    """player_id -> {gp, pts, oreb, treb, ast, stl, blk, to, tpm, fgm, fga,
    ftm, fta, dd, td} (per-game averages), from Sleeper's real NBA-regular-
    season aggregate — same shape as data/projections.json."""
    raw = get(f"/stats/nba/regular/{season}") or {}
    out = {}
    for pid, s in raw.items():
        gp = s.get("gp") or 0
        if not gp:
            continue
        reb = s.get("reb")
        if reb is None:
            reb = (s.get("oreb") or 0) + (s.get("dreb") or 0)
        out[pid] = {
            "gp": gp,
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
            "td": round((s.get("td") or 0) / gp, 3),
        }
    return out


SCORING = {"pts": 1.0, "treb": 1.0, "oreb": 0.5, "ast": 2.0, "stl": 4.0, "blk": 4.0,
           "to": -2.0, "tpm": 1.0, "fgm": 2.0, "fga": -1.0, "ftm": 1.0, "fta": -1.0,
           "dd": 5.0, "td": 10.0}


def fantasy_total(row):
    return round(sum(row[k] * w for k, w in SCORING.items()), 2)


def player_universe(needed_ids):
    print("  fetching player dictionary ...")
    allp = get("/players/nba") or {}
    out = {}
    for pid in needed_ids:
        p = allp.get(str(pid))
        if not p:
            continue
        nm = p.get("full_name") or " ".join(
            x for x in (p.get("first_name"), p.get("last_name")) if x)
        fpos = p.get("fantasy_positions") or ([p.get("position")] if p.get("position") else [])
        out[str(pid)] = {"name": nm or f"Player {pid}", "positions": [x for x in fpos if x]}
    return out


# ----------------------------------------------------------- 5-slot game pool

CLASSIC_SLOTS = {"PG", "SG", "SF", "PF", "C"}


def eligible_positions(positions):
    """Dynasty Roulette only knows the 5 classic slots — a player's Sleeper
    fantasy_positions (which can include G/F/UTIL/BN-style tags) is filtered
    down to just the classic ones he actually fits; empty means unusable in
    this game, same rule as better-82-0.com."""
    return [p for p in (positions or []) if p in CLASSIC_SLOTS]


def main():
    print("Resolving league chain + roster_id -> manager identity per season ...")
    chain, order = league_chain()
    order_oldest_first = sorted(s for s in order if s <= max(TARGET_SEASONS))
    snapshots, diag = build_snapshots(chain, order_oldest_first)

    print("\nroster_id -> manager stability check:")
    maps = diag["roster_owner_by_season"]
    base = maps.get(min(maps)) if maps else {}
    stable = all(maps[s] == base for s in maps)
    print(f"  {'STABLE across all seasons' if stable else 'NOT STABLE — see per-season maps'}: "
          + ", ".join(f"{s}:{m}" for s, m in base.items()))
    for s, u in diag["unresolved"].items():
        if u:
            print(f"  ! season {s} had unresolved roster_ids: {u}")

    print("\nplayoff_week_start by season (snapshot = that minus 1):")
    for s in TARGET_SEASONS:
        print(f"  {s}: playoff_week_start={diag['playoff_week_start'][s]}  "
              f"snapshot leg={diag['playoff_week_start'][s] - 1}")

    scorings = {s: diag["scoring_settings"][s] for s in TARGET_SEASONS}
    all_same = all(v == scorings[TARGET_SEASONS[0]] for v in scorings.values())
    print(f"\nscoring_settings identical across {TARGET_SEASONS}: {all_same}")
    if not all_same:
        for s, v in scorings.items():
            print(f"  {s}: {v}")

    print("\ndrafts applied per season (draft_id, type, pick count):")
    for s in TARGET_SEASONS:
        print(f"  {s}: {diag['drafts'][s]}")

    # ---- player universe + per-season real stats
    needed_ids = set()
    for s in TARGET_SEASONS:
        for m, ids in snapshots[s].items():
            needed_ids.update(ids)
    players = player_universe(needed_ids)

    seasons_out = {}
    for season in TARGET_SEASONS:
        print(f"\nfetching {season} real season stats ...")
        stats = season_player_stats(season)
        managers_out = {}
        for manager, pids in snapshots[season].items():
            roster_rows = []
            for pid in sorted(pids):
                pinfo = players.get(pid, {"name": f"Player {pid}", "positions": []})
                srow = stats.get(pid)
                classic_pos = eligible_positions(pinfo["positions"])
                if srow:
                    total = fantasy_total(srow)
                    proj_row = {"total": total, "gp": srow["gp"], **{k: srow[k] for k in SCORING}}
                    sigma = round(power.player_sigma(proj_row), 1)
                    value = power.weekly_value(proj_row)
                    mu = round(total, 1)
                else:
                    sigma, value, mu, total = 0.0, 0.0, 0.0, 0.0
                roster_rows.append({
                    "id": pid, "name": pinfo["name"],
                    "positions": pinfo["positions"], "classic_positions": classic_pos,
                    "unusable": not classic_pos,
                    "gp": (srow or {}).get("gp", 0),
                    "mu": mu, "sigma": sigma, "value": value,
                })
            roster_rows.sort(key=lambda r: -r["value"])
            managers_out[manager] = roster_rows
        seasons_out[str(season)] = {
            "league_id": chain[season][0],
            "snapshot_leg": diag["playoff_week_start"][season] - 1,
            "managers": managers_out,
        }

    out = {
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "game": "Dynasty Roulette",
        "eligible_seasons": TARGET_SEASONS,
        "classic_slots": sorted(CLASSIC_SLOTS),
        "model": ("Real roster at the end of that season's fantasy regular season (leg 20, "
                  "just before playoffs), reconstructed by replaying every Sleeper transaction "
                  "and draft pick from the 2023 startup draft forward. Each player's value is his "
                  "REAL average fantasy score that season (Sleeper season-aggregate NBA stats in "
                  "Chabels scoring) run through tools/power.py's Lock-In weekly-ceiling model "
                  "(player_sigma / player_availability / weekly_value) instead of a projection."),
        "roster_owner_stable_across_seasons": stable,
        "seasons": seasons_out,
    }
    (DATA / "roulette-rosters.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    kb = (DATA / "roulette-rosters.json").stat().st_size // 1024
    print(f"\nwrote data/roulette-rosters.json ({kb} KB)")
    for s in TARGET_SEASONS:
        counts = {m: len(v) for m, v in seasons_out[str(s)]["managers"].items()}
        print(f"  {s}: " + ", ".join(f"{m}={n}" for m, n in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
