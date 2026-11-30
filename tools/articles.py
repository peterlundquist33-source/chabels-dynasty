#!/usr/bin/env python3
"""Chabels Dynasty — detailed per-team "Dynasty Story" articles -> js/teams-data.js.

Generates a longer, multi-paragraph write-up per franchise (distinct from the
short weekly power-rankings blurb in data/power.json) covering the career
arc, season-by-season history, trade history, and current-season state. Uses
Claude (ANTHROPIC_API_KEY, same secret as tools/power.py) in the league's
honest-with-bite voice. Only regenerates a team's article when something
that would change the story actually moved (career record, current rank/
record, or trade count) — cached fingerprints live in data/articles-cache.json.
If no API key is set, or a call fails, that team's existing article is left
untouched rather than replaced with something worse.

Only touches the "article" field inside js/teams-data.js — every other field
(h2h_html, seasons_html, banners_html, rival, career totals, etc.) is byte-
identical before and after.

    python3 tools/articles.py
"""
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from power import claude, load_trades, VOICE  # noqa: E402  (reuse power.py's Claude caller + trade parser)


def load(name, default=None):
    p = DATA / f"{name}.json"
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


TEAMS_JS = ROOT / "js" / "teams-data.js"


def load_teams_js():
    text = TEAMS_JS.read_text()
    m = re.match(r"const TEAM_DATA = (\{.*\});\s*$", text, re.S)
    if not m:
        raise SystemExit("js/teams-data.js doesn't match the expected `const TEAM_DATA = {...};` shape")
    return text, json.loads(m.group(1))


def all_trades_for(owner, trades):
    """Every trade involving `owner`, oldest first, as short human-readable lines."""
    out = []
    for t in trades:
        mine = next((s for s in t["sides"] if s["team"] == owner), None)
        theirs = next((s for s in t["sides"] if s["team"] != owner), None)
        if not mine or not theirs:
            continue

        def describe(side):
            bits = list(side["players"]) + [f"a {season} R{rnd}" for rnd, season in side["picks"]]
            return ", ".join(bits) if bits else "nothing of note"

        out.append(f"{t['date']} with {theirs['team']}: got {describe(mine)}, gave up {describe(theirs)}")
    return out


def season_lines_for(owner, history):
    lines = []
    for s in history.get("seasons", []):
        if s.get("status") != "complete" and not s.get("standings"):
            continue
        row = next((r for r in s.get("standings", []) if r["name"] == owner), None)
        if not row or not (row["wins"] or row["losses"]):
            continue
        tag = ""
        if s.get("champion") == owner:
            tag = " — CHAMPION"
        elif s.get("runner_up") == owner:
            tag = " — runner-up"
        lines.append(f"{s['season']}: {row['wins']}-{row['losses']}, {row['pf']:.0f} PF{tag}")
    return lines


def fingerprint(owner, teams_js_row, power_row, trades):
    """A short string that changes whenever something the article should reflect
    actually moved. Cheap equality check to skip the API call when nothing did."""
    bits = [
        teams_js_row.get("career_w"), teams_js_row.get("career_l"), teams_js_row.get("chip"),
        len(all_trades_for(owner, trades)),
    ]
    if power_row:
        bits += [power_row.get("record"), power_row.get("rank"), power_row.get("titles"),
                 power_row.get("runner_ups")]
    return json.dumps(bits)


