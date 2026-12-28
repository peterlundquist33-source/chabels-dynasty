// ============================================
// CHABELS DYNASTY — Dynamic Trade Valuation Engine
// Player values from DYNASTY_DB, pick values based on team record
// ============================================

// Team career records for pick valuation (from history page data)
const TEAM_RECORDS = {
  "Peter": { w: 77, l: 43 },
  "CJ": { w: 41, l: 79 },
  "Schommer": { w: 44, l: 76 },
  "Schu": { w: 19, l: 101 },
  "Noah": { w: 78, l: 42 },
  "Nolan": { w: 54, l: 66 },
  "Logan": { w: 80, l: 40 },
  "Kaleb": { w: 85, l: 35 },
  "Christian/Mitch": { w: 71, l: 49 },
  "Austin": { w: 51, l: 69 }
};

// ===== Accent normalization for player matching =====
function normalizeAccentsTrade(str) {
  return str.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
}

// Player value scale divisor. Hashtag's own `keeper_value` field (per-player,
// already flatter/more realistic than a hand-built rank curve — confirmed
// against the Depth Score analysis showing flat/deep rosters outperform
// star-heavy ones in this points league) is divided by this constant so
// numbers land in the range the old rank-curve/grade-threshold system used
// (top player ~100, replacement-level ~15-20). Pick values (below) are
// derived from the SAME raw keeper_value units via this SAME constant, so
// the two scales stay consistent by construction — tune this one number and
// both move together.
const VALUE_DIVISOR = 25;

// Fallback for a rostered player with zero match in DYNASTY_DB (not a
// name-mismatch — genuinely absent from Hashtag's ~769-player list, e.g.
// deep stash rookies like Rocco Zikarsky). Set below the worst *known*
// keeper_value in the current dataset (~538/25 ≈ 21.5) so a truly-unranked
// player never outvalues a player Hashtag actually bothered to rank.
const UNRANKED_FALLBACK_VALUE = 15;

function findPlayerValue(playerName) {
  if (!playerName || typeof DYNASTY_DB === 'undefined') return 0.5;
  const match = matchDynastyEntry(playerName);
  if (!match) return UNRANKED_FALLBACK_VALUE;
  return playerValueFromEntry(match);
}

// Look up a DYNASTY_DB entry by name: exact match, then suffix-stripped
// match, then a nickname-tolerant match (first-initial/prefix + exact last
// name) to catch cases like "Alex Sarr" (site/Sleeper) vs "Alexandre Sarr"
// (Hashtag) or "Nic Claxton" vs "Nicolas Claxton" — both confirmed misses
// from the 12/28 refresh that a straight name match drops entirely.
function matchDynastyEntry(playerName) {
  if (!playerName || typeof DYNASTY_DB === 'undefined') return null;
  const stripSuffix = s => s.replace(/\s+(jr\.?|sr\.?|ii|iii|iv)$/i, '').trim();
  const clean = normalizeAccentsTrade(playerName.toLowerCase().trim());

  let match = DYNASTY_DB.find(d => normalizeAccentsTrade(d.name.toLowerCase()) === clean);
  if (match) return match;

  const cleaned = stripSuffix(clean);
  match = DYNASTY_DB.find(d => stripSuffix(normalizeAccentsTrade(d.name.toLowerCase())) === cleaned);
  if (match) return match;

  const parts = cleaned.split(/\s+/);
  if (parts.length >= 2) {
    const first = parts[0], last = parts[parts.length - 1];
    match = DYNASTY_DB.find(d => {
      const dp = stripSuffix(normalizeAccentsTrade(d.name.toLowerCase())).split(/\s+/);
      if (dp.length < 2 || dp[dp.length - 1] !== last) return false;
      const dFirst = dp[0];
      return dFirst === first || dFirst.startsWith(first) || first.startsWith(dFirst);
    });
  }
  return match || null;
}

// Convert a DYNASTY_DB entry to a trade value. Primary source is Hashtag's
// own keeper_value (flat, realistic — see VALUE_DIVISOR comment). About 29
// deep-bench players (rank 275+) carry a rank but no keeper_value from the
// scrape; for those, linearly interpolate keeper_value from the nearest
// ranked neighbors that DO have one, so a deep-bench gap never crashes or
// silently returns 0 — it degrades to "about what similarly-ranked players
// are worth."
function playerValueFromEntry(entry) {
  if (!entry) return UNRANKED_FALLBACK_VALUE;
  if (typeof entry.keeper_value === 'number') return entry.keeper_value / VALUE_DIVISOR;
  return interpolateKeeperValue(entry.rank) / VALUE_DIVISOR;
}

