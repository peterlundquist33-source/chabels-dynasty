/* Chabels Dynasty — "Dynasty Roulette" mini-game, v2.1.
   Ten rounds. Every round drops a bingo ball on a FRESH random manager +
   a fresh random past completed season (2023/2024/2025) — both independently
   re-rolled each round, never a fixed pool for the whole draft. You see that
   manager's real roster at that season's end-of-regular-season snapshot and
   draft ONE player from it into any open slot of the league's real 10-man
   Lock-In format (PG/SG/G/SF/PF/F/C/UTIL/UTIL/UTIL — data/league.json's own
   roster_positions, same slots tools/power.py's best_lineup() uses), on a
   $500 total salary cap. Ten independent spins, one franken-roster.

   REROLLS: v1/v2 had a "Skip This Round" escape hatch. Per Peter's request,
   that's gone — instead every round grants 1 reroll of the manager and 1
   reroll of the season, independently, reset fresh at the start of every
   round (not a once-per-game resource). Use them for anything, any round;
   they're not gated to the unaffordable case. If both get burned and the
   round is STILL genuinely unplayable (nothing affordable/eligible), that's
   fine — the existing incomplete-roster/capped-grade handling at the end
   already covers any round that ends without a pick, same as it always has.
   No second fallback is layered on top of that.

   REVEAL: the manager and season each get their own bingo-cage draw — a
   round orb with a jumble of filler balls tumbling inside it, plus one
   labeled winner ball that separates from the pack and drops out through a
   chute into a resting slot where the real manager name / season label
   settles and reads clearly. See the "bingo cage" section below.

   SALARY: each player's price is derived client-side from the `value` field
   already computed by tools/roulette_data.py (that's his real Lock-In weekly
   value for that season — no valuation is recomputed here). See salary()
   below for the scale and the reasoning; it does not touch the data file.

   GRADING: at the end, every player revealed across all 10 rounds (drafted
   or not, including anything revealed by a reroll) is pooled and run through
   a budget-aware greedy fill — scarcest slot first, same ordering spirit as
   tools/power.py's SLOT_ORDER/best_lineup() — to find the best COMPLETE
   10-man lineup that still fits under $500. That's the ceiling you're graded
   against: the best $500 team buildable from exactly what you saw this game,
   same spirit as v1's bestPossible() but using the real multi-slot format and
   respecting the budget that is now the whole point of the game.

   This page is a standalone toy — it only reads its own data file. */
