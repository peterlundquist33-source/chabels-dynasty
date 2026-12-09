/* Chabels Dynasty — "Dynasty Roulette" mini-game, v2.3.
   Ten rounds. Every round drops THREE bingo balls: a FRESH random manager,
   a fresh random past completed season (2023/2024/2025), and (v2.3) a fresh
   random real position (PG/SG/SF/PF/C) — all three independently re-rolled
   each round, never a fixed pool for the whole draft. The manager+season
   draw reveals that manager's real roster at that season's end-of-regular-
   season snapshot; the position draw then FILTERS that roster down to only
   players who actually play that position (data's own `classic_positions`
   field — the 5 real positions a player IS, not the composite Lock-In slot
   types like G/F/UTIL a player can merely fill). You draft ONE player from
   that filtered pool into any open slot of the league's real 10-man Lock-In
   format (PG/SG/G/SF/PF/F/C/UTIL/UTIL/UTIL — data/league.json's own
   roster_positions, same slots tools/power.py's best_lineup() uses) that
   player's actual position(s) make them eligible for — the position draw
   only filters what's SHOWN that round, it never forces the pick into one
   specific slot. Ten independent spins, one franken-roster. No salary cap —
   the only restriction on a pick is real position-slot eligibility.

   Per Peter: if a real position never comes up across all 10 position
   spins, a slot needing it can legitimately end the game empty — "If
   someone gets to the end and they need a position but they don't spin it,
   tough luck." That flows into the exact same incomplete-roster/capped-
   grade handling described below; there's no separate path for it.

   REROLLS (v2.3 fix): v1/v2 had a "Skip This Round" escape hatch, replaced
   in v2.2 by a reroll of the manager and a reroll of the season that reset
   fresh every round. That reset-per-round behavior was a bug per Peter:
   "I don't want that, you should only get 1 respin of each throughout
   filling out your whole team." Fixed in v2.3 — `game.rerolls` now lives on
   the top-level game object (1 manager + 1 season + 1 position reroll) and
   is set ONCE in newGame(), never touched by startRound(). Once a reroll
   type is used, it's gone for the rest of that game, and every subsequent
   round's render reads the same top-level flag so the button stays
   disabled. If a round is still genuinely unplayable after whatever
   rerolls remain (nothing eligible for any open slot), that's fine — the
   existing incomplete-roster/capped-grade handling at the end already
   covers any round that ends without a pick, same as it always has.

   REVEAL: the manager, season and position each get their own bingo-cage
   draw — a round orb with a jumble of filler balls tumbling inside it, plus
   one labeled winner ball that separates from the pack and drops out
   through a chute into a resting slot where the real label settles and
   reads clearly. See the "bingo cage" section below.

   SALARY CAP REMOVED (v2.2): v2 priced every player off the same `value`
   field used for grading, which made salary a pure monotonic function of
   value — "most valuable affordable player" was always identical to "most
   expensive affordable player," so there was no real bargain-spotting
   tension, just budget pacing. Rather than reprice off something else
   (e.g. historical draft position), Peter decided to scrap the cap
   entirely for now. There is no salary/budget anywhere in this file.

   GRADING: at the end, every player revealed across all 10 rounds (drafted
   or not, including anything revealed by a reroll) is pooled and run
   through a greedy fill — scarcest slot first, same ordering spirit as
   tools/power.py's SLOT_ORDER/best_lineup() — taking the best remaining
   eligible player for each slot, to find the best COMPLETE 10-man lineup
   buildable from that pool. That's the ceiling you're graded against: the
   best team buildable from exactly what you saw this game, same spirit as
   v1's bestPossible() but using the real multi-slot format.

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

  // Scarcest-slot-first fill order for the ceiling calc, same spirit as
  // tools/power.py's SLOT_ORDER (fill the slot fewest players can cover
  // before burning a scarce fit on a flex spot).
  var FILL_ORDER = ["C", "PG", "SG", "SF", "PF", "G", "F", "UTIL", "UTIL", "UTIL"];

  var ROUNDS = 10;

  /* ---------------------------------------------------------------- misc */

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function rand(arr) { return arr[Math.floor(Math.random() * arr.length)]; }

  var DATA = null;        // data/roulette-rosters.json
  var MANAGERS = [];
  var SEASON_ITEMS = [];  // eligible season strings, e.g. ["2023","2024","2025"]
  var POSITIONS = [];     // the 5 real positions, e.g. ["C","PF","PG","SF","SG"] (data's classic_slots)
  var game = null;

  /* ------------------------------------------------------------- game state */

  function newGame() {
    return {
      round: 0,                // rounds completed (balls dropped), 0..ROUNDS
      lineup: ROSTER_SLOTS.map(function (slot) { return { slot: slot, player: null }; }),
      takenIds: {},             // playerId -> true, once drafted never reappears
      seen: {},                 // "id|season" -> player row, every card ever revealed
      phase: "idle",            // idle (ready to drop) | dropping | revealed (pool shown) | done
      // ONCE PER GAME, not per round (v2.3 fix) — set here only, never reset
      // by startRound(). 1 means still available, 0 means burned for good.
      rerolls: { manager: 1, season: 1, position: 1 },
      current: null             // {manager, season, position, pool, rawPoolEmpty} for the live round
    };
  }

  function poolFor(manager, season) {
    return (DATA.seasons[season].managers[manager] || []).filter(function (p) {
      return !p.unusable && !game.takenIds[p.id];
    });
  }

  // The pool-filter half of Change 1 — only players who actually play
  // `position` (one of their real classic_positions) survive. Pure/DOM-free
  // so it's directly unit-testable.
  function filterByPosition(pool, position) {
    return pool.filter(function (p) {
      return p.classic_positions.indexOf(position) !== -1;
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

     Each of the three draws (manager, season, position) gets its own cage: a round orb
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
    var manager = rand(MANAGERS), season = rand(SEASON_ITEMS), position = rand(POSITIONS);
    var rawPool = poolFor(manager, season);
    var pool = filterByPosition(rawPool, position);
    recordSeen(pool, season);
    game.current = { manager: manager, season: season, position: position, pool: pool, rawPoolEmpty: rawPool.length === 0 };
    game.phase = "dropping";
    renderBoard(); // paints the cages (empty orbs) + pool pane so spinCage has DOM to animate

    var el = document.getElementById("dr-round-stage");
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });

    var remaining = 3;
    function doneOne() { remaining--; if (remaining === 0) { game.phase = "revealed"; renderRevealedPool(); } }
    // Longer, more dramatic tumble than the old instant-feeling lottery drop
    // (that was ~0.5s; this is ~2.6s per cage) — it fires every round now,
    // potentially more than once with rerolls, so it needs to read as a real
    // moment of suspense rather than a blip.
    spinCage("dr-cage-manager", manager, 1950, doneOne);
    spinCage("dr-cage-season", seasonLabel(season), 1700, doneOne);
    spinCage("dr-cage-position", position, 1600, doneOne);
  }

  /* Rerolls just the manager, season or position (`which`), keeping the
     other two fixed, consumes that reroll type's single ONCE-PER-GAME
     charge (game.rerolls — set once in newGame(), never reset by
     startRound()), and re-spins only that one cage — the other cages'
     already-settled balls are left untouched. Re-filters the pool by
     whichever position is currently live (changed or not). */
  function rerollField(which) {
    if (!game.current) return;
    if (which !== "manager" && which !== "season" && which !== "position") return;
    if (!game.rerolls[which]) return;

    game.rerolls[which] = 0;
    if (which === "manager") game.current.manager = rand(MANAGERS);
    else if (which === "season") game.current.season = rand(SEASON_ITEMS);
    else game.current.position = rand(POSITIONS);

    var rawPool = poolFor(game.current.manager, game.current.season);
    var pool = filterByPosition(rawPool, game.current.position);
    recordSeen(pool, game.current.season);
    game.current.pool = pool;
    game.current.rawPoolEmpty = rawPool.length === 0;
    game.phase = "dropping";

    var poolWrap = document.getElementById("dr-pool-wrap");
    if (poolWrap) poolWrap.innerHTML = '<p class="dr-pool-banner dr-pool-banner-spin">Re-drawing the ' + which + '&hellip;</p>';

    var cageId = "dr-cage-" + which;
    var label = which === "manager" ? game.current.manager : which === "season" ? seasonLabel(game.current.season) : game.current.position;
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
    game.lineup[idx].player = p;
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
        '<span class="dr-lineup-val">' + e.player.value.toFixed(1) + ' val</span>' +
      '</div>';
    }).join("") + '</div>';
  }

  function statusBarHTML() {
    var filled = openIndices().length === 0 ? ROSTER_SLOTS.length : ROSTER_SLOTS.length - openIndices().length;
    return '<div class="dr-status-bar">' +
      '<div class="dr-status-pill"><span>Round</span><b>' + Math.min(game.round + (game.phase === "done" ? 0 : 1), ROUNDS) + ' / ' + ROUNDS + '</b></div>' +
      '<div class="dr-status-pill"><span>Filled</span><b>' + filled + ' / ' + ROSTER_SLOTS.length + '</b></div>' +
      '<button class="dr-btn dr-btn-ghost dr-btn-restart" id="dr-restart-btn" type="button">Restart Game</button>' +
    '</div>';
  }

  // Wires the "Restart Game" button rendered by statusBarHTML(), present in
  // every mid-game phase (idle/dropping/revealed/done-before-grade). Unlike
  // the confirmation-less "Play Again" after grading (resetGame(), called
  // directly with nothing at risk), this one is bailing out of a draft that
  // may already have picks in it, so it confirms first. Both buttons share
  // the exact same reset — resetGame() — there's no second parallel path.
  function wireRestartButton() {
    var btn = document.getElementById("dr-restart-btn");
    if (btn) btn.onclick = function () {
      if (!window.confirm("Restart the game? This throws away your current draft.")) return;
      resetGame();
    };
  }

  // Shared reset logic: brand-new game state (round back to 1, lineup
  // cleared, all three once-per-game rerolls fresh again). Used by the
  // post-grade "Play Again" button and by the mid-draft "Restart Game"
  // button — one reset path, two entry points.
  function resetGame() {
    var gradeSection = document.getElementById("dr-grade-section");
    if (gradeSection) gradeSection.style.display = "none";
    var grade = document.getElementById("dr-grade");
    if (grade) grade.innerHTML = "";
    game = newGame();
    renderBoard();
    var stage = document.getElementById("dr-game");
    if (stage) stage.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* Pre-pick pool rows deliberately carry NO value/stat of any kind — per
     Peter, the whole point of this revamp is that you can't just grab the
     biggest number. Name + real position(s) (needed so the "fits this
     slot" buttons make sense) is all that's shown. The actual value lives
     on `p` the whole time and is used as always for eligibility/grading —
     it's just never rendered here. It reappears, as it always has, once
     the player lands in a lineup slot (see lineupGridHTML). */
  function playerRow(p, labels) {
    var fits = eligibleLabelsFor(p, labels);
    var actions, rowClass = "dr-row";
    if (!fits.length) {
      actions = '<span class="dr-no-slot">no open slot</span>';
      rowClass += " dr-row-dead";
    } else {
      actions = fits.map(function (label) {
        return '<button class="dr-btn dr-btn-pick" data-id="' + esc(p.id) + '" data-slot="' + label + '">Draft at ' + label + '</button>';
      }).join("");
    }
    return '<div class="' + rowClass + '">' +
      '<div class="dr-row-main">' +
        '<span class="dr-row-name">' + esc(p.name) + '</span>' +
        '<span class="dr-row-pos">' + p.classic_positions.map(esc).join(" / ") + '</span>' +
      '</div>' +
      '<div class="dr-row-actions">' + actions + '</div>' +
    '</div>';
  }

  function renderRevealedPool() {
    var el = document.getElementById("dr-pool-wrap");
    if (!el) return;
    var labels = openLabels();
    // Alphabetical by name, not value-descending — no stat-based ordering
    // may leak rank info before a pick is made.
    var pool = game.current.pool.slice().sort(function (a, b) { return a.name.localeCompare(b.name); });
    var viable = pool.filter(function (p) {
      return eligibleLabelsFor(p, labels).length > 0;
    });

    var banner = "";
    if (game.current.rawPoolEmpty) {
      banner = '<p class="dr-pool-banner">Nothing usable left in this exact roster snapshot.</p>';
    } else if (!pool.length) {
      banner = '<p class="dr-pool-banner">Nobody on this roster is listed at ' + esc(game.current.position) + ' &mdash; this round comes up empty unless you reroll.</p>';
    } else if (!viable.length) {
      banner = '<p class="dr-pool-banner">Nothing in this round fits an open slot &mdash; every option below is the wrong position for what’s still open.</p>';
    }

    // No more "Skip This Round" — each reroll type (manager/season/position)
    // is a ONCE-PER-GAME resource (game.rerolls, set in newGame(), never
    // reset by startRound()), usable for anything, in whichever round it's
    // still available. Only in the rare case all three are already spent
    // AND nothing here is viable is there truly nothing left to do but move
    // on; the lineup just ends this round with one fewer pick, same as the
    // existing incomplete-roster handling already expects (including the
    // "needed position never spun across all 10 rounds" case — that's not a
    // separate path, it's the same empty-slot handling).
    var rerollsLeft = (game.rerolls.manager ? 1 : 0) + (game.rerolls.season ? 1 : 0) + (game.rerolls.position ? 1 : 0);
    var stuck = !viable.length && rerollsLeft === 0;

    var actionsHTML;
    if (stuck) {
      actionsHTML = '<div class="dr-draft-actions">' +
        '<button class="dr-btn dr-btn-primary" id="dr-force-advance">Move To Next Round</button>' +
      '</div>';
    } else {
      actionsHTML = '<div class="dr-draft-actions">' +
        '<button class="dr-btn dr-btn-ghost" id="dr-reroll-manager"' + (game.rerolls.manager ? '' : ' disabled') + '>Reroll Manager <span>' + (game.rerolls.manager ? '1 left' : 'used') + '</span></button>' +
        '<button class="dr-btn dr-btn-ghost" id="dr-reroll-season"' + (game.rerolls.season ? '' : ' disabled') + '>Reroll Season <span>' + (game.rerolls.season ? '1 left' : 'used') + '</span></button>' +
        '<button class="dr-btn dr-btn-ghost" id="dr-reroll-position"' + (game.rerolls.position ? '' : ' disabled') + '>Reroll Position <span>' + (game.rerolls.position ? '1 left' : 'used') + '</span></button>' +
      '</div>';
    }

    el.innerHTML =
      '<div class="dr-reveal-banner">' +
        '<span class="dr-reveal-who">' + esc(game.current.manager) + '</span>' +
        '<span class="dr-reveal-plus">+</span>' +
        '<span class="dr-reveal-who">' + seasonLabel(game.current.season) + '</span>' +
        '<span class="dr-reveal-plus">+</span>' +
        '<span class="dr-reveal-who">' + esc(game.current.position) + '</span>' +
      '</div>' +
      banner +
      (stuck ? '<p class="dr-pool-banner dr-pool-banner-stuck">No rerolls left for the rest of this game and nothing here is eligible for an open slot &mdash; this round comes up empty.</p>' : '') +
      actionsHTML +
      '<div class="dr-pool-list">' + pool.map(function (p) { return playerRow(p, labels); }).join("") + '</div>';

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
      var rp = document.getElementById("dr-reroll-position");
      if (rp) rp.onclick = function () { rerollField("position"); };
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
      wireRestartButton();
      return;
    }

    if ((game.phase === "dropping" || game.phase === "revealed") && game.current) {
      el.innerHTML =
        statusBarHTML() + lineupGridHTML() +
        '<div id="dr-round-stage">' +
          '<div class="dr-cages-row">' +
            cageHTML("dr-cage-manager", "Manager") +
            cageHTML("dr-cage-season", "Season") +
            cageHTML("dr-cage-position", "Position") +
          '</div>' +
          '<div id="dr-pool-wrap"></div>' +
        '</div>';
      wireRestartButton();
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
        '<p class="dr-reroll-hint">You get 1 reroll each of manager, season and position for your whole game &mdash; once you spend one, it’s gone for good.</p>' +
      '</div>';
    var btn = document.getElementById("dr-drop-btn");
    if (btn) btn.onclick = function () { btn.disabled = true; startRound(); };
    wireRestartButton();
  }

  /* -------------------------------------------------------------- grading */

  /* Greedy fill over every player revealed this game (drafted or not) — the
     best COMPLETE 10-man lineup obtainable from exactly what you saw.
     Scarcest slot first (FILL_ORDER), taking the highest-value remaining
     eligible player for each slot in turn. No budget involved — the only
     constraint is position-slot eligibility, same as the live draft. */
  function computeCeiling(seenMap) {
    var cands = Object.keys(seenMap).map(function (k) { return seenMap[k]; });
    var used = {}, total = 0, filled = 0;
    FILL_ORDER.forEach(function (slot) {
      var elig = SLOT_ELIGIBLE[slot];
      var best = null, bestVal = -Infinity;
      cands.forEach(function (p) {
        if (used[p._key]) return;
        var fits = p.classic_positions.some(function (cp) { return elig.indexOf(cp) !== -1; });
        if (!fits) return;
        if (p.value > bestVal) { bestVal = p.value; best = p; }
      });
      if (best) {
        used[best._key] = true;
        total += best.value;
        filled++;
      }
    });
    return { total: total, filled: filled };
  }

  /* ------------------------------------------------------------ leaderboard */
  // Shared top-10, same no-accounts Firestore pattern as the pick'em and Beat
  // the Board (rizzlers-pickems project). Every finished game writes one doc
  // to roulette-leaderboard (auto-id, create-only — see firestore.rules in
  // the wolves-ticket-draft repo, the canonical combined ruleset for all 5
  // sites sharing this project). name is free text the player typed, score is
  // the same "total weekly value" number used for grading, grade is the
  // letter shown alongside it. lineup is the ten "SLOT: Player" strings from
  // that run, shown when a row is clicked — older rows saved before this
  // field existed just render without the expand option. A failed write only
  // breaks this box — it never touches the game itself.
  var lbDb = null;

  function leaderboardInit() {
    try {
      if (window.firebase && window.FIREBASE_CONFIG) {
        if (!firebase.apps || !firebase.apps.length) firebase.initializeApp(window.FIREBASE_CONFIG);
        lbDb = firebase.firestore();
      }
    } catch (e) { lbDb = null; }
    var el = document.getElementById("dr-leaderboard");
    if (!lbDb) {
      if (el) el.innerHTML = '<p class="dr-leaderboard-empty">Leaderboard unavailable right now.</p>';
      return;
    }
    var LB = window.ROULETTE_LEADERBOARD || { collection: "roulette-leaderboard" };
    lbDb.collection(LB.collection).orderBy("score", "desc").limit(10)
      .onSnapshot(function (snap) {
        renderLeaderboard(snap.docs.map(function (d) { return d.data(); }));
      }, function () {
        if (el) el.innerHTML = '<p class="dr-leaderboard-empty">Lost the live connection to the leaderboard.</p>';
      });
  }

  function renderLeaderboard(rows) {
    var el = document.getElementById("dr-leaderboard");
    if (!el) return;
    if (!rows.length) {
      el.innerHTML = '<p class="dr-leaderboard-empty">Nobody has posted a score yet &mdash; be the first.</p>';
      return;
    }
    var trs = rows.map(function (r, i) {
      var grade = esc(String(r.grade || ""));
      var score = typeof r.score === "number" ? r.score.toFixed(1) : "";
      var hasLineup = Array.isArray(r.lineup) && r.lineup.length > 0;
      var mainRow = '<tr class="' + (hasLineup ? "dr-lb-row-clickable" : "") + '"' +
        (hasLineup ? ' data-lb-idx="' + i + '"' : '') + '>' +
        '<td class="lu-slot">' + (i + 1) + '</td>' +
        '<td class="lu-name">' + esc(String(r.name || "")) +
        (hasLineup ? ' <span class="dr-lb-expand-hint">(view team)</span>' : "") + '</td>' +
        '<td class="dr-lb-grade dr-grade-' + grade + '">' + grade + '</td>' +
        '<td class="lu-mu">' + score + '</td></tr>';
      var lineupRow = hasLineup
        ? '<tr class="dr-lb-lineup-row" id="dr-lb-lineup-' + i + '" style="display:none;"><td colspan="4">' +
          '<ul class="dr-lb-lineup-list">' +
          r.lineup.map(function (s) { return '<li>' + esc(String(s)) + '</li>'; }).join("") +
          '</ul></td></tr>'
        : "";
      return mainRow + lineupRow;
    }).join("");
    el.innerHTML = '<table class="pw-lineup"><thead><tr><th>#</th><th>Name</th><th>Grade</th><th title="Total weekly value">Score</th></tr></thead><tbody>' + trs + '</tbody></table>';

    rows.forEach(function (r, i) {
      if (!Array.isArray(r.lineup) || !r.lineup.length) return;
      var row = el.querySelector('[data-lb-idx="' + i + '"]');
      var detail = document.getElementById("dr-lb-lineup-" + i);
      if (!row || !detail) return;
      row.addEventListener("click", function () {
        detail.style.display = detail.style.display === "none" ? "" : "none";
      });
    });
  }

  // Called from the grade screen with the exact score/grade just computed.
  // Wires up the name input + submit button already in the DOM from renderGrade().
  function wireLeaderboardSubmit(score, grade, lineup) {
    var btn = document.getElementById("dr-lb-submit");
    var input = document.getElementById("dr-lb-name");
    var msg = document.getElementById("dr-lb-msg");
    if (!btn || !input || !msg) return;
    btn.onclick = function () {
      var name = (input.value || "").replace(/\s+/g, " ").trim();
      if (name.length > 24) name = name.slice(0, 24).trim();
      if (!name) {
        msg.textContent = "Enter a name first.";
        msg.className = "dr-lb-msg bad";
        return;
      }
      if (!lbDb) {
        msg.textContent = "Can't reach the database right now.";
        msg.className = "dr-lb-msg bad";
        return;
      }
      var LB = window.ROULETTE_LEADERBOARD || { collection: "roulette-leaderboard" };
      btn.disabled = true;
      msg.textContent = "Saving…";
      msg.className = "dr-lb-msg";
      lbDb.collection(LB.collection).add({
        name: name,
        score: score,
        grade: grade,
        lineup: lineup || [],
        ts: firebase.firestore.FieldValue.serverTimestamp()
      }).then(function () {
        msg.textContent = "Submitted — check the Top 10 above.";
        msg.className = "dr-lb-msg good";
        input.disabled = true;
      }).catch(function (e) {
        msg.textContent = "Couldn't save that score. Try again.";
        msg.className = "dr-lb-msg bad";
        btn.disabled = false;
      });
    };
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
    S: "That is the best team that could have come out of this exact game. Nothing left on the table.",
    A: "A real, honest build — you got almost everything of value out of what the ten rounds gave you.",
    B: "Solid. There was more sitting in those ten reveals than you walked away with, but nothing to be ashamed of.",
    C: "Playable, but you left real value on the board. A sharper read of the slots gets more out of the same ten spins.",
    D: "These ten rounds had more than this. Somewhere in them is a better team hiding in plain sight.",
    F: "Rough. The best team buildable from what you saw was well clear of what just got drafted."
  };

  function renderGrade() {
    document.getElementById("dr-grade-section").style.display = "";
    var el = document.getElementById("dr-grade");

    var filled = game.lineup.filter(function (e) { return e.player; });
    var emptyCount = game.lineup.length - filled.length;
    var actualTotal = filled.reduce(function (sum, e) { return sum + e.player.value; }, 0);

    var ceil = computeCeiling(game.seen);
    var pct = ceil.total > 0 ? Math.min(1, actualTotal / ceil.total) : 0;
    var grade = letterGrade(pct);
    if (emptyCount > 0) grade = capGrade(grade, "C");

    var rows = game.lineup.map(function (e) {
      if (!e.player) return '<tr><td class="lu-slot">' + e.slot + '</td><td class="lu-name dr-grade-empty-row">&mdash; empty &mdash;</td><td></td></tr>';
      return '<tr><td class="lu-slot">' + e.slot + '</td><td class="lu-name">' + esc(e.player.name) + '</td>' +
        '<td class="lu-mu">' + e.player.value.toFixed(1) + '</td></tr>';
    }).join("");

    var emptyWarning = emptyCount > 0
      ? '<p class="dr-grade-warning">' + emptyCount + ' slot' + (emptyCount === 1 ? "" : "s") +
        ' never got filled &mdash; a round came up with nothing eligible for an open slot (rerolls exhausted, or a position that slot needed never spun). Grade is capped at C.</p>'
      : "";

    el.innerHTML =
      '<div class="dr-grade-top">' +
        '<div class="dr-grade-letter dr-grade-' + grade + '">' + grade + '</div>' +
        '<div class="dr-grade-meta">' +
          '<div class="dr-grade-score">' + actualTotal.toFixed(1) + ' <span>total weekly value</span></div>' +
          '<div class="dr-grade-pct">' + Math.round(pct * 100) + '% of the best team buildable from these 10 spins (' + ceil.total.toFixed(1) + ')</div>' +
        '</div>' +
      '</div>' +
      emptyWarning +
      '<p class="dr-grade-flavor">' + GRADE_FLAVOR[grade] + '</p>' +
      '<table class="pw-lineup"><thead><tr><th>Slot</th><th>Player</th><th title="Lock-In weekly value">Weekly</th></tr></thead><tbody>' +
      rows +
      '<tr class="pw-lineup-total"><td></td><td>Your ten</td><td>' + actualTotal.toFixed(1) + '</td></tr>' +
      '</tbody></table>' +
      '<div class="dr-draft-actions" style="margin-top:1rem;">' +
        '<button class="dr-btn dr-btn-primary" id="dr-again">Play Again</button>' +
      '</div>' +
      '<div class="dr-lb-submit">' +
        '<span class="dr-lb-submit-label">Post this run to the Top 10</span>' +
        '<div class="dr-lb-form">' +
          '<input class="dr-lb-input" id="dr-lb-name" type="text" maxlength="24" autocomplete="nickname" placeholder="Your name">' +
          '<button class="dr-btn dr-btn-primary" id="dr-lb-submit">Submit Score</button>' +
        '</div>' +
        '<p class="dr-lb-msg" id="dr-lb-msg"></p>' +
      '</div>';

    var lineupSummary = game.lineup.map(function (e) {
      return e.slot + ": " + (e.player ? e.player.name + " (" + e.player.value.toFixed(1) + ")" : "—");
    });

    document.getElementById("dr-again").onclick = resetGame;
    wireLeaderboardSubmit(actualTotal, grade, lineupSummary);
    el.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* ----------------------------------------------------------------- boot */

  async function boot() {
    // The leaderboard is independent of the roster data file — it should
    // still load and work even if the game pool below fails to.
    leaderboardInit();
    DATA = window.CD ? await CD.load("roulette-rosters") : null;
    var el = document.getElementById("dr-game");
    if (!DATA || !DATA.seasons) {
      el.innerHTML = '<p class="loading">Dynasty Roulette data unavailable — run tools/roulette_data.py.</p>';
      return;
    }
    var first = DATA.seasons[String(DATA.eligible_seasons[0])];
    MANAGERS = Object.keys(first.managers);
    SEASON_ITEMS = DATA.eligible_seasons.map(String);
    POSITIONS = (DATA.classic_slots || ["PG", "SG", "SF", "PF", "C"]).slice();
    var owners = window.CD ? await CD.handles() : {};
    DATA.handles = owners;
    game = newGame();
    renderBoard();
  }

  // Test hook: a pure, DOM-free surface for scripted sanity simulations
  // (see the ship-report simulation). Not used by the page itself.
  if (typeof window !== "undefined") {
    window.__dynastyRoulette = {
      SLOT_ELIGIBLE: SLOT_ELIGIBLE, FILL_ORDER: FILL_ORDER,
      ROSTER_SLOTS: ROSTER_SLOTS, ROUNDS: ROUNDS,
      computeCeiling: computeCeiling, letterGrade: letterGrade, capGrade: capGrade,
      filterByPosition: filterByPosition, renderLeaderboard: renderLeaderboard,
      getGame: function () { return game; }, newGame: function () { return (game = newGame()); },
      startRound: startRound, draftPick: draftPick, rerollField: rerollField, advanceRound: advanceRound,
      eligibleLabelsFor: eligibleLabelsFor, openLabels: openLabels, renderBoard: renderBoard,
      resetGame: resetGame, renderGrade: renderGrade,
      setTestData: function (data, managers, seasons, positions) {
        DATA = data; MANAGERS = managers; SEASON_ITEMS = seasons;
        POSITIONS = positions || (data && data.classic_slots) || POSITIONS;
      }
    };
  }

  boot();
})();