function interpolateKeeperValue(rank) {
  if (!rank || typeof DYNASTY_DB === 'undefined' || !DYNASTY_DB.length) return UNRANKED_FALLBACK_VALUE * VALUE_DIVISOR;
  const ranked = DYNASTY_DB.filter(d => typeof d.keeper_value === 'number' && typeof d.rank === 'number')
    .sort((a, b) => a.rank - b.rank);
  if (!ranked.length) return UNRANKED_FALLBACK_VALUE * VALUE_DIVISOR;

  let lo = null, hi = null;
  for (const d of ranked) {
    if (d.rank <= rank) lo = d;
    if (d.rank >= rank && hi === null) hi = d;
  }
  if (lo && hi && lo !== hi) {
    const span = hi.rank - lo.rank;
    const frac = span === 0 ? 0 : (rank - lo.rank) / span;
    return lo.keeper_value + (hi.keeper_value - lo.keeper_value) * frac;
  }
  if (lo) return lo.keeper_value;
  if (hi) return hi.keeper_value;
  return UNRANKED_FALLBACK_VALUE * VALUE_DIVISOR;
}

// Legacy rank-curve. No longer used by findPlayerValue/playerValueFromEntry
// (those use keeper_value now) — kept only so nothing else calling it
// directly still breaks.
function dynastyRankToTradeValue(rank) {
  if (!rank || rank > 450) return 0.5;
  if (rank <= 5) return 120 - (rank - 1) * 8;       // 120, 112, 104, 96, 88
  if (rank <= 15) return 85 - (rank - 5) * 4;        // 85 → 45
  if (rank <= 30) return 45 - (rank - 15) * 1.5;     // 45 → 22.5
  if (rank <= 60) return 22.5 - (rank - 30) * 0.4;   // 22.5 → 10.5
  if (rank <= 100) return 10.5 - (rank - 60) * 0.15; // 10.5 → 4.5
  if (rank <= 150) return 4.5 - (rank - 100) * 0.05; // 4.5 → 2
  if (rank <= 250) return 2 - (rank - 150) * 0.01;   // 2 → 1
  return 0.5;
}

// ===== Dynamic Pick Valuation =====
// Rebuilt 12/28 against empirical data: cross-referenced every player_id from
// the 3 true rookie drafts in data/drafts.json (2024 linear/40, 2025
// linear/40, 2026 linear/40 — each a standard 10-team x 4-round incoming
// rookie-class draft) through data/players.json -> data/rankings-dynasty.json
// to see what each pick slot actually turned into in today's keeper_value
// terms (120 picks total, 8 unmatched busts/departures excluded). The other
// two "snake" drafts in data/drafts.json (2023, 25 rounds/250 picks; 2025,
// 7 rounds/70 picks) are NOT rookie drafts — their round-1 picks are
// established vets (Jokic, Luka, Claxton, Derrick White, etc.), confirming
// they're startup/supplemental vet drafts, so they're excluded from this
// comp entirely.
//
// Empirical average keeper_value by round, true rookie-draft picks only:
//   Round 1: 1550 (n=27)   Round 2: 1170 (n=30)
//   Round 3: 1058 (n=29)   Round 4: 1021 (n=26)
// Round 1 front half (picks 1-5, worse teams that season) averaged 1680
// (n=15) vs back half (picks 6-10, better teams) averaging 1388 (n=12) — a
// real ~1.21x spread driven by draft slot/team strength. That spread is used
// to calibrate strengthMult below against the league's actual two extremes:
// Schu (19-101, .158 win%, historically picks ~1st) and Kaleb (85-35, .708
// win%, historically picks ~10th). Sample sizes are small (n=3-16 per
// bucket) so treat these as directional, not precise.
const PICK_ROUND_BASE_RAW = { 1: 1550, 2: 1170, 3: 1058, 4: 1021 };

// Strength multiplier calibrated so Schu's win% (.158) maps to the empirical
// round-1 front-half/overall ratio (1680/1550 ≈ 1.16) and Kaleb's win%
// (.708) maps to the back-half ratio (1388/1550 ≈ 0.819) — i.e. Schu's own
// 1st round pick lands almost exactly at the empirically-observed pick-1-5
// value, and Kaleb's lands at the pick-6-10 value, by construction. This
// also fixes the inversion Peter flagged: under the old formula Schu's own
// 1st (≈56.7) was worth LESS than a replacement-level rank-100 player; now
// Schu's 1st ≈ 1550/25*1.16 ≈ 71.9, clearly above a rank-100 player (≈58).
const STRENGTH_WORST = { winPct: 0.158, mult: 1.16 };  // Schu
const STRENGTH_BEST  = { winPct: 0.708, mult: 0.819 }; // Kaleb
const STRENGTH_SLOPE = (STRENGTH_BEST.mult - STRENGTH_WORST.mult) / (STRENGTH_BEST.winPct - STRENGTH_WORST.winPct);

