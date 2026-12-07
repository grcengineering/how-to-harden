// Run after building docs/_site: node tests/threat-control-model.browser.cjs
// All page requests are fulfilled from the rendered site or blocked.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium, webkit} = require('playwright');

const site = path.resolve(process.env.TM_SITE || path.join(__dirname, '../docs/_site'));
const origin = 'https://hth.invalid';
const engine = process.env.TM_BROWSER === 'webkit' ? webkit : chromium;
const sizes = [[320, 568], [375, 667], [390, 844], [667, 320], [1280, 850]];

function guideHeadings(slug) {
  const source = fs.readFileSync(path.resolve(__dirname, '../docs/_guides', slug + '.md'), 'utf8');
  return [...source.matchAll(/^### (\d+\.\d+ [^\n]+)\n\s*\*\*Profile Level:\*\*/gm)].map(match => match[1]);
}

async function geometry(page) {
  const box = await page.evaluate(() => {
    const dialog = document.querySelector('dialog[open]');
    const rect = dialog?.getBoundingClientRect();
    return {
      pageWidth: document.documentElement.scrollWidth,
      bodyWidth: document.body.scrollWidth,
      width: innerWidth, height: innerHeight,
      x: rect && rect.left + rect.width / 2, y: rect && rect.top + rect.height / 2,
      contained: !rect || (rect.top >= 0 && rect.left >= 0 && rect.bottom <= innerHeight + 1 && rect.right <= innerWidth + 1),
      localOverflow: dialog && dialog.querySelector('.tm-body').scrollWidth > dialog.querySelector('.tm-body').clientWidth
    };
  });
  assert.equal(box.width, page.viewportSize().width, JSON.stringify(box));
  assert.ok(box.pageWidth <= box.width && box.bodyWidth <= box.width && box.contained && !box.localOverflow, JSON.stringify(box));
  if (box.x !== null && box.x !== undefined) {
    assert.ok(Math.abs(box.x - box.width / 2) < 2 && Math.abs(box.y - box.height / 2) < 2, JSON.stringify(box));
  }
}

async function route(context) {
  await context.route('**/*', async request => {
    const url = new URL(request.request().url());
    if (url.origin !== origin) return request.abort();
    const name = decodeURIComponent(url.pathname);
    const file = path.resolve(site, '.' + name, name.endsWith('/') ? 'index.html' : '');
    if (!file.startsWith(site + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) return request.abort();
    return request.fulfill({path: file});
  });
}

async function checkGuide(page, slug) {
  const url = origin + '/guides/' + slug + '/';
  const names = guideHeadings(slug);
  const section = (names.find(n => n.startsWith('2.2 ')) || names.at(-1)).split(' ')[0];
  const fragmentID = section.replace('.', '-');
  const dialog = page.locator('#tm-dialog');
  const isOpen = () => dialog.evaluate(d => d.open);
  const focused = selector => page.locator(selector).evaluate(el => el === document.activeElement);

  await page.goto(url + '?view=full');
  assert.equal(await isOpen(), false);
  assert.equal(await page.locator('.guide-doc-links #tm-open').count(), 1);
  const phone = page.viewportSize().width <= 860;
  const tablet = page.viewportSize().width >= 600 && phone;
  // Each guideline gets one row under its heading: profile level, model link and coverage dots.
  const headings = await page.locator('.tm-ctrl-row .tm-control-link').evaluateAll(links =>
    links.map(link => { const h = link.closest('.tm-ctrl-row').previousElementSibling; return [h.textContent.trim(), h.id]; }));
  assert.deepEqual(headings.map(([text]) => text), names);
  await page.locator('#tm-open').click();
  assert.equal(new URL(page.url()).hash, '#threat-control-model');
  assert.ok(await focused('#tm-close'));
  await geometry(page);

  await page.keyboard.press('Shift+Tab');
  assert.ok(await dialog.evaluate(d => d.contains(document.activeElement)), 'backward focus containment');
  await page.keyboard.press('Tab');
  assert.ok(await focused('#tm-close'), 'forward focus wrap');
  await page.locator('#tm-zm-in').click();
  await geometry(page);
  await page.locator('#tm-zm-fit').click();

  await page.getByRole('button', {name: 'Next threat', exact: true}).click();
  assert.equal(await page.locator('#tm-threat').inputValue(), 't1');
  // As in the design, the steppers stop at the first and last item instead of wrapping.
  await page.getByRole('button', {name: 'Previous threat', exact: true}).click();
  assert.equal(await page.locator('#tm-threat').inputValue(), 't1');
  const threatIDs = await page.locator('#tm-threat option').evaluateAll(xs => xs.map(x => x.value).filter(Boolean));
  for (const id of threatIDs) {
    await page.locator('#tm-threat').selectOption(id);
    // One attack path line per hop between the nodes on the threat's path.
    const hops = await dialog.evaluate((d, id) => JSON.parse(d.dataset.model).threats[id].path.length - 1, id);
    assert.equal(await page.locator('#tm-ap-layer .tm-ap-line').count(), hops, id);
  }
  await page.getByRole('button', {name: 'Next threat', exact: true}).click();
  assert.equal(await page.locator('#tm-threat').inputValue(), threatIDs.at(-1));
  await page.locator('#tm-all').click();
  await page.getByRole('button', {name: 'Next control', exact: true}).click();
  assert.equal(await page.locator('#tm-control').inputValue(), '1.1');
  await page.getByRole('button', {name: 'Previous control', exact: true}).click();
  assert.equal(await page.locator('#tm-control').inputValue(), '1.1');
  await page.locator('#tm-control').selectOption(section);
  assert.equal(new URL(page.url()).hash, '#' + slug + '/tm-' + fragmentID);
  await page.reload();
  assert.ok(await isOpen());
  assert.equal(await page.locator('#tm-control').inputValue(), section);
  await page.locator('#tm-tab-m').click();
  assert.ok(await page.locator('#tm-view-m').isVisible());
  assert.equal(await page.locator('#tm-tab-m').getAttribute('aria-selected'), 'true');
  await geometry(page);
  await page.locator('#tm-mx thead [data-choose="t1"]').click();
  assert.equal(await page.locator('#tm-threat').inputValue(), 't1');
  // A guideline row in the matrix returns to the diagram with that guideline selected.
  await page.locator(`#tm-mx tbody [data-choose="${section}"]`).click();
  assert.equal(await page.locator('#tm-control').inputValue(), section);
  assert.ok(await page.locator('#tm-view-d').isVisible());
  // The design shows the details panel beside the diagram, and as its own tab only on phones.
  assert.equal(await page.locator('#tm-tab-p').isVisible(), phone && !tablet);
  if (phone && !tablet) await page.locator('#tm-tab-p').click();
  assert.ok(await page.locator('#tm-panel').isVisible());
  await geometry(page);
  await page.locator('#tm-panel [data-choose]').first().click();
  assert.ok(await page.locator('#tm-threat').inputValue());
  await page.goBack();
  assert.equal(await page.locator('#tm-control').inputValue(), section);
  await page.goForward();
  assert.ok(await page.locator('#tm-threat').inputValue());
  await page.keyboard.press('Escape');
  assert.equal(await isOpen(), false);
  assert.ok(await focused('#tm-open'));
  await page.goBack();
  assert.ok(await isOpen());
  await page.goForward();
  assert.equal(await isOpen(), false);

  const link = page.locator('.tm-control-link').first();
  await link.click();
  await page.locator('#tm-close').click();
  assert.ok(await link.evaluate(el => el === document.activeElement));
  for (const fragment of ['#threat-control-model', '#' + slug + '/tm-' + fragmentID, '#' + slug + '/tm-t1']) {
    await page.goto(url + fragment);
    assert.ok(await isOpen(), fragment);
    await geometry(page);
  }
  const pack = page.locator('.guide-body details[id^="monitor-"]');
  assert.equal(await pack.count(), 1);
  const packID = await pack.getAttribute('id');
  const backlink = pack.getByRole('link', {name: 'View monitoring in Threat & Control Model', includeHidden: true});
  const modelURL = await backlink.getAttribute('href');
  await page.goto(url + '?view=cheat' + modelURL);
  for (const step of ['open', 'reload']) {
    if (step === 'reload') await page.reload();
    if (phone && !tablet) assert.equal(await page.locator('#tm-tab-p').getAttribute('aria-selected'), 'true');
    assert.ok(await page.getByText('Functional evidence', {exact: true}).isVisible());
    await geometry(page);
  }
  await page.getByRole('link', {name: 'Open monitoring Code Pack'}).click();
  await pack.locator('summary').waitFor({state: 'visible'});
  assert.equal(new URL(page.url()).hash, '#' + packID);
  assert.equal(await pack.evaluate(el => el.open), true);
  await page.reload();
  assert.equal(await pack.evaluate(el => el.open && el.contains(document.activeElement)), true);
  await geometry(page);
  await backlink.click();
  assert.equal(new URL(page.url()).hash, modelURL);
  assert.ok(await page.locator('#tm-panel').isVisible());
  await page.goBack();
  assert.equal(await isOpen(), false);
  await page.goForward();
  assert.ok(await page.locator('#tm-panel').isVisible());
  await page.keyboard.press('Escape');
  assert.equal(new URL(page.url()).hash, '#' + packID);
  assert.ok(await pack.evaluate(el => el.contains(document.activeElement)));

  const foreign = slug === 'claude-tag' ? 'salesforce' : 'claude-tag';
  for (const fragment of ['#' + foreign + '/tm-2-2', '#tm-2-2-extra', '#tm-t999', '#tm-%ZZ', '#' + headings[0][1]]) {
    await page.goto(url + fragment);
    assert.equal(await isOpen(), false, fragment);
    assert.equal(new URL(page.url()).hash, fragment);
  }
  await page.locator('#tm-open').click();
  await page.locator('#tm-close').click();
  assert.equal(new URL(page.url()).hash, '#' + headings[0][1]);
  await page.goto(url + '?view=cheat#threat-control-model');
  await page.keyboard.press('Escape');
  const rows = await page.locator('#cs-tbody .ctrl-link').evaluateAll(links =>
    links.map(link => [link.dataset.ctrlNum + ' ' + link.lastChild.textContent.trim(), link.dataset.ctrlAnchor]));
  // The cheat sheet groups by profile level, while the guide groups by section.
  assert.deepEqual(rows.sort(), headings.sort());
  await geometry(page);
}

(async () => {
  const browser = await engine.launch({executablePath: process.env.TM_BROWSER_PATH || undefined});
  try {
    for (const [width, height] of sizes) {
      const context = await browser.newContext({viewport: {width, height}, isMobile: width < 900, hasTouch: width < 900, serviceWorkers: 'block'});
      await route(context);
      const page = await context.newPage();
      page.setDefaultTimeout(10000);
      page.setDefaultNavigationTimeout(15000);
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      for (const slug of ['claude-tag', 'salesforce', 'aws', 'arcgis-online', '15five', 'aha-roadmaps', 'basecamp', 'trello']) {
        await checkGuide(page, slug);
      }
      const ordinaryGuide = fs.readdirSync(path.join(site, 'guides'), { withFileTypes: true })
        .find(entry => entry.isDirectory() && !fs.existsSync(path.join(__dirname,
          '../docs/_data/threat_control_models', entry.name + '.yml')));
      assert.ok(ordinaryGuide, 'The negative case requires a rendered guide without a model');
      await page.goto(origin + '/guides/' + ordinaryGuide.name + '/#threat-control-model');
      // The preceding cheat-sheet test can leave the full guide collapsed.
      await page.locator('.guide-body h3').first().waitFor({state: 'attached'});
      assert.equal(await page.locator('#tm-dialog, #tm-open, .tm-control-link').count(), 0);
      assert.deepEqual(errors, []);
      console.log(engine.name(), width + '×' + height, 'PASS');
      await context.close();
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
