// flight-deck's owner_headline.cjs: it prints what the owner's page would show, from the page's own code. No browser.
// Run: node tools/test_owner_headline.cjs
process.env.TZ = "UTC";
const assert = require("node:assert/strict");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const script = path.join(__dirname, "../agent-harness/skills/flight-deck/scripts/owner_headline.cjs");
const { pageLogic, report } = require(script);
const page = pageLogic(path.join(__dirname, "../agent-harness/skills/flight-deck/assets/owner-page.html"));
const updated = "2026-12-17T10:00:00Z", later = "2999-01-01T10:00:00Z";
const say = (status) => report({ updated, ...status }, page);
const phase = (name, state, more = {}) => ({ name, state, ...(state === "done" ? {} : { eta: later }), ...more });
const release = (state, more = {}) => phase("Version 2", state, { release: true, ...more });

// The headline, with releases between phases.
for (const [milestones, headline] of [
  [[phase("A", "done"), phase("B", "now")], "Phase 2 of 2: B"],
  [[phase("A", "done"), release("next", { go: true }), phase("B", "next")], "Waiting for your go: Version 2"],
  [[phase("A", "done"), release("next", { go: true })], "Everything is built"],
  [[phase("A", "done"), release("now", { go: true }), phase("B", "next")], "Releasing: Version 2"],
  [[phase("A", "done"), release("next"), phase("B", "next")], "Next release: Version 2"],
  [[phase("A", "done"), release("done", { at: updated }), phase("B", "now")], "Phase 2 of 2: B"],
  [[phase("A", "done"), release("done", { at: updated })], "Everything is in production"],
  [[phase("A", "done"), release("done", { at: updated }), phase("B", "done")], "Everything is built, not all released yet"],
  [[phase("A", "done")], "Everything is done"],
]) assert.equal(say({ milestones }).lines[0], "HEADLINE  " + headline);

// A finished phase says whether it shipped; a release says since when.
const rows = say({ milestones: [phase("A", "done"), release("done", { at: updated }), phase("B", "done"), phase("C", "now")] }).lines.filter((l) => l.startsWith("  ✓"));
assert.deepEqual(rows.map((r) => r.split("  |  ")[1]).map((r) => r.replace(/since .*,/, "since X,")), ["Released", "In production since X, reviewed and tested", "Built, not released yet"]);
assert.match(say({ milestones: [phase("A", "done"), phase("B", "now")] }).lines.join("\n"), /✓ A {2}\| {2}Done/);

// A go that isn't a release is only done, and a phase can be live without a release of the app.
const pilot = say({ milestones: [phase("A", "done"), release("done", { at: updated }), phase("Pilot", "done", { go: true }), phase("Guides", "done", { at: updated })] });
assert.equal(pilot.lines[0], "HEADLINE  Everything is in production");
assert.match(pilot.lines.join("\n"), /Pilot {2}\| {2}Done\n.*Guides {2}\| {2}Live since /);
assert.match(pilot.warnings.join(), /"Pilot": finished on a go but has no "release"/);
assert.deepEqual(say({ milestones: [release("done", { at: updated }), phase("Pilot", "done", { go: true, release: false })] }).warnings, []);
assert.match(say({ see: [{ title: "Old", eta: "2020-01-01T10:00:00Z" }, { title: "None" }, { title: "Fine", link: "https://example.com" }] }).warnings.join("\n"), /^see "Old": no link, and its ETA has passed\nsee "None": no link, and no ETA$/);

// What the page ignores or can't show right is warned about; a clean status has no warning.
assert.deepEqual(say({ milestones: [phase("A", "now")], percent: 10 }).warnings, []);
assert.deepEqual(say({ milestones: [{ name: "A", eta: later }] }).warnings, ['"A": has no state; write "done", "now" or "next"']);
const warned = report({ phase: "Old", progress: 3, milestones: [{ name: "A", state: "current", eta: "2020-01-01T10:00:00Z", owner: "x" }, { name: "B", state: "next" }, release("done")] }, page).warnings.join("\n");
for (const part of ['"progress" is not shown', '"phase" is not shown', '"updated" is missing', 'state "current"', "ETA has passed", '"B": no ETA', '"owner" is not shown', '"at", when it went live'])
  assert(warned.includes(part), part);

// The command: 0 clean, 1 with warnings, 2 when it can't run.
const run = (input) => spawnSync(process.execPath, [script, "-"], { input, encoding: "utf8" });
assert.equal(run(JSON.stringify({ updated, milestones: [phase("A", "now")] })).status, 0);
assert.equal(run(JSON.stringify({ milestones: [phase("A", "now")] })).status, 1);
for (const bad of ["{", "[]"]) { const r = run(bad); assert.equal(r.status, 2); assert.match(r.stderr, /^owner_headline: /); }
console.log("ok");
