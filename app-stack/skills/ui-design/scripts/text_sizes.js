/* Count the text sizes a screen really renders. A screen can break its type scale while every rule
   looks fine alone: px beside em, or a second stylesheet.

   Paste it in the browser's console on the open screen, or run the file's text in Playwright:
       await page.evaluate(fs.readFileSync('<skill dir>/scripts/text_sizes.js', 'utf8'))

   It returns { sizes: [{ px, characters, sample }], close: [[a, b]] }, the largest size first. `close`
   holds neighbours less than 1 px apart, usually a mistake. It reads visible text, field values and
   placeholders in this page only, and never returns a field's content, which can be a key: no iframes, shadow roots, images or SVG. It changes nothing.
*/
(() => {
  const found = new Map();
  const add = (element, text, sample = text) => {
    text = text.replace(/\s+/g, ' ').trim();
    if (!text) return;
    const box = element.getBoundingClientRect();
    if (box.width <= 1 || box.height <= 1) return; // text kept for screen readers only
    if (element.checkVisibility && !element.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return;
    const px = Math.round(parseFloat(getComputedStyle(element).fontSize) * 100) / 100;
    const size = found.get(px) || { px, characters: 0, sample: sample.replace(/\s+/g, ' ').trim().slice(0, 60) };
    size.characters += text.length;
    found.set(px, size);
  };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const parent = walker.currentNode.parentElement;
    if (!parent.closest('svg, script, style, noscript, template, textarea, option')) add(parent, walker.currentNode.data);
  }
  const notText = ['hidden', 'password', 'checkbox', 'radio', 'range', 'color', 'file', 'image'];
  for (const field of document.querySelectorAll('input, textarea, select')) {
    if (!notText.includes(field.type)) add(field, field.value || field.placeholder || '', '(a field)');
  }
  const sizes = [...found.values()].sort((a, b) => b.px - a.px);
  const close = [];
  for (let i = 1; i < sizes.length; i++) if (sizes[i - 1].px - sizes[i].px < 0.99) close.push([sizes[i - 1].px, sizes[i].px]);
  return { sizes, close };
})()