def build_prompt(owner, teams_js_row, power_row, trades, history):
    seasons = season_lines_for(owner, history)
    trade_lines = all_trades_for(owner, trades)
    career = f"{teams_js_row['career_w']}-{teams_js_row['career_l']} ({teams_js_row['career_wp']}%), {teams_js_row['career_pf']} career PF"
    chip = teams_js_row.get("chip") or ""
    rival = f"{teams_js_row.get('rival', '')} (all-time {teams_js_row.get('rival_rec', '')})"
    best_week = f"{teams_js_row.get('best_week_score', '')} ({teams_js_row.get('best_week_info', '')})"

    lines = [
        f"Franchise: {owner}",
        f"Career record: {career}" + (f", {chip} champion" if chip else ""),
        f"Biggest rival: {rival}",
        f"Best single week ever: {best_week}",
        "Season by season: " + "; ".join(seasons) if seasons else "",
        "Trade history (oldest to newest): " + " | ".join(trade_lines) if trade_lines else "No trades in franchise history — self-built roster.",
    ]
    if power_row:
        lu = ", ".join(f"{s['name']} (#{s['rank']})" if s.get("rank") else s["name"]
                        for s in power_row.get("lineup", []) if s.get("name"))
        gaps = power_row.get("gaps") or []
        lines.append(f"Current power rank: #{power_row['rank']} of 10, this season's record {power_row.get('record', '')}")
        lines.append(f"Current starters: {lu}")
        if gaps:
            lines.append("Current lineup holes: " + ", ".join(gaps))
        if power_row.get("writeup"):
            lines.append(f"This week's power-rankings take (for context, don't repeat verbatim): {power_row['writeup']}")
    else:
        lines.append("No current-season power-ranking data available (offseason).")

    context = "\n".join(l for l in lines if l)
    user = (
        f"{context}\n\n"
        "Write a detailed 'Dynasty Story' feature for this franchise — three short paragraphs "
        "(roughly 150-220 words total). Paragraph 1: the franchise's career arc across the seasons "
        "above — where it started, how it's trended. Paragraph 2: the trade history and how the "
        "roster got built (or wasn't built, if self-drafted) — name actual players/picks from the "
        "trade log if there are any. Paragraph 3: where things stand right now and what has to happen "
        "next for this manager. Use the owner's name. No bullet points, no headers, no score numbers "
        "or percentages — write it like a real feature article, not a stat sheet. "
        "Return ONLY the three paragraphs of prose, nothing else — no preamble, no title."
    )
    return user


def main():
    teams_js_text, teams_data = load_teams_js()
    power = load("power") or {}
    power_by_name = {r["name"]: r for r in power.get("board", [])}
    history = load("history") or {"seasons": []}
    trades = load_trades()
    cache = load("articles-cache", {}) or {}

    new_cache = {}
    changed = []
    for owner, row in teams_data.items():
        fp = fingerprint(owner, row, power_by_name.get(owner), trades)
        new_cache[owner] = fp
        if cache.get(owner) == fp:
            continue  # nothing that would change the story has moved
        user = build_prompt(owner, row, power_by_name.get(owner), trades, history)
        text = claude(VOICE, user, max_tokens=900)
        if not text:
            print(f"  {owner}: no API key / call failed — leaving existing article untouched")
            continue
        text = text.strip()
        old = row["article"]
        # replace only this team's "article" value, byte-identical elsewhere.
        # ensure_ascii=False: the file stores literal UTF-8 (em-dashes etc.), not \u escapes.
        old_js = json.dumps(old, ensure_ascii=False)
        new_js = json.dumps(text, ensure_ascii=False)
        block_re = re.compile(
            r'("' + re.escape(owner) + r'":\s*\{.*?"article":\s*)' + re.escape(old_js),
            re.S,
        )
        updated, n = block_re.subn(lambda m: m.group(1) + new_js, teams_js_text, count=1)
        if n == 1:
            teams_js_text = updated
            changed.append(owner)
            print(f"  {owner}: article regenerated ({len(text)} chars)")
        else:
            print(f"  {owner}: WARNING — could not locate article field to replace, skipped")

    (DATA / "articles-cache.json").write_text(json.dumps(new_cache, indent=2))
    if changed:
        TEAMS_JS.write_text(teams_js_text)
        print("wrote js/teams-data.js — updated:", ", ".join(changed))
    else:
        print("no articles needed regeneration")
    return 0


if __name__ == "__main__":
    sys.exit(main())
