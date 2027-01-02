// flight-deck's owner page (agent-harness/skills/flight-deck/assets/owner-page.html) in a real browser:
// the short view and its details, answers, drafts, ETAs, links, failures and both themes, against an injected database.
// Requires Playwright (`playwright` or `playwright-core`, installed or on NODE_PATH) and a Chromium.
// Run: node tools/test_owner_page.cjs
// Optional: CHROMIUM_EXECUTABLE_PATH (an installed Chrome); CAPTURE_DIR for screenshots of both themes.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
let chromium;
try { ({ chromium } = require("playwright")); }
catch { ({ chromium } = require("playwright-core")); }
const html = fs.readFileSync(path.join(__dirname, "../agent-harness/skills/flight-deck/assets/owner-page.html"), "utf8");

// The harness is injected before the shipped script. No fixture or stub goes in the page.
function inject({ data, remembered, storageBlocked, unavailable, slow }) {
  if (storageBlocked) Object.defineProperty(window, "localStorage", { get() { throw new Error("Unavailable"); } });
  else if (remembered) localStorage.setItem("flight-deck-more", remembered);
  const callbacks = {}, failures = {};
  window.testDb = {
    data, subscriptions: [], writes: [], failSave: null, delaySave: 0,
    push(name, docs) {
      data[name] = docs;
      callbacks[name]({ docs: Object.entries(docs).map(([id, value]) => ({ id, data: () => value })) });
    },
    fail(name) { failures[name](new Error("Unavailable")); },
  };
  if (unavailable === "absent") return;
  window.claude = { async use(name) {
    if (unavailable === "rejected") throw new Error("Unavailable");
    if (unavailable === "null") return null;
    if (name !== "db") throw new Error("Unexpected capability");
    return { collection(name) {
      return {
        onSnapshot(success, failure) {
          testDb.subscriptions.push(name);
          callbacks[name] = success; failures[name] = failure;
          if (slow === true) return;
          queueMicrotask(() => slow === name ? testDb.fail(name) : testDb.push(name, data[name]));
        },
        doc(id) { return { async set(value) {
          testDb.writes.push({ name, id, value });
          if (testDb.delaySave) await new Promise((resolve) => setTimeout(resolve, testDb.delaySave));
          if (testDb.failSave) throw { code: testDb.failSave };
          testDb.push(name, { ...data[name], [id]: value });
        } }; },
      };
    } };
  } };
}

const task = (title, group = "now", order = 1) => ({ title, kind: "task", group, order, what: "Check the current settings.", after: "Continue the work." });
const fixture = () => ({
  status: { current: { percent: 40, updated: "2026-12-17T17:50:00Z",
    milestones: [
      { name: "Prototype", state: "done", duration: "2 h" },
      { name: "Integration", state: "now", duration: "1–1.5 h", eta: ["2026-12-17T20:00:00Z", "2026-12-17T20:30:00Z"] },
      { name: "Checks", state: "next", duration: "1 h", eta: "2026-12-17T22:00:00Z" },
      { name: "First release", state: "next", duration: "30 min", eta: "30 min after your go", go: true },
    ],
    see: [{ title: "The new checkout, on dev", eta: "2026-12-17T21:00:00Z" }, { title: "Before and after, 12 screens", link: "https://example.com/screens" }],
    done: ["The request handler"], now: ["Testing the integration"], next: ["The import"],
    board: [
      { title: "Release checks", column: "next" },
      { title: "Integration tests", column: "now" },
      { title: "Account access", column: "blocked", note: "Waiting on the owner for access" },
      { title: "Request handler", column: "done", note: "Checks passed" },
      { title: "Error handling", column: "done", note: "Failure cases verified" },
    ],
  } },
  items: {
    release: { ...task("Approve the first release", "gate"), kind: "gate" },
    access: task("Grant account access", "now", 3),
    choose: { ...task("Choose the study scope", "decide"), kind: "decision", options: [{ id: "small", label: "Focused", recommended: true }, { id: "wide", label: "Broad" }] },
    later: task("Review the comparison", "later"),
    answered: task("Check the settings", "now", 0),
  },
  answers: { answered: { done: true, note: "Checked", at: "2026-11-06T14:15:00Z" }, release: { note: "Check the rollback first", at: "2026-11-06T14:15:00Z" } },
});
const NOW = "2026-12-17T18:00:00Z";