(function () {
  "use strict";

  /* ---------------------------------------------------------------- model */

  // The league's real 10 starting Lock-In slots (data/league.json's
  // roster_positions minus BN/IR/TAXI — identical to tools/power.py's
  // STARTER_SLOTS_DEFAULT). Index-based so the three UTILs can coexist.
  var ROSTER_SLOTS = ["PG", "SG", "G", "SF", "PF", "F", "C", "UTIL", "UTIL", "UTIL"];

  // slot -> which of the 5 classic positions (data's classic_positions) fit it.
  // Same mapping as tools/power.py's SLOT_ELIGIBLE, trimmed to the slot types
  // this league's format actually uses (no FC/GF here).
  var SLOT_ELIGIBLE = {
    PG: ["PG"], SG: ["SG"], SF: ["SF"], PF: ["PF"], C: ["C"],
    G: ["PG", "SG"], F: ["SF", "PF"],
    UTIL: ["PG", "SG", "SF", "PF", "C"]
  };

  // Scarcest-slot-first fill order for the budget-aware ceiling calc, same
  // spirit as tools/power.py's SLOT_ORDER (fill the slot fewest players can
  // cover before burning a scarce fit on a flex spot).
  var FILL_ORDER = ["C", "PG", "SG", "SF", "PF", "G", "F", "UTIL", "UTIL", "UTIL"];

  var ROUNDS = 10;
  var BUDGET = 500;

  /* ------------------------------------------------------------- salary
     salary(value): $500 / 10 picks = $50/pick average. Values in this data
     run roughly 0-91 (median ~31, top end ~85-91). A flat/linear scale makes
     every pick cheap relative to budget and creates no real tension — you
     could just always take the best value on the board every round and
     still have money left. A convex scale (base + linear + quadratic term)
     keeps replacement-level/bench players cheap (floor $5) so a complete
     roster is always realistically affordable, while making elite value
     (80-90) cost 40%+ of the ENTIRE budget on its own — so grabbing 2-3
     studs early genuinely forces cheap/replacement picks the rest of the
     draft. Tuned + sanity-checked against simulated playthroughs (see the
     report this shipped with); "always take the best value in the pool"
     reliably BUSTS the budget before filling 10 slots, while a
     budget-aware strategy reliably finishes near $500 with a complete
     lineup. That's the intended tension. */
  function salary(value) {
    var v = Math.max(0, value || 0);
    return Math.max(5, Math.round(5 + 0.5 * v + 0.02 * v * v));
  }

  /* ---------------------------------------------------------------- misc */

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function rand(arr) { return arr[Math.floor(Math.random() * arr.length)]; }
  function money(n) { return "$" + Math.round(n); }

  var DATA = null;        // data/roulette-rosters.json
  var MANAGERS = [];
  var SEASON_ITEMS = [];  // eligible season strings, e.g. ["2023","2024","2025"]
  var game = null;

  /* ------------------------------------------------------------- game state */

  function newGame() {
    return {
      round: 0,                // rounds completed (balls dropped), 0..ROUNDS
      budget: BUDGET,
      lineup: ROSTER_SLOTS.map(function (slot) { return { slot: slot, player: null, salary: 0 }; }),
      takenIds: {},             // playerId -> true, once drafted never reappears
      seen: {},                 // "id|season" -> player row, every card ever revealed
      phase: "idle",            // idle (ready to drop) | dropping | revealed (pool shown) | done
      current: null             // {manager, season, pool, rerollManagerLeft, rerollSeasonLeft} for the live round
    };
  }

  function poolFor(manager, season) {
    return (DATA.seasons[season].managers[manager] || []).filter(function (p) {
      return !p.unusable && !game.takenIds[p.id];
    });
  }

  function openIndices() {
    var out = [];
    game.lineup.forEach(function (e, i) { if (!e.player) out.push(i); });
    return out;
  }

  function openLabels() {
    var labels = {};
    openIndices().forEach(function (i) { labels[game.lineup[i].slot] = true; });
    return Object.keys(labels);
  }

  function firstOpenIndexForLabel(label) {
    for (var i = 0; i < game.lineup.length; i++) {
      if (game.lineup[i].slot === label && !game.lineup[i].player) return i;
    }
    return -1;
  }

  function eligibleLabelsFor(player, labels) {
    return labels.filter(function (label) {
      var elig = SLOT_ELIGIBLE[label];
      return player.classic_positions.some(function (cp) { return elig.indexOf(cp) !== -1; });
    });
  }

  function recordSeen(pool, season) {
    pool.forEach(function (p) {
      var key = p.id + "|" + season;
      if (!game.seen[key]) game.seen[key] = { id: p.id, name: p.name, classic_positions: p.classic_positions, value: p.value, mu: p.mu, season: season, _key: key };
    });
  }

  function seasonLabel(s) { return s + "–" + (parseInt(s, 10) + 1); }

  /* ----------------------------------------------------------- bingo cage

     Each of the two draws (manager, season) gets its own cage: a round orb
     (.dr-cage-orb, purely decorative) holding a jumble of small filler balls
     plus one labeled winner ball, all positioned by percentage inside a
     fixed-size .dr-cage-wrap and jittered with a small randomized CSS
     "jiggle" animation (no physics, just a few keyframe wobbles + randomized
     duration/delay per ball so they don't move in lockstep — "moving around
     an orb just like bingo does"). After a tumble phase the winner ball's
     animation is cleared and a CSS transition carries it from its last
     jittered spot down through the .dr-cage-chute into the .dr-cage-slot
     below, where it settles into a bigger, clearly-readable pill showing the
     real manager name or season label — that's the only ball that ever
     carries real text; the fillers are plain numbered placeholders. */

  var CAGE_FILLERS = 9;     // plus the 1 winner ball = 10 balls tumbling, "reads as bingo" without clutter
  var CAGE_EXIT_MS = 700;   // winner's travel time from the orb, through the chute, into the slot

  // Random point inside the orb's visual footprint, as % of the cage wrap
  // (wrap origin = orb origin). Biased away from dead-center and the rim.
  function cageBallPos() {
    var a = Math.random() * Math.PI * 2;
    var k = Math.sqrt(0.15 + Math.random() * 0.7);
    return { left: 50 + Math.cos(a) * 32 * k, top: 30 + Math.sin(a) * 23 * k };
  }

  function cageHTML(cageId, caption) {
    return '<div class="dr-cage-col"><span class="dr-cage-caption">' + esc(caption) + '</span>' +
      '<div class="dr-cage-wrap" id="' + cageId + '-wrap">' +
        '<div class="dr-cage-orb" id="' + cageId + '-orb"></div>' +
        '<div class="dr-cage-chute"></div>' +
        '<div class="dr-cage-slot" id="' + cageId + '-slot"><span class="dr-cage-slot-hint">?</span></div>' +
      '</div></div>';
  }

  /* Spins `cageId`'s orb with filler balls + one labeled winner ball for
     `spinMs`, then separates the winner and drops it through the chute into
     the slot, where it settles under a clearly-readable label. Always
     rebuilds the ball set fresh (so repeat draws — including a solo reroll
     of just this cage — look the same way every time). Falls back to firing
     `cb` on a timeout if transitionend never arrives (e.g. no real layout
     engine, as in a jsdom test). */
  function spinCage(cageId, label, spinMs, cb) {
    var wrap = document.getElementById(cageId + "-wrap");
    var slot = document.getElementById(cageId + "-slot");
    if (!wrap || !slot) { cb(); return; }

    wrap.querySelectorAll(".dr-cage-ball").forEach(function (b) { b.remove(); });
    slot.innerHTML = '<span class="dr-cage-slot-hint">?</span>';

    var fillers = [];
    for (var i = 0; i < CAGE_FILLERS; i++) {
      var pos = cageBallPos();
      var b = document.createElement("div");
      b.className = "dr-cage-ball dr-cage-ball-filler dr-cage-jig-" + (1 + (i % 3));
      b.style.left = pos.left + "%";
      b.style.top = pos.top + "%";
      b.style.animationDuration = (0.85 + Math.random() * 0.55) + "s";
      b.style.animationDelay = "-" + (Math.random() * 1.2).toFixed(2) + "s";
      b.textContent = String(i + 1);
      wrap.appendChild(b);
      fillers.push(b);
    }

    // During the tumble the winner ball must read exactly like a filler —
    // same class, same numbered-placeholder look, no manager/season text —
    // so there's nothing to spot before it drops. It only gets labeled the
    // instant it breaks away below (see the "reveal" comment in the
    // setTimeout), right as the drop-out transition begins.
    var winPos = cageBallPos();
    var winner = document.createElement("div");
    winner.className = "dr-cage-ball dr-cage-ball-filler dr-cage-jig-2";
    winner.style.left = winPos.left + "%";
    winner.style.top = winPos.top + "%";
    winner.style.animationDuration = "1.05s";
    winner.style.animationDelay = "-0.4s";
    winner.textContent = String(CAGE_FILLERS + 1);
    wrap.appendChild(winner);

    setTimeout(function () {
      fillers.forEach(function (f) { f.style.animation = "none"; f.classList.add("dr-cage-ball-idle"); });
      winner.style.animation = "none";
      void winner.offsetWidth; /* force reflow before the transition takes over */
      winner.style.transition = "left " + CAGE_EXIT_MS + "ms cubic-bezier(0.34,1.1,0.64,1), top " + CAGE_EXIT_MS + "ms cubic-bezier(0.34,1.1,0.64,1)";
      // Reveal: swap from the blank filler look to the real labeled winner
      // look right as it breaks away and starts moving toward the chute —
      // not a moment before.
      winner.classList.remove("dr-cage-ball-filler");
      winner.classList.add("dr-cage-ball-winner");
      winner.textContent = label;
      winner.classList.add("dr-cage-ball-exit");
      var raf = window.requestAnimationFrame || function (f) { setTimeout(f, 0); };
      raf(function () {
        winner.style.left = "50%";
        winner.style.top = "85%";
      });
      var finished = false;
      function land() {
        if (finished) return;
        finished = true;
        winner.classList.add("dr-cage-ball-settled");
        cb();
      }
      function onEnd(e) { if (e.target !== winner || e.propertyName !== "top") return; winner.removeEventListener("transitionend", onEnd); land(); }
      winner.addEventListener("transitionend", onEnd);
      setTimeout(land, CAGE_EXIT_MS + 400);
    }, spinMs);
  }

  /* -------------------------------------------------------------- rounds */

  function startRound() {
    var manager = rand(MANAGERS), season = rand(SEASON_ITEMS);
    var pool = poolFor(manager, season);
    recordSeen(pool, season);
    game.current = { manager: manager, season: season, pool: pool, rerollManagerLeft: 1, rerollSeasonLeft: 1 };
    game.phase = "dropping";
    renderBoard(); // paints the cages (empty orbs) + pool pane so spinCage has DOM to animate

    var el = document.getElementById("dr-round-stage");
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });

    var remaining = 2;
    function doneOne() { remaining--; if (remaining === 0) { game.phase = "revealed"; renderRevealedPool(); } }
    // Longer, more dramatic tumble than the old instant-feeling lottery drop
    // (that was ~0.5s; this is ~2.6s per cage) — it fires every round now,
    // potentially more than once with rerolls, so it needs to read as a real
    // moment of suspense rather than a blip.
    spinCage("dr-cage-manager", manager, 1950, doneOne);
    spinCage("dr-cage-season", seasonLabel(season), 1700, doneOne);
  }

  /* Rerolls just the manager or just the season (`which`), keeping the other
     half of the pair fixed, consumes that round's single reroll of that
     type, and re-spins only that one cage — the other cage's already-
     settled ball is left untouched. */
  function rerollField(which) {
    if (!game.current) return;
    if (which === "manager" && !game.current.rerollManagerLeft) return;
    if (which === "season" && !game.current.rerollSeasonLeft) return;

    if (which === "manager") {
      game.current.rerollManagerLeft = 0;
      game.current.manager = rand(MANAGERS);
    } else {
      game.current.rerollSeasonLeft = 0;
      game.current.season = rand(SEASON_ITEMS);
    }
    var pool = poolFor(game.current.manager, game.current.season);
    recordSeen(pool, game.current.season);
    game.current.pool = pool;
    game.phase = "dropping";

    var poolWrap = document.getElementById("dr-pool-wrap");
    if (poolWrap) poolWrap.innerHTML = '<p class="dr-pool-banner dr-pool-banner-spin">Re-drawing the ' + (which === "manager" ? "manager" : "season") + '&hellip;</p>';

    var cageId = which === "manager" ? "dr-cage-manager" : "dr-cage-season";
    var label = which === "manager" ? game.current.manager : seasonLabel(game.current.season);
    spinCage(cageId, label, 1850, function () {
      game.phase = "revealed";
      renderRevealedPool();
    });
  }

  function draftPick(playerId, label) {
    if (!game.current) return;
    var p = game.current.pool.filter(function (x) { return x.id === playerId; })[0];
    if (!p) return;
    var idx = firstOpenIndexForLabel(label);
    if (idx === -1) return;
    var sal = salary(p.value);
    if (sal > game.budget) return;
    game.lineup[idx].player = p;
    game.lineup[idx].salary = sal;
    game.budget -= sal;
    game.takenIds[p.id] = true;
    advanceRound();
  }

  function advanceRound() {
    game.round++;
    game.current = null;
    game.phase = (game.round >= ROUNDS || openIndices().length === 0) ? "done" : "idle";
    renderBoard();
  }

  /* -------------------------------------------------------------- render */

  function lineupGridHTML() {
    return '<div class="dr-lineup10">' + game.lineup.map(function (e) {
      if (!e.player) return '<div class="dr-lineup-slot dr-lineup-empty"><span class="dr-lineup-slot-label">' + e.slot + '</span><span class="dr-lineup-empty-txt">open</span></div>';
      return '<div class="dr-lineup-slot">' +
        '<span class="dr-lineup-slot-label">' + e.slot + '</span>' +
        '<span class="dr-lineup-name">' + esc(e.player.name) + '</span>' +
        '<span class="dr-lineup-val">' + e.player.value.toFixed(1) + ' val &middot; ' + money(e.salary) + '</span>' +
      '</div>';
    }).join("") + '</div>';
  }

  function statusBarHTML() {
    var filled = openIndices().length === 0 ? ROSTER_SLOTS.length : ROSTER_SLOTS.length - openIndices().length;
    return '<div class="dr-status-bar">' +
      '<div class="dr-status-pill"><span>Round</span><b>' + Math.min(game.round + (game.phase === "done" ? 0 : 1), ROUNDS) + ' / ' + ROUNDS + '</b></div>' +
      '<div class="dr-status-pill"><span>Filled</span><b>' + filled + ' / ' + ROSTER_SLOTS.length + '</b></div>' +
      '<div class="dr-status-pill dr-status-budget"><span>Budget left</span><b>' + money(game.budget) + '</b></div>' +
    '</div>';
  }

  function playerCard(p, labels) {
    var sal = salary(p.value);
    var fits = eligibleLabelsFor(p, labels);
    var gpNote = p.gp ? (p.gp + " GP") : "did not play";
    var actions, cardClass = "dr-card";
    if (!fits.length) {
      actions = '<span class="dr-no-slot">no open slot</span>';
      cardClass += " dr-card-dead";
    } else if (sal > game.budget) {
      var short = sal - game.budget;
      actions = '<span class="dr-card-unafford">' + money(short) + ' over budget &mdash; costs ' + money(sal) + ', you have ' + money(game.budget) + '</span>';
      cardClass += " dr-card-unafford-card";
    } else {
      actions = fits.map(function (label) {
        return '<button class="dr-btn dr-btn-pick" data-id="' + esc(p.id) + '" data-slot="' + label + '">Draft at ' + label + '</button>';
      }).join("");
    }
    return '<div class="' + cardClass + '">' +
      '<div class="dr-card-top">' +
        '<span class="dr-card-name">' + esc(p.name) + '</span>' +
        '<span class="dr-card-pos">' + p.classic_positions.map(esc).join(" / ") + '</span>' +
      '</div>' +
      '<div class="dr-card-stats">' +
        '<span class="dr-card-salary">' + money(sal) + '</span>' +
        '<span><b>' + p.value.toFixed(1) + '</b> weekly</span>' +
        '<span>' + p.mu.toFixed(1) + ' avg</span>' +
        '<span class="dr-card-gp">' + gpNote + '</span>' +
      '</div>' +
      '<div class="dr-card-actions">' + actions + '</div>' +
    '</div>';
  }

  function renderRevealedPool() {
    var el = document.getElementById("dr-pool-wrap");
    if (!el) return;
    var labels = openLabels();
    var pool = game.current.pool.slice().sort(function (a, b) { return b.value - a.value; });
    var viable = pool.filter(function (p) {
      return eligibleLabelsFor(p, labels).length > 0 && salary(p.value) <= game.budget;
    });

    var banner = "";
    if (!pool.length) {
      banner = '<p class="dr-pool-banner">Nothing usable left in this exact roster snapshot.</p>';
    } else if (!viable.length) {
      banner = '<p class="dr-pool-banner">Nothing in this round fits an open slot within your ' + money(game.budget) + ' budget &mdash; every option below is either the wrong position for what’s open or too expensive.</p>';
    }

    // No more "Skip This Round" — every round gets 1 reroll of the manager
    // and 1 of the season, usable for anything, any time this round. Only
    // in the rare case both are already spent AND nothing here is viable is
    // there truly nothing left to do but move on; the lineup just ends this
    // round with one fewer pick, same as the existing incomplete-roster
    // handling already expects.
    var rerollsLeft = (game.current.rerollManagerLeft ? 1 : 0) + (game.current.rerollSeasonLeft ? 1 : 0);
    var stuck = !viable.length && rerollsLeft === 0;

    var actionsHTML;
    if (stuck) {
      actionsHTML = '<div class="dr-draft-actions">' +
        '<button class="dr-btn dr-btn-primary" id="dr-force-advance">Move To Next Round</button>' +
      '</div>';
    } else {
      actionsHTML = '<div class="dr-draft-actions">' +
        '<button class="dr-btn dr-btn-ghost" id="dr-reroll-manager"' + (game.current.rerollManagerLeft ? '' : ' disabled') + '>Reroll Manager <span>' + (game.current.rerollManagerLeft ? '1 left' : 'used') + '</span></button>' +
        '<button class="dr-btn dr-btn-ghost" id="dr-reroll-season"' + (game.current.rerollSeasonLeft ? '' : ' disabled') + '>Reroll Season <span>' + (game.current.rerollSeasonLeft ? '1 left' : 'used') + '</span></button>' +
      '</div>';
    }

    el.innerHTML =
      '<div class="dr-reveal-banner">' +
        '<span class="dr-reveal-who">' + esc(game.current.manager) + '</span>' +
        '<span class="dr-reveal-plus">+</span>' +
        '<span class="dr-reveal-who">' + seasonLabel(game.current.season) + '</span>' +
      '</div>' +
      banner +
      (stuck ? '<p class="dr-pool-banner dr-pool-banner-stuck">Both rerolls used and nothing here is affordable or eligible &mdash; this round comes up empty.</p>' : '') +
      actionsHTML +
      '<div class="dr-pool">' + pool.map(function (p) { return playerCard(p, labels); }).join("") + '</div>';

    el.querySelectorAll(".dr-btn-pick").forEach(function (btn) {
      btn.onclick = function () { draftPick(btn.getAttribute("data-id"), btn.getAttribute("data-slot")); };
    });
    if (stuck) {
      var fa = document.getElementById("dr-force-advance");
      if (fa) fa.onclick = function () { advanceRound(); };
    } else {
      var rm = document.getElementById("dr-reroll-manager");
      if (rm) rm.onclick = function () { rerollField("manager"); };
      var rs = document.getElementById("dr-reroll-season");
      if (rs) rs.onclick = function () { rerollField("season"); };
    }
  }

  function renderBoard() {
    var el = document.getElementById("dr-game");
    if (!el) return;

    if (game.phase === "done") {
      el.innerHTML =
        statusBarHTML() + lineupGridHTML() +
        '<div class="dr-draft-actions" style="margin-top:1rem;">' +
          '<button class="dr-btn dr-btn-primary" id="dr-finish">Finish &amp; Grade</button>' +
        '</div>';
      document.getElementById("dr-finish").onclick = function () { renderGrade(); };
      return;
    }

    if ((game.phase === "dropping" || game.phase === "revealed") && game.current) {
      el.innerHTML =
        statusBarHTML() + lineupGridHTML() +
        '<div id="dr-round-stage">' +
          '<div class="dr-cages-row">' +
            cageHTML("dr-cage-manager", "Manager") +
            cageHTML("dr-cage-season", "Season") +
          '</div>' +
          '<div id="dr-pool-wrap"></div>' +
        '</div>';
      if (game.phase === "revealed") renderRevealedPool();
      return;
    }

    // idle: ready to drop the next ball (or the very first one)
    el.innerHTML =
      statusBarHTML() + lineupGridHTML() +
      '<div id="dr-round-stage">' +
        '<div class="dr-start-wrap">' +
          '<button class="dr-btn dr-btn-primary" id="dr-drop-btn">' +
            (game.round === 0 ? "Drop The First Ball" : "Drop Round " + (game.round + 1) + "’s Ball") +
          '</button>' +
        '</div>' +
        '<p class="dr-reroll-hint">Each round you get 1 reroll of the manager and 1 reroll of the season, if the draw doesn’t go your way.</p>' +
      '</div>';
    var btn = document.getElementById("dr-drop-btn");
    if (btn) btn.onclick = function () { btn.disabled = true; startRound(); };
  }

  /* -------------------------------------------------------------- grading */

  /* Budget-aware greedy fill over every player revealed this game (drafted
     or not) — the best COMPLETE 10-man lineup obtainable under the $500 cap
     from exactly what you saw. Scarcest slot first (FILL_ORDER), and within
     a slot prefer value but penalize eating into the average budget left
     per remaining slot, so the fill reliably finishes all 10 rather than
     blowing the budget on the first few slots the way pure greedy-by-value
     would (see tools/roulette_data.py-adjacent sanity sim in the ship report). */
  function computeCeiling(seenMap, budget) {
    var cands = Object.keys(seenMap).map(function (k) { return seenMap[k]; });
    var used = {}, remaining = budget, total = 0, filled = 0;
    var n = FILL_ORDER.length;
    FILL_ORDER.forEach(function (slot, i) {
      var remainingSlots = n - i;
      var avgLeft = remaining / Math.max(1, remainingSlots);
      var elig = SLOT_ELIGIBLE[slot];
      var best = null, bestScore = -Infinity;
      cands.forEach(function (p) {
        if (used[p._key]) return;
        var fits = p.classic_positions.some(function (cp) { return elig.indexOf(cp) !== -1; });
        if (!fits) return;
        var sal = salary(p.value);
        if (sal > remaining) return;
        var score = p.value - 1.4 * Math.max(0, sal - avgLeft);
        if (score > bestScore) { bestScore = score; best = p; }
      });
      if (best) {
        used[best._key] = true;
        remaining -= salary(best.value);
        total += best.value;
        filled++;
      }
    });
    return { total: total, filled: filled, remaining: remaining };
  }

  var GRADE_RANK = ["F", "D", "C", "B", "A", "S"];
  function capGrade(g, maxG) {
    return GRADE_RANK.indexOf(g) > GRADE_RANK.indexOf(maxG) ? maxG : g;
  }

  function letterGrade(pct) {
    if (pct >= 0.95) return "S";
    if (pct >= 0.85) return "A";
    if (pct >= 0.75) return "B";
    if (pct >= 0.65) return "C";
    if (pct >= 0.50) return "D";
    return "F";
  }

  var GRADE_FLAVOR = {
    S: "That is the best $500 team that could have come out of this exact game. Nothing left on the table.",
    A: "A real, honest build — you got almost everything of value out of what the ten rounds gave you.",
    B: "Solid. There was more sitting in those ten reveals than you walked away with, but nothing to be ashamed of.",
    C: "Playable, but you left real value on the board. A sharper budget plan gets more out of the same ten spins.",
    D: "These ten rounds had more than this. Somewhere in them is a better $500 team hiding in plain sight.",
    F: "Rough. The best $500 team buildable from what you saw was well clear of what just got drafted."
  };

  function renderGrade() {
    document.getElementById("dr-grade-section").style.display = "";
    var el = document.getElementById("dr-grade");

    var filled = game.lineup.filter(function (e) { return e.player; });
    var emptyCount = game.lineup.length - filled.length;
    var actualTotal = filled.reduce(function (sum, e) { return sum + e.player.value; }, 0);
    var spent = BUDGET - game.budget;

    var ceil = computeCeiling(game.seen, BUDGET);
    var pct = ceil.total > 0 ? Math.min(1, actualTotal / ceil.total) : 0;
    var grade = letterGrade(pct);
    if (emptyCount > 0) grade = capGrade(grade, "C");

    var rows = game.lineup.map(function (e) {
      if (!e.player) return '<tr><td class="lu-slot">' + e.slot + '</td><td class="lu-name dr-grade-empty-row">&mdash; empty &mdash;</td><td></td><td></td></tr>';
      return '<tr><td class="lu-slot">' + e.slot + '</td><td class="lu-name">' + esc(e.player.name) + '</td>' +
        '<td class="lu-mu">' + e.player.value.toFixed(1) + '</td><td class="lu-val">' + money(e.salary) + '</td></tr>';
    }).join("");

    var emptyWarning = emptyCount > 0
      ? '<p class="dr-grade-warning">' + emptyCount + ' slot' + (emptyCount === 1 ? "" : "s") +
        ' never got filled — nothing on the board fit both an open slot and your remaining budget. Grade is capped at C.</p>'
      : "";

    el.innerHTML =
      '<div class="dr-grade-top">' +
        '<div class="dr-grade-letter dr-grade-' + grade + '">' + grade + '</div>' +
        '<div class="dr-grade-meta">' +
          '<div class="dr-grade-score">' + actualTotal.toFixed(1) + ' <span>total weekly value</span></div>' +
          '<div class="dr-grade-pct">' + Math.round(pct * 100) + '% of the best $500 team buildable from these 10 spins (' + ceil.total.toFixed(1) + ')</div>' +
          '<div class="dr-grade-pct">Spent ' + money(spent) + ' of ' + money(BUDGET) + '</div>' +
        '</div>' +
      '</div>' +
      emptyWarning +
      '<p class="dr-grade-flavor">' + GRADE_FLAVOR[grade] + '</p>' +
      '<table class="pw-lineup"><thead><tr><th>Slot</th><th>Player</th><th title="Lock-In weekly value">Weekly</th><th>Salary</th></tr></thead><tbody>' +
      rows +
      '<tr class="pw-lineup-total"><td></td><td>Your ten</td><td>' + actualTotal.toFixed(1) + '</td><td>' + money(spent) + '</td></tr>' +
      '</tbody></table>' +
      '<div class="dr-draft-actions" style="margin-top:1rem;">' +
        '<button class="dr-btn dr-btn-primary" id="dr-again">Play Again</button>' +
      '</div>';

    document.getElementById("dr-again").onclick = function () {
      document.getElementById("dr-grade-section").style.display = "none";
      game = newGame();
      renderBoard();
      var stage = document.getElementById("dr-game");
      if (stage) stage.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    el.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* ----------------------------------------------------------------- boot */

  async function boot() {
    DATA = window.CD ? await CD.load("roulette-rosters") : null;
    var el = document.getElementById("dr-game");
    if (!DATA || !DATA.seasons) {
      el.innerHTML = '<p class="loading">Dynasty Roulette data unavailable — run tools/roulette_data.py.</p>';
      return;
    }
    var first = DATA.seasons[String(DATA.eligible_seasons[0])];
    MANAGERS = Object.keys(first.managers);
    SEASON_ITEMS = DATA.eligible_seasons.map(String);
    var owners = window.CD ? await CD.handles() : {};
    DATA.handles = owners;
    game = newGame();
    renderBoard();
  }

  // Test hook: a pure, DOM-free surface for scripted sanity simulations
  // (see the ship-report simulation). Not used by the page itself.
  if (typeof window !== "undefined") {
    window.__dynastyRoulette = {
      salary: salary, SLOT_ELIGIBLE: SLOT_ELIGIBLE, FILL_ORDER: FILL_ORDER,
      ROSTER_SLOTS: ROSTER_SLOTS, BUDGET: BUDGET, ROUNDS: ROUNDS,
      computeCeiling: computeCeiling, letterGrade: letterGrade, capGrade: capGrade,
      getGame: function () { return game; }, newGame: function () { return (game = newGame()); },
      startRound: startRound, draftPick: draftPick, rerollField: rerollField, advanceRound: advanceRound,
      eligibleLabelsFor: eligibleLabelsFor, openLabels: openLabels, renderBoard: renderBoard,
      setTestData: function (data, managers, seasons) { DATA = data; MANAGERS = managers; SEASON_ITEMS = seasons; }
    };
  }

  boot();
})();