function strengthMultFromWinPct(winPct) {
  const raw = STRENGTH_WORST.mult + STRENGTH_SLOPE * (winPct - STRENGTH_WORST.winPct);
  return Math.max(0.6, Math.min(1.35, raw)); // safety rails outside the known win% range
}

// Pick value = round baseline (already in raw keeper_value units) x original
// team's strength multiplier (worse record = higher future pick = more
// value).
function getPickValue(round, origTeam) {
  const rec = TEAM_RECORDS[origTeam];
  const winPct = rec ? (rec.w / ((rec.w + rec.l) || 1)) : 0.45; // unknown team = roughly league-average record
  const strengthMult = strengthMultFromWinPct(winPct);
  return getBasePickValue(round) * strengthMult;
}

// Base pick values, in player-value units (raw keeper_value / VALUE_DIVISOR)
// — see PICK_ROUND_BASE_RAW above for the empirical grounding.
function getBasePickValue(round) {
  const raw = PICK_ROUND_BASE_RAW[round] || PICK_ROUND_BASE_RAW[4];
  return raw / VALUE_DIVISOR;
}

// ===== Grade Calculation =====
// Thresholds rescaled 12/28 alongside the player/pick value rebuild above.
// Under the old steep rank curve, most individual assets were worth single
// digits, so a multi-asset trade's |diff| rarely cleared ~60. Under the new
// flat keeper_value scale every rostered player carries real value
// (15-100+), so the SAME 19 historical trades now produce |diff| in the
// ~5-175 range purely from summing more, bigger numbers — not from any
// change in how lopsided they actually were. Re-running all 19 historical
// trades (js/trades-data.js) through the rebuilt engine and sweeping
// threshold sets, these values were chosen because they reproduce a
// believable spread (1 EVEN / 4 SLIGHT EDGE / 8 CLEAR WIN / 4 ROBBERY /
// 2 HEIST out of 19) rather than collapsing almost everything into
// ROBBERY/HEIST (which happened at the old absolute thresholds) or almost
// everything into CLEAR WIN (which happened at a too-generous rescale).
function getTradeGrade(diff) {
  const absDiff = Math.abs(diff);
  if (absDiff < 10)  return { label: "EVEN", color: "#888", bg: "rgba(136,136,136,0.1)", border: "#888" };
  if (absDiff < 30)  return { label: "SLIGHT EDGE", color: "#aaa", bg: "rgba(170,170,170,0.1)", border: "#aaa" };
  if (absDiff < 60)  return { label: "CLEAR WIN", color: "#ffd700", bg: "rgba(255,215,0,0.1)", border: "#ffd700" };
  if (absDiff < 100) return { label: "ROBBERY", color: "#ff8800", bg: "rgba(255,136,0,0.15)", border: "#ff8800" };
  return { label: "HEIST", color: "#ff4444", bg: "rgba(255,68,68,0.15)", border: "#ff4444" };
}

