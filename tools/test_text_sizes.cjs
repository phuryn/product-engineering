// Runs ui-design's text_sizes.js in a real browser: node tools/test_text_sizes.cjs
// Needs Playwright, installed or on NODE_PATH; CHROMIUM_EXECUTABLE_PATH names an installed Chrome.
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const script = fs.readFileSync(path.join(__dirname, '../app-stack/skills/ui-design/scripts/text_sizes.js'), 'utf8');
const page_ = `<!doctype html><style>
  body { font: 16px sans-serif } .hidden { display: none; font-size: 40px } .unseen { visibility: hidden; font-size: 41px }
  .reader { position: absolute; width: 1px; height: 1px; overflow: hidden; font-size: 42px }
  small { font-size: .95em } h1 { font-size: 24px } input { font-size: 14px }
</style><h1>Title</h1><p>Main text <small>almost the same</small></p><p class="hidden">no</p><p class="unseen">no</p>
<span class="reader">no</span><svg width="50" height="20"><text y="15" font-size="9">no</text></svg>
<input placeholder="Your name"><input type="password" value="secret" style="font-size: 43px"><input type="hidden" value="no">
<input value="sk-typed-key" style="font-size: 30px"><textarea style="font-size: 20px">typed</textarea>
<input type="checkbox" style="font-size: 11px"><input type="radio" value="no" style="font-size: 11.5px">
<div contenteditable style="font-size: 18px">sk-in-an-editor</div>
<select style="font-size: 12.24px"><option value="">Choose a country</option></select><b style="font-size: 11.24px">x</b>
<form style="font-size: 50px">Tag <input name="tagName"><input name="closest"><input name="getBoundingClientRect"><input name="checkVisibility"></form><i style="font-size: 49.01px">y</i>`;

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE_PATH || undefined });
  try {
    const page = await browser.newPage();
    await page.setContent(page_);
    const before = await page.content();
    const result = await page.evaluate(script);
    assert.deepStrictEqual(result.sizes.map((size) => size.px), [50, 49.01, 30, 24, 20, 18, 16, 15.2, 14, 12.24, 11.24]);
    assert.deepStrictEqual(result.close, [[50, 49.01], [16, 15.2]]);
    assert.strictEqual(result.sizes[6].where, 'p');
    assert.strictEqual(result.sizes[0].where, 'form');
    assert.strictEqual(result.sizes[9].characters, 'Choose a country'.length);
    assert.strictEqual(result.sizes[4].characters, 5);
    for (const text of ['secret', 'sk-', 'typed', 'Main', 'Title']) assert.ok(!JSON.stringify(result).includes(text), text);
    assert.strictEqual(await page.content(), before);
    console.log('ok');
  } finally {
    await browser.close();
  }
})().catch((error) => { console.error(error); process.exit(1); });
