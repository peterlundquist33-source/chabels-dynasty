/* Chabels Dynasty — "Dynasty Roulette" mini-game.
   Spin a manager + a past completed season, draft that manager's REAL
   roster at that season's end-of-regular-season snapshot into 5 classic
   NBA slots (PG/SG/SF/PF/C), one player each, then get graded on each
   player's real average fantasy production that season run through the
   same Lock-In weekly-value model as the Power Rankings (data was built
   offline by tools/roulette_data.py -> data/roulette-rosters.json).
   This page is a standalone toy — it only reads its own data file. */
(function () {
  var SLOTS = ["PG", "SG", "SF", "PF", "C"];
  var MAX_REROLLS = 3;

  var DATA = null;          // data/roulette-rosters.json
  var MANAGERS = [];
  var SEASON_ITEMS = [];    // eligible season strings, e.g. ["2023","2024","2025"]
  var state = null;         // current game state, see newState()

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function rand(arr) { return arr[Math.floor(Math.random() * arr.length)]; }

  function newState(manager, season) {
    return {
      manager: manager, season: season,
      rerollsManager: MAX_REROLLS, rerollsSeason: MAX_REROLLS,
      locked: false,                 // true once "Draft This Roster" is clicked
      lineup: { PG: null, SG: null, SF: null, PF: null, C: null }
    };
  }

  function pool() {
    if (!state) return [];
    return (DATA.seasons[state.season].managers[state.manager] || []).slice();
  }

  function assignedIds() {
    var ids = {};
    SLOTS.forEach(function (s) { if (state.lineup[s]) ids[state.lineup[s].id] = true; });
    return ids;
  }

  function openSlots() {
    return SLOTS.filter(function (s) { return !state.lineup[s]; });
  }

  /* ---------------------------------------------------------- spin wheels */

  function seasonLabel(s) { return s + "–" + (parseInt(s, 10) + 1); }

  function wheelConicGradient(n) {
    var seg = 360 / n, colors = ["#1b2029", "#232935"], stops = [];
    for (var i = 0; i < n; i++) {
      stops.push(colors[i % 2] + " " + (i * seg) + "deg " + ((i + 1) * seg) + "deg");
    }
    return "conic-gradient(" + stops.join(", ") + ")";
  }

  function wheelLabelsHTML(items) {
    var n = items.length, seg = 360 / n;
    return items.map(function (name, i) {
      var mid = i * seg + seg / 2;
      return '<div class="dr-wheel-label" style="transform: rotate(' + mid + 'deg) translate(0, -78px);">' +
        '<span style="transform: rotate(' + (-mid) + 'deg);">' + esc(name) + '</span></div>';
    }).join("");
  }

  function buildWheelHTML(wheelId, items) {
    return '<div class="dr-wheel-outer">' +
      '<div class="dr-wheel-pointer">&#9660;</div>' +
      '<div class="dr-wheel" id="' + wheelId + '" style="background: ' + wheelConicGradient(items.length) + ';">' +
        '<div class="dr-wheel-labels">' + wheelLabelsHTML(items) + '</div>' +
        '<div class="dr-wheel-hub"></div>' +
      '</div></div>';
  }

  /* Spins the wheel element to land chosenIndex under the top pointer,
     always resetting to 0deg first so repeat spins behave the same way. */
  function spinWheelTo(wheelId, n, chosenIndex, durationMs, cb) {
    var el = document.getElementById(wheelId);
    if (!el) { cb(); return; }
    var seg = 360 / n;
    var center = chosenIndex * seg + seg / 2;
    var jitter = (Math.random() - 0.5) * (seg * 0.6);
    var spins = 4 + Math.floor(Math.random() * 2);
    var target = spins * 360 + (360 - center) + jitter;
    el.style.transition = "none";
    el.style.transform = "rotate(0deg)";
    void el.offsetWidth; /* force reflow before re-enabling the transition */
    el.style.transition = "transform " + durationMs + "ms cubic-bezier(0.12, 0.67, 0.16, 1)";
    requestAnimationFrame(function () { el.style.transform = "rotate(" + target + "deg)"; });
    var finished = false;
    function onEnd(e) {
      if (e.target !== el || finished) return;
      finished = true;
      el.removeEventListener("transitionend", onEnd);
      cb();
    }
    el.addEventListener("transitionend", onEnd);
    setTimeout(function () { if (!finished) { finished = true; cb(); } }, durationMs + 500);
  }

  function renderStart() {
    var el = document.getElementById("dr-spin");
    el.innerHTML = '<div class="dr-start-wrap"><button class="dr-btn dr-btn-primary" id="dr-start-btn">Spin The Wheels</button></div>';
    document.getElementById("dr-start-btn").onclick = function () {
      document.getElementById("dr-start-btn").disabled = true;
      doFullSpin();
    };
  }

  function doFullSpin() {
    state = newState(rand(MANAGERS), String(rand(DATA.eligible_seasons)));
    document.getElementById("dr-draft-section").style.display = "none";
    document.getElementById("dr-grade-section").style.display = "none";
    var el = document.getElementById("dr-spin");
    el.innerHTML =
      '<div class="dr-wheels-row">' +
        '<div class="dr-wheel-col"><span class="dr-wheel-caption">Manager</span>' +
          buildWheelHTML("dr-wheel-manager", MANAGERS) + '</div>' +
        '<div class="dr-wheel-col"><span class="dr-wheel-caption">Season</span>' +
          buildWheelHTML("dr-wheel-season", SEASON_ITEMS.map(seasonLabel)) + '</div>' +
      '</div>' +
      '<div id="dr-spin-result"></div>';
    el.scrollIntoView({ behavior: "smooth", block: "start" });
    var remaining = 2;
    function doneOne() { remaining--; if (remaining === 0) renderSpinResult(); }
    spinWheelTo("dr-wheel-manager", MANAGERS.length, MANAGERS.indexOf(state.manager), 3200, doneOne);
    spinWheelTo("dr-wheel-season", SEASON_ITEMS.length, SEASON_ITEMS.indexOf(state.season), 3600, doneOne);
  }

  /* Result panel + reroll/lock-in controls, written only into
     #dr-spin-result so re-rendering it never disturbs the settled wheels. */
  function renderSpinResult() {
    var el = document.getElementById("dr-spin-result");
    var m = state.manager, s = state.season;
    var handle = (DATA.handles || {})[m] || "";
    var snap = DATA.seasons[s];
    el.innerHTML =
      '<div class="dr-spin-row">' +
        '<div class="dr-spin-slot"><span class="dr-spin-label">Manager</span>' +
          '<div class="dr-spin-value">' + esc(m) + (handle ? ' <span class="profile-pill">@' + esc(handle) + '</span>' : '') + '</div></div>' +
        '<div class="dr-spin-vs">+</div>' +
        '<div class="dr-spin-slot"><span class="dr-spin-label">Season</span>' +
          '<div class="dr-spin-value">' + s + '&ndash;' + (parseInt(s, 10) + 1) + '</div></div>' +
      '</div>' +
      '<p class="dr-spin-note">Roster as of leg ' + snap.snapshot_leg + ' of ' + s +
        ' &mdash; the end of that season’s regular season, just before playoffs.</p>' +
      '<div class="dr-spin-actions">' +
        '<button class="dr-btn dr-btn-ghost" id="dr-reroll-manager" ' + (state.locked ? "disabled" : "") + '>' +
          'Reroll Manager <span>(' + state.rerollsManager + ' left)</span></button>' +
        '<button class="dr-btn dr-btn-ghost" id="dr-reroll-season" ' + (state.locked ? "disabled" : "") + '>' +
          'Reroll Season <span>(' + state.rerollsSeason + ' left)</span></button>' +
        '<button class="dr-btn dr-btn-primary" id="dr-lock-in" ' + (state.locked ? "disabled" : "") + '>' +
          (state.locked ? "Drafting this roster" : "Draft This Roster") + '</button>' +
      '</div>';

    function lockControls() {
      ["dr-reroll-manager", "dr-reroll-season", "dr-lock-in"].forEach(function (id) {
        var b = document.getElementById(id);
        if (b) b.disabled = true;
      });
    }

    document.getElementById("dr-reroll-manager").onclick = function () {
      if (state.locked || state.rerollsManager <= 0) return;
      lockControls();
      state.rerollsManager--;
      var others = MANAGERS.filter(function (x) { return x !== state.manager; });
      state.manager = rand(others.length ? others : MANAGERS);
      spinWheelTo("dr-wheel-manager", MANAGERS.length, MANAGERS.indexOf(state.manager), 2600, renderSpinResult);
    };
    document.getElementById("dr-reroll-season").onclick = function () {
      if (state.locked || state.rerollsSeason <= 0) return;
      lockControls();
      state.rerollsSeason--;
      var others = DATA.eligible_seasons.map(String).filter(function (x) { return x !== state.season; });
      state.season = rand(others.length ? others : DATA.eligible_seasons.map(String));
      spinWheelTo("dr-wheel-season", SEASON_ITEMS.length, SEASON_ITEMS.indexOf(state.season), 2600, renderSpinResult);
    };
    document.getElementById("dr-lock-in").onclick = function () {
      if (state.locked) return;
      state.locked = true;
      renderSpinResult();
      startDraft();
    };
  }

  /* --------------------------------------------------------- draft board */

  function startDraft() {
    document.getElementById("dr-draft-section").style.display = "";
    document.getElementById("dr-grade-section").style.display = "none";
    renderDraft();
    document.getElementById("dr-draft-section").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function playerCard(p) {
    var open = openSlots();
    var fits = p.classic_positions.filter(function (pos) { return open.indexOf(pos) !== -1; });
    var gpNote = p.gp ? (p.gp + " GP") : "did not play";
    var actions;
    if (!fits.length) {
      actions = '<span class="dr-no-slot">no open slot</span>';
    } else {
      actions = fits.map(function (slot) {
        return '<button class="dr-btn dr-btn-pick" data-id="' + esc(p.id) + '" data-slot="' + slot + '">Start at ' + slot + '</button>';
      }).join("");
    }
    return '<div class="dr-card' + (fits.length ? "" : " dr-card-dead") + '">' +
      '<div class="dr-card-top">' +
        '<span class="dr-card-name">' + esc(p.name) + '</span>' +
        '<span class="dr-card-pos">' + p.classic_positions.map(esc).join(" / ") + '</span>' +
      '</div>' +
      '<div class="dr-card-stats">' +
        '<span><b>' + p.value.toFixed(1) + '</b> weekly</span>' +
        '<span>' + p.mu.toFixed(1) + ' avg</span>' +
        '<span class="dr-card-gp">' + gpNote + '</span>' +
      '</div>' +
      '<div class="dr-card-actions">' + actions + '</div>' +
    '</div>';
  }

  function renderDraft() {
    var el = document.getElementById("dr-draft");
    var taken = assignedIds();
    var available = pool().filter(function (p) { return !taken[p.id]; });
    available.sort(function (a, b) { return b.value - a.value; });

    var lineupHtml = SLOTS.map(function (slot) {
      var p = state.lineup[slot];
      if (!p) return '<div class="dr-lineup-slot dr-lineup-empty"><span class="dr-lineup-slot-label">' + slot + '</span><span class="dr-lineup-empty-txt">open</span></div>';
      return '<div class="dr-lineup-slot">' +
        '<span class="dr-lineup-slot-label">' + slot + '</span>' +
        '<span class="dr-lineup-name">' + esc(p.name) + '</span>' +
        '<span class="dr-lineup-val">' + p.value.toFixed(1) + '</span>' +
        '<button class="dr-lineup-remove" data-slot="' + slot + '" title="Bench this player">&times;</button>' +
      '</div>';
    }).join("");

    var allFilled = SLOTS.every(function (s) { return state.lineup[s]; });

    el.innerHTML =
      '<div class="dr-lineup">' + lineupHtml + '</div>' +
      '<div class="dr-draft-actions">' +
        '<button class="dr-btn dr-btn-primary" id="dr-grade-btn" ' + (allFilled ? "" : "disabled") + '>Lock Lineup &amp; Grade</button>' +
        '<button class="dr-btn dr-btn-ghost" id="dr-new-spin">New Spin</button>' +
      '</div>' +
      '<p class="dr-pool-note">' + available.length + ' player' + (available.length === 1 ? "" : "s") +
        ' left in the pool. Each player can only start where their real position fits — if none of ' +
        'their spots are open, they’re unavailable, same as the real game.</p>' +
      '<div class="dr-pool">' + available.map(playerCard).join("") + '</div>';

    el.querySelectorAll(".dr-btn-pick").forEach(function (btn) {
      btn.onclick = function () {
        var id = btn.getAttribute("data-id"), slot = btn.getAttribute("data-slot");
        var p = pool().filter(function (x) { return x.id === id; })[0];
        if (!p || state.lineup[slot]) return;
        state.lineup[slot] = p;
        renderDraft();
      };
    });
    el.querySelectorAll(".dr-lineup-remove").forEach(function (btn) {
      btn.onclick = function () {
        state.lineup[btn.getAttribute("data-slot")] = null;
        renderDraft();
      };
    });
    document.getElementById("dr-new-spin").onclick = function () { doFullSpin(); };
    var gradeBtn = document.getElementById("dr-grade-btn");
    if (gradeBtn) gradeBtn.onclick = function () { if (allFilled) renderGrade(); };
  }

  /* -------------------------------------------------------------- grading */

  /* Best possible 5-slot lineup from this exact pool (exact classic
     position match only, no flex) — the ceiling we grade the player's pick
     against. Greedy, scarcest-fit order, same spirit as tools/power.py's
     best_lineup(). */
  function bestPossible() {
    var players = pool().slice().sort(function (a, b) { return b.value - a.value; });
    var order = SLOTS.map(function (s) {
      return { slot: s, n: players.filter(function (p) { return p.classic_positions.indexOf(s) !== -1; }).length };
    }).sort(function (a, b) { return a.n - b.n; }).map(function (x) { return x.slot; });
    var used = {}, total = 0;
    order.forEach(function (slot) {
      var pick = players.filter(function (p) { return !used[p.id] && p.classic_positions.indexOf(slot) !== -1; })[0];
      if (pick) { used[pick.id] = true; total += pick.value; }
    });
    return total;
  }

  var GRADE_FLAVOR = {
    S: "That is the five the manager wishes they'd actually started that season. Nothing left on the table.",
    A: "A real, honest build — you found almost everything of value on this roster.",
    B: "Solid. There was more in this roster than you got, but nothing to be ashamed of.",
    C: "Playable, but you left real value on the bench. A sharper draft gets more out of this exact roster.",
    D: "This roster had more than this. Somewhere there's a better five hiding in that pool.",
    F: "Rough. The best lineup this roster could field was well clear of what just got drafted."
  };

  function letterGrade(pct) {
    if (pct >= 0.95) return "S";
    if (pct >= 0.85) return "A";
    if (pct >= 0.75) return "B";
    if (pct >= 0.65) return "C";
    if (pct >= 0.50) return "D";
    return "F";
  }

  function renderGrade() {
    document.getElementById("dr-grade-section").style.display = "";
    var el = document.getElementById("dr-grade");
    var total = SLOTS.reduce(function (sum, s) { return sum + state.lineup[s].value; }, 0);
    var best = bestPossible();
    var pct = best > 0 ? Math.min(1, total / best) : 0;
    var grade = letterGrade(pct);

    var rows = SLOTS.map(function (s) {
      var p = state.lineup[s];
      return '<tr><td class="lu-slot">' + s + '</td><td class="lu-name">' + esc(p.name) + '</td>' +
        '<td class="lu-mu">' + p.mu.toFixed(1) + '</td><td class="lu-val">' + p.value.toFixed(1) + '</td></tr>';
    }).join("");

    el.innerHTML =
      '<div class="dr-grade-top">' +
        '<div class="dr-grade-letter dr-grade-' + grade + '">' + grade + '</div>' +
        '<div class="dr-grade-meta">' +
          '<div class="dr-grade-score">' + total.toFixed(1) + ' <span>projected weekly value</span></div>' +
          '<div class="dr-grade-pct">' + Math.round(pct * 100) + '% of the best possible five from ' + esc(state.manager) + '’s ' + state.season + ' roster (' + best.toFixed(1) + ')</div>' +
        '</div>' +
      '</div>' +
      '<p class="dr-grade-flavor">' + GRADE_FLAVOR[grade] + '</p>' +
      '<table class="pw-lineup"><thead><tr><th>Slot</th><th>Starter</th><th title="real average fantasy points/game that season">Avg</th><th title="Lock-In weekly value">Weekly</th></tr></thead><tbody>' +
      rows +
      '<tr class="pw-lineup-total"><td></td><td>Your five</td><td></td><td>' + total.toFixed(1) + '</td></tr>' +
      '</tbody></table>' +
      '<div class="dr-draft-actions" style="margin-top:1rem;">' +
        '<button class="dr-btn dr-btn-ghost" id="dr-rebuild">Rebuild This Lineup</button>' +
        '<button class="dr-btn dr-btn-primary" id="dr-again">Spin Again</button>' +
      '</div>';

    document.getElementById("dr-rebuild").onclick = function () {
      document.getElementById("dr-grade-section").style.display = "none";
      document.getElementById("dr-draft-section").scrollIntoView({ behavior: "smooth", block: "start" });
    };
    document.getElementById("dr-again").onclick = function () { doFullSpin(); };
    el.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  /* ----------------------------------------------------------------- boot */

  async function boot() {
    DATA = window.CD ? await CD.load("roulette-rosters") : null;
    var el = document.getElementById("dr-spin");
    if (!DATA || !DATA.seasons) {
      el.innerHTML = '<p class="loading">Dynasty Roulette data unavailable — run tools/roulette_data.py.</p>';
      return;
    }
    var first = DATA.seasons[String(DATA.eligible_seasons[0])];
    MANAGERS = Object.keys(first.managers);
    SEASON_ITEMS = DATA.eligible_seasons.map(String);
    var owners = window.CD ? await CD.handles() : {};
    DATA.handles = owners;
    renderStart();
  }

  boot();
})();
