const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

async function main() {
  const calls = [];
  let submitted = null;
  const rows = [
    { name: "<b>Logan</b>", score: 123.45, grade: "A" },
    { name: "Peter", score: 120, grade: "B" }
  ];

  const collection = {
    orderBy(field, direction) {
      calls.push(["orderBy", field, direction]);
      return this;
    },
    limit(count) {
      calls.push(["limit", count]);
      return this;
    },
    onSnapshot(success) {
      success({ docs: rows.map((row) => ({ data: () => row })) });
      return function unsubscribe() {};
    },
    add(payload) {
      submitted = payload;
      return Promise.resolve({ id: "test-score" });
    }
  };

  const dom = new JSDOM(`<!doctype html>
    <div id="dr-game"></div>
    <section id="dr-grade-section" style="display:none"><div id="dr-grade"></div></section>
    <div id="dr-leaderboard"></div>`, {
    runScripts: "outside-only",
    url: "https://example.test/roulette.html"
  });
  const { window } = dom;
  window.HTMLElement.prototype.scrollIntoView = function () {};
  window.FIREBASE_CONFIG = { projectId: "rizzlers-pickems" };
  window.ROULETTE_LEADERBOARD = { collection: "roulette-leaderboard" };
  window.firebase = {
    apps: [],
    initializeApp(config) { this.apps.push(config); },
    firestore() {
      return {
        collection(name) {
          calls.push(["collection", name]);
          return collection;
        }
      };
    }
  };
  window.firebase.firestore.FieldValue = {
    serverTimestamp: () => ({ __serverTimestamp: true })
  };

  const source = fs.readFileSync(path.join(__dirname, "..", "js", "roulette.js"), "utf8");
  window.eval(source);
  await Promise.resolve();

  assert.deepEqual(calls.slice(0, 3), [
    ["collection", "roulette-leaderboard"],
    ["orderBy", "score", "desc"],
    ["limit", 5]
  ]);
  const leaderboard = window.document.getElementById("dr-leaderboard");
  assert.match(leaderboard.textContent, /<b>Logan<\/b>.*A.*123\.5/);
  assert.equal(leaderboard.querySelector("b"), null, "display names must render as text, not HTML");
  assert.equal(leaderboard.querySelectorAll("tbody tr").length, 2);

  assert.equal(window.document.getElementById("dr-lb-submit"), null, "no score form exists before a game is completed");

  const api = window.__dynastyRoulette;
  const game = api.newGame();
  game.lineup.forEach((entry, index) => {
    const player = {
      id: `p${index}`,
      _key: `p${index}|2026`,
      name: `Player ${index}`,
      value: 10 + index,
      classic_positions: ["PG", "SG", "SF", "PF", "C"]
    };
    entry.player = player;
    game.seen[player._key] = player;
  });

  api.renderGrade();
  const input = window.document.getElementById("dr-lb-name");
  const button = window.document.getElementById("dr-lb-submit");
  assert.ok(input && button, "submission controls appear after a completed game is graded");
  input.value = "   Very    Long Dynasty Manager Name   ";
  button.click();
  await Promise.resolve();
  await Promise.resolve();

  assert.equal(submitted.name, "Very Long Dynasty Manage");
  assert.equal(typeof submitted.score, "number");
  assert.equal(submitted.grade, "S");
  assert.deepEqual(submitted.ts, { __serverTimestamp: true });
  assert.equal(button.disabled, true, "one completed game can only be submitted once in the UI");
  assert.equal(input.disabled, true);

  api.resetGame();
  assert.equal(window.document.getElementById("dr-lb-submit"), null, "starting over removes the stale completed-game form");

  console.log("roulette leaderboard tests passed");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