// ===== Render Trades =====
function renderDynamicTrades(containerId) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (typeof TRADES === 'undefined' || typeof DYNASTY_DB === 'undefined') {
    el.innerHTML = '<p style="color:#999;">Trade data not loaded.</p>';
    return;
  }

  // Value each trade
  const valued = TRADES.map(trade => {
    function assetValue(a) {
      if (a.type === 'player') return findPlayerValue(a.name);
      if (a.type === 'pick') {
        // If pick was used and we know the player, value as the player
        if (a.draftedPlayer) return findPlayerValue(a.draftedPlayer);
        // Future pick — use dynamic pick formula
        return getPickValue(a.pickRound, a.pickOrigTeam);
      }
      return 0;
    }
    const s1val = trade.side1.assets.reduce((sum, a) => sum + assetValue(a), 0);
    const s2val = trade.side2.assets.reduce((sum, a) => sum + assetValue(a), 0);
    
    const diff = s2val - s1val;
    const winner = diff > 2 ? trade.side2.team : (diff < -2 ? trade.side1.team : null);
    
    return { ...trade, s1val, s2val, diff, absDiff: Math.abs(diff), winner };
  });

  // Sort by most lopsided first
  valued.sort((a, b) => b.absDiff - a.absDiff);

  // Legend
  let html = `<div style="display:flex;gap:0.75rem;flex-wrap:wrap;margin-bottom:1.5rem;">
    <span style="background:rgba(136,136,136,0.1);border:1px solid #888;padding:0.3rem 0.75rem;border-radius:4px;font-size:0.8rem;color:#888;font-weight:700;">EVEN</span>
    <span style="background:rgba(170,170,170,0.1);border:1px solid #aaa;padding:0.3rem 0.75rem;border-radius:4px;font-size:0.8rem;color:#aaa;font-weight:700;">SLIGHT EDGE</span>
    <span style="background:rgba(255,215,0,0.1);border:1px solid #ffd700;padding:0.3rem 0.75rem;border-radius:4px;font-size:0.8rem;color:#ffd700;font-weight:700;">CLEAR WIN</span>
    <span style="background:rgba(255,136,0,0.15);border:1px solid #ff8800;padding:0.3rem 0.75rem;border-radius:4px;font-size:0.8rem;color:#ff8800;font-weight:700;">ROBBERY</span>
    <span style="background:rgba(255,68,68,0.15);border:1px solid #ff4444;padding:0.3rem 0.75rem;border-radius:4px;font-size:0.8rem;color:#ff4444;font-weight:700;">HEIST</span>
  </div>
  <p style="color:var(--gray-text);font-size:0.8rem;margin-bottom:1.5rem;font-style:italic;">
    Player values from Hashtag Basketball Points League Dynasty Rankings. Pick values weighted by round and original team's career record (worse team = higher pick = more value). 3rd/4th rounders valued as dart throws.
  </p>`;

  valued.forEach((t, i) => {
    const grade = getTradeGrade(t.diff);
    const cardId = `trade-card-${i}`;

    function assetHtml(asset) {
      if (asset.type === 'player') {
        const val = findPlayerValue(asset.name).toFixed(1);
        return `<span style="display:inline-block;background:rgba(212,175,55,0.1);padding:2px 8px;border-radius:4px;margin:2px;font-size:0.85rem;"><strong>${asset.name}</strong> <span style="color:var(--gold);font-size:0.75rem;">(${val})</span></span>`;
      } else {
        const val = asset.draftedPlayer ? findPlayerValue(asset.draftedPlayer).toFixed(1) : getPickValue(asset.pickRound, asset.pickOrigTeam).toFixed(1);
        const drafted = asset.draftedPlayer ? ` → <strong>${asset.draftedPlayer}</strong>` : '';
        return `<span style="display:inline-block;background:rgba(100,200,100,0.1);border:1px solid rgba(100,200,100,0.2);padding:2px 8px;border-radius:4px;margin:2px;font-size:0.8rem;color:#7ddf7d;">🎯 ${asset.pickSeason} Rd${asset.pickRound} (${asset.pickOrigTeam}'s)${drafted} <span style="opacity:0.7;">(${val})</span></span>`;
      }
    }

    const s1assets = t.side1.assets.map(assetHtml).join(' ');
    const s2assets = t.side2.assets.map(assetHtml).join(' ');
    
    const winnerText = t.winner 
      ? `<span style="color:${grade.color};font-weight:700;">Winner: ${t.winner}</span> <span style="color:var(--gray-text);font-size:0.8rem;">(+${t.absDiff.toFixed(1)})</span>`
      : `<span style="color:#888;font-weight:700;">Even Trade</span>`;

    html += `<div style="background:var(--dark);border:1px solid rgba(212,175,55,0.12);border-radius:12px;margin-bottom:1rem;overflow:hidden;cursor:pointer;" onclick="var d=document.getElementById('${cardId}');var ic=this.querySelector('.te');d.style.display=d.style.display==='none'?'block':'none';ic.textContent=d.style.display==='none'?'\\u25B6':'\\u25BC';">
      <div style="display:flex;align-items:center;gap:1rem;padding:1rem 1.5rem;">
        <div style="color:var(--gold);font-weight:700;font-size:1.3rem;min-width:35px;">#${i+1}</div>
        <div style="flex:1;"><div style="font-weight:600;margin-bottom:0.15rem;">${t.teams}</div>
          <div style="font-size:0.8rem;color:var(--gray-text);">${t.season} • ${t.date}</div></div>
        <div style="background:${grade.bg};border:1px solid ${grade.border};padding:0.25rem 0.75rem;border-radius:4px;font-size:0.75rem;font-weight:700;color:${grade.color};letter-spacing:1px;">${grade.label}</div>
        <span class="te" style="color:var(--gray-text);font-size:0.8rem;">▶</span></div>
      <div id="${cardId}" style="display:none;padding:0 1.5rem 1.25rem;border-top:1px solid rgba(255,255,255,0.05);">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:1rem;margin-top:1rem;">
          <div><div style="font-weight:600;color:var(--white);margin-bottom:0.5rem;">${t.side1.team} received <span style="color:var(--gold);font-size:0.8rem;">(${t.s1val.toFixed(1)})</span></div>${s1assets}</div>
          <div><div style="font-weight:600;color:var(--white);margin-bottom:0.5rem;">${t.side2.team} received <span style="color:var(--gold);font-size:0.8rem;">(${t.s2val.toFixed(1)})</span></div>${s2assets}</div></div>
        <div style="margin-top:0.75rem;text-align:center;">${winnerText}</div></div></div>`;
  });

  el.innerHTML = html;
}
