// After the Jekyll build: node tests/threat-control-guide-batch.browser.cjs airtable ...
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium, webkit } = require('playwright');

const slugs = process.argv.slice(2);
assert.ok(slugs.length && slugs.every(s => /^[a-z0-9-]+$/.test(s)), 'Supply the guide slugs to check');
const site = path.resolve(process.env.TM_SITE || path.join(__dirname, '../docs/_site'));
const origin = 'https://hth.invalid';
const engine = process.env.TM_BROWSER === 'webkit' ? webkit : chromium;

async function checkGuide(page, slug, roundTrip) {
  await page.goto(origin + '/guides/' + slug + '/#threat-control-model');
  const dialog = page.locator('#tm-dialog[open]');
  const model = await dialog.evaluate(el => JSON.parse(el.dataset.model));
  const guide = fs.readFileSync(path.resolve(__dirname, '../docs/_guides', slug + '.md'), 'utf8');
  const headings = [...guide.matchAll(/^### (\d+\.\d+ [^\n]+)\n\s*\*\*Profile Level:\*\*/gm)]
    .map(m => m[1].replace(/`([^`]+)`/g, '$1'));
  assert.deepEqual(await page.locator('.tm-control-link').evaluateAll(links =>
    links.map(link => link.previousElementSibling.textContent.trim())), headings);
  const ids = Object.values(model.controls).map(c => c.monitoring.technique).filter(Boolean);
  assert.deepEqual(await page.locator('.guide-body details[id^="monitor-"]').evaluateAll(els =>
    els.map(el => el.id)), ids);
  for (const [id, threat] of Object.entries(model.threats)) {
    await page.locator('#tm-threat').selectOption(id);
    assert.equal(await page.locator('#tm-graph .tm-overlay path').count(), threat.path.length);
  }
  for (const [id, control] of Object.entries(model.controls)) {
    await page.locator('#tm-control').selectOption(id);
    await page.locator('#tm-tab-Details').click();
    assert.ok(await page.getByText('Functional evidence', { exact: true }).isVisible());
    const forward = page.getByRole('link', { name: 'Open monitoring Code Pack' });
    const key = control.monitoring.technique;
    assert.equal(await forward.count(), key ? 1 : 0);
    if (key && roundTrip) {
      await forward.click();
      const pack = page.locator('details#' + key + '[open]');
      assert.ok(await pack.locator('summary').isVisible(), key);
      assert.equal(new URL(page.url()).hash, '#' + key);
      await pack.getByRole('link', { name: 'View monitoring in Threat & Control Model' }).click();
      assert.equal(await page.locator('#tm-control').inputValue(), id);
      assert.ok(await page.locator('#tm-Details').isVisible());
      assert.equal(new URL(page.url()).hash, '#' + slug + '/tm-' + id.replace('.', '-') + '/' + key);
    }
  }
  assert.ok(await dialog.evaluate((el, viewport) => {
    const box = el.getBoundingClientRect();
    return document.documentElement.scrollWidth <= viewport.width &&
      box.width <= viewport.width + 1 && box.height <= viewport.height + 1;
  }, page.viewportSize()), slug);
  await page.keyboard.press('Escape');
  await dialog.waitFor({ state: 'detached', timeout: 1500 });
  assert.equal(await dialog.count(), 0, slug);
}

(async () => {
  const browser = await engine.launch();
  try {
    for (const [width, height] of [[320, 568], [390, 844], [667, 320]]) {
      const context = await browser.newContext({
        viewport: { width, height }, isMobile: true, hasTouch: true,
        reducedMotion: 'reduce', serviceWorkers: 'block',
      });
      await context.route('**/*', route => {
        const url = new URL(route.request().url());
        const file = path.resolve(site, '.' + decodeURIComponent(url.pathname),
          url.pathname.endsWith('/') ? 'index.html' : '');
        if (url.origin !== origin || !file.startsWith(site + path.sep) ||
            !fs.existsSync(file) || !fs.statSync(file).isFile()) return route.abort();
        return route.fulfill({ path: file });
      });
      const page = await context.newPage();
      for (const slug of slugs) await checkGuide(page, slug, width === 320);
      console.log(engine.name(), width, height, slugs.length, 'guides PASS');
      await context.close();
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