(async () => {
  const browser = await chromium.launch({ headless: true, ...(process.env.CHROMIUM_EXECUTABLE_PATH ? { executablePath: process.env.CHROMIUM_EXECUTABLE_PATH } : {}) });
  const contexts = [];
  const plain = (text) => text.replace(/\u202f/g, " ");
  async function open(data = fixture(), extra = {}) {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, colorScheme: "light", timezoneId: "America/New_York", locale: "en-US" });
    contexts.push(context);
    const errors = [];
    const page = await context.newPage();
    page.on("pageerror", (e) => errors.push(e));
    await page.route("https://flight-deck.test/**", (route) => route.fulfill({ contentType: "text/html; charset=utf-8", body: html }));
    await page.clock.install({ time: NOW });
    await page.addInitScript(inject, { data, ...extra });
    await page.goto("https://flight-deck.test/");
    if (extra.slow !== true) await page.waitForFunction(() => document.querySelector("#summary").textContent !== "Loading…");
    const text = (selector) => page.locator(selector).innerText().then(plain);
    const texts = (selector) => page.locator(selector).allInnerTexts().then((list) => list.map(plain));
    const status = (change) => page.evaluate((change) => testDb.push("status", { current: { ...testDb.data.status.current, ...change } }), change);
    return { page, errors, text, texts, status };
  }
  try {
    // The short view: what needs the owner, the phase, when everything is built, what they can see, their asks.
    const { page, errors, text, texts, status } = await open();
    assert.deepEqual(await page.evaluate(() => testDb.subscriptions), ["status", "items", "answers"]);
    assert.equal(await text("#summary"), "4 things need you · updated today 12:50 PM");
    assert.equal(await text(".phase"), "Phase 2 of 3: Integration"); // The release waits for the owner's go, so it isn't counted
    assert.equal(await text(".built"), "Everything built, ETA today 05:00 PM · 40% done"); // nor in the time until everything is built.
    assert.equal(await text(".then"), "Then it waits for your go: First release");
    assert.deepEqual(await texts(".see li"), ["Before and after, 12 screens", "The new checkout, on dev\ntoday 04:00 PM"]);
    assert.equal(await page.locator(".see a").getAttribute("href"), "https://example.com/screens");
    assert.equal(await page.locator(".steps").isVisible(), false);
    assert.deepEqual(await texts("#root .item h3"), ["Check the settings", "Grant account access", "Choose the study scope", "Approve the first release", "Review the comparison"]);
    assert.deepEqual(await texts("#root .tag"), ["Task"]); // A heading that names the kind needs no tag; "Before a later milestone" doesn't.

    // The details open on request, stay open across an update, and keep a keyboard user's place.
    await page.locator(".more > summary").focus();
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => localStorage.getItem("flight-deck-more") === "open");
    assert.deepEqual(await texts(".steps th"), ["Phase", "Duration", "ETA"]);
    assert.deepEqual(await texts(".steps td.eta"), ["Done", "today 03:00 PM–03:30 PM", "today 05:00 PM", "30 min after your go"]);
    assert.equal(await text('.step[aria-current="step"] .step-name'), "Integration");
    assert.deepEqual(await texts(".board-group h4"), ["Now", "Blocked", "Next", "Done"]);
    assert.equal(await page.locator(".board-list li").count(), 5);
    await status({ done: ["One", "Two", "Three", "Hidden fourth"] });
    assert(await page.locator(".steps").isVisible());
    assert(await page.locator(".more > summary").evaluate((node) => node === document.activeElement));
    assert.deepEqual(await page.locator(".lines").first().locator("li").allInnerTexts(), ["One", "Two", "Three"]);

    // Where the work is, through to the end.
    const phases = (states, go) => [...states.map((state, i) => ({ name: "P" + (i + 1), state, eta: "2026-12-17T2" + i + ":00:00Z" })), ...(go ? [{ name: "Release", state: go, go: true, eta: "2026-12-18T14:00:00+0100" }] : [])];
    for (const [milestones, title, built, then] of [
      [phases(["done", "next"], "next"), "Phase 2 of 2: P2", "Everything built, ETA today 04:00 PM", "Then it waits for your go: Release"],
      [phases(["now", "next"]), "Phase 1 of 2: P1", "Everything built, ETA today 04:00 PM", null],
      [phases(["done", "done"], "next"), "Everything is built", null, "Waiting for your go: Release"],
      [phases(["done", "done"], "now"), "On your go: Release", "ETA tomorrow 08:00 AM", null],
      [phases(["done", "done"], "done"), "Everything is done", null, null],
      [[{ name: "Only", state: "now" }], "Phase 1 of 1: Only", "No ETA yet", null],
      // A go in the middle of the plan: before it, while it waits, once given, and with later work started meanwhile.
      ...[["now", "next", "next", "Phase 1 of 2: Build", "Ready for your go, ETA today 03:00 PM", "Then it waits for your go: Pilot"],
        ["done", "next", "next", "Waiting for your go: Pilot", null, null],
        ["done", "now", "next", "On your go: Pilot", "ETA today 04:00 PM", null],
        ["done", "next", "now", "Phase 2 of 2: Feedback", "Everything built, ETA today 05:00 PM", "Also waits for your go: Pilot"],
      ].map(([build, pilot, feedback, ...shown]) => [[{ name: "Build", state: build, eta: "2026-12-17T20:00:00Z" }, { name: "Pilot", state: pilot, go: true, eta: "2026-12-17T21:00:00Z" }, { name: "Feedback", state: feedback, eta: "2026-12-17T22:00:00Z" }], ...shown]),
      // Phases that overlap: a finished one gives no ETA. Of the rest, nothing is promised before the latest start and end.
      [[{ name: "Review", state: "now", eta: "2026-12-17T22:00:00Z" }, { name: "Docs", state: "done", eta: "2026-12-17T10:00:00Z" }], "Phase 1 of 2: Review", "Everything built, ETA today 05:00 PM", null],
      [[{ name: "Review", state: "now", eta: ["2026-12-17T20:00:00Z", "2026-12-17T22:00:00Z"] }, { name: "Docs", state: "now", eta: "2026-12-17T21:00:00Z" }], "Phase 1 of 2: Review", "Everything built, ETA today 04:00 PM–05:00 PM", null],
      [[["2026-12-17T20:00:00Z", "2026-12-18T00:00:00Z"], "after translation", ["2026-12-17T22:00:00Z", "2026-12-17T23:00:00Z"]].map((eta) => ({ name: "Work", state: "next", eta })), "Phase 1 of 3: Work", "Everything built, ETA today 05:00 PM–07:00 PM", null],
      [["2026-12-17T20:00:00Z", "after translation"].map((eta) => ({ name: "Work", state: "next", eta })), "Phase 1 of 2: Work", "Everything built, ETA after translation", null],
      [[], "Planning", null, null],
    ]) {
      await status({ percent: null, milestones, phase: "Planning" });
      assert.deepEqual([await texts(".phase"), await texts(".built"), await texts(".then")], [[title], built ? [built] : [], then ? [then] : []]);
    }
    await status({ milestones: [{ name: "Built", state: "done" }, { name: "Review", state: "now" }, { name: "Release", state: "next", eta: " " }] });
    assert.deepEqual(await texts(".steps td.eta"), ["Done", "No ETA yet", "No ETA yet"]); // A missing ETA shows; it never drops the column.
    assert.deepEqual(await texts(".steps th"), ["Phase", "ETA"]); // No durations written: no Duration column.
    // A release is its own row: since when it is live, and which finished phases it carried.
    await status({ percent: 60, done: [], now: [], next: [], board: [], milestones: [
      { name: "Search", state: "done", duration: "5 h" }, { name: "Version 12", state: "done", release: true, at: "2026-12-17T15:20:00Z" },
      { name: "Shared folders", state: "done", duration: "7 h" }, { name: "Version 13", state: "next", release: true, go: true, eta: "1 h after your go" },
      { name: "Import from a spreadsheet", state: "now", duration: "3–4 h", eta: "2026-12-17T22:00:00Z" }, { name: "Version 14", state: "next", release: true, eta: "2026-12-18T15:00:00Z" }] });
    assert.deepEqual(await texts(".steps td.eta"), ["Released", "In production since today 10:20 AM\nReviewed and tested", "Built, not released yet", "1 h after your go", "today 05:00 PM", "tomorrow 10:00 AM"]);
    assert.deepEqual(await texts(".steps th"), ["Phase", "Duration", "Status"]);
    assert.deepEqual(await texts(".step.release .tag"), ["Release", "Release", "Release"]);
    assert.deepEqual([await text(".phase"), await text(".built"), await text(".then")], ["Phase 3 of 3: Import from a spreadsheet", "Everything built, ETA today 05:00 PM · 60% done", "Also waits for your go: Version 13"]);
    if (process.env.CAPTURE_DIR) {
      fs.mkdirSync(process.env.CAPTURE_DIR, { recursive: true });
      const size = page.viewportSize();
      await page.evaluate(() => document.activeElement.blur());
      for (const theme of ["light", "dark"]) for (const width of [1440, 390]) {
        await page.emulateMedia({ colorScheme: theme });
        await page.setViewportSize({ width, height: 900 });
        await page.locator(".status").screenshot({ path: path.join(process.env.CAPTURE_DIR, `release-${theme}-${width}.png`) });
      }
      await page.emulateMedia({ colorScheme: null });
      await page.setViewportSize(size);
    }
    await status({ milestones: [{ name: "Search", state: "done" }, { name: "Version 12", state: "done", release: true }] });
    assert.deepEqual([await text(".phase"), await texts(".steps td.eta")], ["Everything is in production", ["Released", "In production\nReviewed and tested"]]);
    await status({ milestones: [{ name: "Guides", state: "done", at: "2026-12-17T15:20:00Z" }] }); // Live on its own, in a plan with no release.
    assert.deepEqual([await texts(".steps th"), await texts(".steps td.eta")], [["Phase", "Status"], ["Live since today 10:20 AM"]]);
    await status({ see: [{ title: "The preview" }, { title: "Not a link", link: "javascript:alert(1)", eta: "tomorrow" }] });
    assert.deepEqual([await text("#see-title"), await texts(".see li"), await page.locator(".see a").count()], ["Next for you to see", ["The preview\nNo ETA yet", "Not a link\ntomorrow"], 0]);
    await status({ see: [], updated: "25 Oct, 14:10", milestones: null, done: null, now: null, next: null, board: Array.from({ length: 12 }, (_, i) => ({ title: "Work " + i, column: i < 2 ? "unknown" : "done" })) });
    assert.equal(await page.locator(".see").count(), 0);
    assert((await text("#summary")).endsWith("updated 25 Oct, 14:10")); // Not a time with its offset: shown as written.
    assert.equal(await page.locator(".board-list li").count(), 10);
    assert.deepEqual(await texts(".board-group h4"), ["Next", "Done"]); // Empty groups are left out.
    await status({ board: [] });
    assert.equal(await page.locator(".more").count(), 0); // Nothing more to show: no control for it.
    // Text as an agent writes it, then the links it must give as [text, address].
    const same = (list) => list.map((x) => [x, x]);
    for (const [note, links] of [
      ["See claude.ai/artifact/Abc123, then https://example.com/a?b=1.", [["claude.ai/artifact/Abc123", "https://claude.ai/artifact/Abc123"], ...same(["https://example.com/a?b=1"])]],
      ["And [the page](https://example.com/c), [a draft](https://example.org/e_(1)).", [["the page", "https://example.com/c"], ["a draft", "https://example.org/e_(1)"]]],
      ["(https://example.org/report_(latest)), `https://example.org/d` or **https://example.org/f**", same(["https://example.org/report_(latest)", "https://example.org/d", "https://example.org/f"])],
      ["https://example.org/reports/(sales_(EMEA))/2026 https://example.org/?q=order* https://example.org/?f[]", same(["https://example.org/reports/(sales_(EMEA))/2026", "https://example.org/?q=order*", "https://example.org/?f[]"])],
      ["[an open one](https://example.org/g and more", same(["https://example.org/g"])],
      ["Not me@claude.ai/x, notclaude.ai/x, https://. or [this](javascript:alert(1))", []],
    ]) {
      await status({ board: [{ title: "Links", column: "done", note }] });
      assert.deepEqual(await page.locator(".board-note a").evaluateAll((nodes) => nodes.map((n) => [n.innerText, n.getAttribute("href")])), links);
      if (!note.includes("](http")) assert.equal(await text(".board-note"), note); // No word of the note is lost.
    }
    assert.deepEqual(errors, []);

    // Answers: a gate waits for the go in chat, a decision comes preselected, a draft survives everything but its own Save.
    const asks = await open();
    const gate = asks.page.locator("#item-release"), choice = asks.page.locator("#item-choose"), access = asks.page.locator("#item-access");
    assert.equal(await gate.locator(".go").count(), 1);
    assert.equal(await gate.locator("button").innerText(), "Save note"); // Saving on a gate is never the go.
    await gate.locator("textarea").fill("Verify the rollback before the go");
    await gate.locator("button").click();
    await asks.page.waitForFunction(() => testDb.data.answers.release.note === "Verify the rollback before the go");
    assert((await asks.text("#summary")).startsWith("4 things need you"));
    assert(await choice.locator('input[value="small"]').isChecked());
    await choice.locator('input[value="wide"]').check();
    await choice.locator("textarea").fill("Keep this draft");
    await access.locator("input[type=checkbox]").check();
    await access.locator("textarea").fill("Access is ready");
    const input = await access.locator("textarea").elementHandle();
    await asks.status({ phase: "", milestones: [{ name: "A changed phase", state: "now", eta: "2026-12-17T18:20:00Z" }] });
    assert(await input.evaluate((node) => node === document.activeElement && node.isConnected));
    assert.equal(await asks.text(".phase"), "Phase 1 of 1: A changed phase"); // The status holds no form: it updates while the owner types.
    await asks.page.clock.fastForward("00:21:00"); // An ETA passes, then the day turns, with the draft still in focus.
    await asks.page.waitForFunction(() => document.querySelector(".built .late"));
    assert.equal(await asks.text(".built"), "Late, was today 01:20 PM · 40% done");
    await asks.page.clock.fastForward("20:00:00");
    await asks.page.waitForFunction(() => !document.querySelector("#summary").innerText.includes("today"));
    assert(await input.evaluate((node) => node === document.activeElement && node.value === "Access is ready"));
    await asks.page.locator("h1").click();
    assert.equal(await choice.locator("textarea").inputValue(), "Keep this draft");
    assert(await choice.locator('input[value="wide"]').isChecked());
    await choice.getByRole("button", { name: "Save", exact: true }).click();
    await asks.page.waitForFunction(() => testDb.data.answers.choose);
    assert.equal(await asks.page.evaluate(() => testDb.data.answers.choose.choice), "wide");
    assert((await asks.text("#summary")).startsWith("3 things need you"));
    assert.match(await choice.locator(".saved").innerText(), /^Saved .*\. It leaves this page once I've read it\.$/); // It stays until the agent reads it.
    await asks.page.evaluate(() => { testDb.failSave = "invalid_argument"; });
    await access.locator("button").click();
    await asks.page.getByText("This view can't save answers.", { exact: true }).waitFor();
    assert.equal(await access.locator("textarea").inputValue(), "Access is ready");
    await asks.page.evaluate(() => { testDb.failSave = null; testDb.delaySave = 300; });
    await access.locator("button").click();
    await access.locator("textarea").fill("A newer draft during Save");
    await asks.page.clock.runFor(400);
    await asks.page.waitForFunction(() => testDb.data.answers.access);
    await asks.page.locator("h1").click();
    assert.equal(await access.locator("textarea").inputValue(), "A newer draft during Save");
    // A note without the tick leaves the task waiting, and the page says so.
    await access.locator("input[type=checkbox]").uncheck();
    await access.locator("button").click();
    await asks.page.clock.runFor(400);
    await asks.page.waitForFunction(() => testDb.data.answers.access.done === false);
    assert((await asks.text("#summary")).startsWith("3 things need you"));
    assert.match(await access.locator(".saved").innerText(), /^Saved .*\. It stays here until you've done it\.$/);
    await access.locator("input[type=checkbox]").check();
    await access.locator("button").click();
    await asks.page.clock.runFor(400);
    await asks.page.waitForFunction(() => testDb.data.answers.access.done === true);
    assert((await asks.text("#summary")).startsWith("2 things need you"));
    await asks.page.locator("#summary a").click();
    assert(await asks.page.locator("#waiting").evaluate((node) => Math.abs(node.getBoundingClientRect().top) < 40));
    // A page that held several initiatives: each card left on it still says which it was for.
    await asks.page.evaluate(() => { testDb.push("status", { api: { phase: "Old area" } }); testDb.push("items", { old: { ...testDb.data.items.access, area: "api" } }); });
    assert.equal(await asks.text("#status"), "No status yet.");
    assert.equal(await asks.page.locator("#item-old .tag").first().innerText(), "api");
    assert.deepEqual(asks.errors, []);

    // Any common ISO 8601 offset form parses, a range across a clock change names its zones, other text stays as written.
    const timed = await open({ status: { current: { updated: "2026-12-17 12:50:00-05:00", milestones: [
      { name: "Window", state: "next", eta: ["2026-11-01T05:45:00Z", "2026-11-01T06:15:00Z"] },
      { name: "Build", state: "now", eta: ["2026-12-17T20:00:00Z", "2026-12-17T20:30:00.123456Z"] },
      { name: "Docs", state: "next", eta: "after the checks" },
      { name: "On dev", state: "next", eta: "2026-12-18T14:00:00+0100" },
    ] } }, items: {}, answers: {} }, { remembered: "open" });
    assert.deepEqual(await timed.texts(".steps td.eta"), ["Late, was Sun, Nov 1 01:45 AM EDT–01:15 AM EST", "today 03:00 PM–03:30 PM", "after the checks", "tomorrow 08:00 AM"]);
    assert.equal(await timed.text("#summary"), "Nothing needs you · updated today 12:50 PM");
    assert.equal(await timed.text("#root"), "");
    assert.deepEqual(timed.errors, []);

    // Nothing is claimed while loading, when storage or the database is missing, or after a failed read.
    const loading = await open(fixture(), { slow: true });
    assert.equal((await loading.text(".wrap")).trim().split(/\n+/).pop(), "Loading…");
    const blocked = await open(fixture(), { storageBlocked: true });
    assert.equal(await blocked.page.locator(".steps").isVisible(), false);
    assert.deepEqual(blocked.errors, []);
    for (const unavailable of ["absent", "null", "rejected"]) {
      const opened = await open(fixture(), { unavailable });
      assert((await opened.text(".notice")).includes(unavailable === "rejected" ? "couldn't load" : "claude.ai"));
      assert.deepEqual([await opened.text("#summary"), await opened.text("#status")], ["", ""]);
      assert.deepEqual(opened.errors, []);
    }
    const failed = await open(fixture(), { slow: "status" });
    assert((await failed.text("#status")).includes("The status couldn't load"));
    assert.equal(await failed.page.locator(".item").count(), 5);
    await failed.page.evaluate(() => testDb.push("status", testDb.data.status));
    assert.equal(await failed.text(".phase"), "Phase 2 of 3: Integration");
    await failed.page.evaluate(() => testDb.fail("status")); // A status that stops updating doesn't pass for a current one.
    assert((await failed.text("#status")).includes("The status couldn't load"));
    assert.equal(await failed.text("#summary"), "4 things need you");
    await failed.page.evaluate(() => testDb.fail("answers"));
    assert((await failed.text("#root")).includes("The list couldn't load"));
    assert.equal(await failed.text("#summary"), "");

    // Both themes, short and open, at every width, with long words too.
    const visual = await open(fixture());
    const fits = () => visual.page.evaluate(() => document.documentElement.scrollWidth === document.documentElement.clientWidth);
    for (const theme of ["light", "dark"]) {
      await visual.page.emulateMedia({ colorScheme: theme });
      for (const width of [1440, 768, 390, 360, 320]) {
        await visual.page.setViewportSize({ width, height: 1000 });
        for (const view of ["short", "open"]) {
          if ((await visual.page.locator(".more").evaluate((node) => node.open)) !== (view === "open")) await visual.page.locator(".more > summary").click();
          assert(await fits(), `${theme}, ${width}, ${view}: horizontal scroll`);
          if (view === "open") {
            const [head, list] = await visual.page.locator(".board-group").first().evaluate((node) => [...node.children].map((n) => ({ x: n.getBoundingClientRect().x, y: n.getBoundingClientRect().y })));
            assert(width <= 640 ? head.x === list.x && head.y < list.y : head.x < list.x && head.y === list.y); // A state's name sits above its work on a phone, beside it on a desktop.
            assert.equal(await visual.page.locator(".steps .duration").first().isVisible(), width > 480); // On a phone the duration moves under the phase's name.
            assert.equal(await visual.page.locator(".inline-duration").first().isVisible(), width <= 480);
          }
          for (const target of await visual.page.locator("summary, button, .see a, .check, .opt").all()) assert((await target.boundingBox()).height >= 44);
          if (process.env.CAPTURE_DIR && (width === 1440 || width === 390)) {
            fs.mkdirSync(process.env.CAPTURE_DIR, { recursive: true });
            await visual.page.screenshot({ path: path.join(process.env.CAPTURE_DIR, `${theme}-${width}-${view}.png`), fullPage: true });
          }
        }
      }
    }
    const long = "Long".repeat(100);
    await visual.status({ milestones: [{ name: long, state: "now", duration: long, eta: long }, { name: long, state: "next", go: true }], see: [{ title: long, link: "https://example.com" }, { title: long, eta: long }], done: [long], board: [{ title: long, column: "now", note: long }] });
    assert(await fits());
    // The dark palette is written twice, for the device's setting and for the viewer's choice; the two must not drift.
    const dark = [...html.matchAll(/:root(?::not\(\[data-theme="light"\]\)|\[data-theme="dark"\])\s*\{([^}]*)\}/g)].map((m) => m[1].replace(/\s+/g, " ").trim());
    assert.equal(dark.length, 2);
    assert.equal(dark[0], dark[1]);
    console.log("ok: owner page short view, details, answers, drafts, ETAs, links, failures and both themes at 1440/768/390/360/320");
  } finally {
    for (const context of contexts) await context.close();
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exitCode = 1; });
