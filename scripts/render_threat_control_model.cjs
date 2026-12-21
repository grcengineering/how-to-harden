#!/usr/bin/env node
/*
 * Render a guide's Threat & Control Model diagram the way the site draws it, and
 * check the drawing for collisions, without a browser or a Jekyll build.
 *
 *   node scripts/render_threat_control_model.cjs auth0 [out-dir]
 *
 * It builds a standalone page with scripts/threat_control_model_preview.py, runs
 * the site's own docs/assets/js/threat-control-model.js in jsdom (text measured
 * with the site's Archivo font, from the widths in scripts/archivo-metrics.json),
 * and for the whole-model view and each threat:
 *
 *   - writes {out}/{slug}-{view}.png at 1440px and 700px wide (700px is the
 *     narrowest the diagram draws; phones scroll it sideways) and the SVG;
 *   - checks that no label lies on a box or another label, that no drawn flow
 *     runs through a box it does not start or end at, that every attack-path
 *     step has its words on the diagram, and that each ending box is drawn.
 *
 * It prints one line per problem and exits 1 if there are any. Look at the PNGs
 * too: the checks catch collisions, not a confusing layout.
 * Needs: npm ci (dev dependencies jsdom and @resvg/resvg-js), python3 with PyYAML.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const {execFileSync} = require('child_process');
const {JSDOM} = require('jsdom');
const {Resvg} = require('@resvg/resvg-js');

const ROOT = path.resolve(__dirname, '..');
const slug = process.argv[2];
if (!slug || !/^[a-z0-9][a-z0-9-]*$/.test(slug)) {
  console.error('usage: node scripts/render_threat_control_model.cjs <slug> [out-dir]');
  process.exit(2);
}
const out = path.resolve(process.argv[3] || path.join(ROOT, '.tcm-render'));
fs.mkdirSync(out, {recursive: true});
const page = path.join(out, `${slug}.html`);
execFileSync('python3', [path.join(__dirname, 'threat_control_model_preview.py'), ROOT, slug, page], {stdio: 'ignore'});

// Archivo's advance widths, recorded once, so no font has to be decoded here.
const METRICS = JSON.parse(fs.readFileSync(path.join(__dirname, 'archivo-metrics.json'), 'utf8'));
function textWidth(text, font) {
  const m = /(\d+)\s+([\d.]+)px/.exec(font) || [0, '400', '13'];
  const weight = [400, 600, 700].reduce((a, b) => Math.abs(b - m[1]) < Math.abs(a - m[1]) ? b : a);
  const table = METRICS.weights[weight], fallback = table.n;
  return [...String(text)].reduce((sum, ch) => sum + (table[ch] ?? fallback), 0) * Number(m[2]) / METRICS.size;
}

const html = fs.readFileSync(page, 'utf8');
const css = [...html.matchAll(/<style>([\s\S]*?)<\/style>/g)].map(m => m[1]).join('\n');

// Light-theme custom properties, as the modal sets them.
const vars = {};
const at = css.indexOf('--tm-eng:');
for (const m of css.slice(css.lastIndexOf('{', at), css.indexOf('}', at)).matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) vars[m[1]] = m[2].trim();
function rgb(c) {
  c = c.trim();
  if (c[0] === '#') { const h = c.length === 4 ? [...c.slice(1)].map(x => x + x).join('') : c.slice(1); return [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16)); }
  const m = /rgba?\(([^)]+)\)/.exec(c);
  return m ? m[1].split(',').slice(0, 3).map(Number) : [255, 255, 255];
}
const mix = (a, b, p) => '#' + rgb(a).map((v, i) => Math.round(v * p + rgb(b)[i] * (1 - p)).toString(16).padStart(2, '0')).join('');
const resolve = v => {
  for (let i = 0; i < 8 && /var\(/.test(v); i++) v = v.replace(/var\((--[\w-]+)(?:,\s*([^)]+))?\)/g, (_, k, d) => vars[k] ?? d ?? '');
  return v.replace(/color-mix\(in srgb,\s*([^,]+?)\s+(\d+)%,\s*([^)]+?)\)/g, (_, a, p, b) => mix(a, b, +p / 100));
};

// Rules that style the diagram, applied inline because resvg reads no stylesheet.
const rules = [];
const flat = css.replace(/\/\*[\s\S]*?\*\//g, '').replace(/@media[^{]*\{([\s\S]*?\})\s*\}/g, '');
for (const m of flat.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
  const decls = m[2].split(';').map(d => d.trim()).filter(Boolean).map(d => [d.slice(0, d.indexOf(':')).trim(), d.slice(d.indexOf(':') + 1).trim()]);
  for (let sel of m[1].split(',')) {
    sel = sel.trim();
    if (!/\.tm-(z-|f-|n|k-|ap|mk|enf|el|oc|st|arrow)|svg/.test(sel) || /:(hover|focus)/.test(sel) || /^\[data-theme/.test(sel)) continue;
    const spec = (sel.match(/#/g) || []).length * 100 + (sel.match(/[.[:]/g) || []).length * 10 + (sel.match(/(^|[\s>+~])[a-z]/gi) || []).length;
    rules.push({sel, decls, spec, i: rules.length});
  }
}
rules.sort((a, b) => a.spec - b.spec || a.i - b.i);

const dom = new JSDOM(html, {
  url: `https://howtoharden.test/guides/${slug}/`, runScripts: 'dangerously', pretendToBeVisual: true,
  beforeParse(w) {
    w.matchMedia = () => ({matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}});
    w.HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); };
    w.HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); };
    w.HTMLCanvasElement.prototype.getContext = () => {
      let font = '400 13px Archivo';
      return {set font(f) { font = f; }, get font() { return font; }, measureText: s => ({width: textWidth(s, font)})};
    };
    w.CSS = {escape: s => String(s).replace(/[^\w-]/g, ch => '\\' + ch)};
    w.SVGElement.prototype.getComputedTextLength = () => 0;
    w.Element.prototype.scrollIntoView = () => {};
    const gcs = w.getComputedStyle.bind(w);
    w.getComputedStyle = el => { const s = gcs(el), g = s.getPropertyValue.bind(s); s.getPropertyValue = k => k === '--tm-font-ui' ? '"Archivo", sans-serif' : g(k); return s; };
    w.requestAnimationFrame = f => setTimeout(f, 0);
  },
});
const w = dom.window, d = w.document;
const errors = [];
w.addEventListener('error', e => errors.push(String(e.message)));

/* ---------- geometry checks ---------- */
const FONTS = {'tm-f-lbl': '400 10.5px Archivo', 'tm-st-t': '600 10.5px Archivo', 'tm-z-lbl': '600 12px Archivo'};
const num = (el, a) => Number(el.getAttribute(a));
function textBox(el) {
  const cls = Object.keys(FONTS).find(c => el.classList.contains(c));
  const size = parseFloat(FONTS[cls].split(' ')[1]);
  const wd = textWidth(el.textContent, FONTS[cls]), x = num(el, 'x'), y = num(el, 'y');
  const anchor = el.getAttribute('text-anchor') || 'start';
  const x0 = anchor === 'middle' ? x - wd / 2 : anchor === 'end' ? x - wd : x;
  return {x0, y0: y - size * 0.78, x1: x0 + wd, y1: y + size * 0.22, what: `"${el.textContent}"`};
}
const overlap = (a, b, pad = 0) => a.x0 < b.x1 - pad && a.x1 > b.x0 + pad && a.y0 < b.y1 - pad && a.y1 > b.y0 + pad;
const pts = el => el.getAttribute('points').trim().split(/\s+/).map(p => p.split(',').map(Number));
function segHitsBox([p, q], b) {
  const lx = Math.min(p[0], q[0]), hx = Math.max(p[0], q[0]), ly = Math.min(p[1], q[1]), hy = Math.max(p[1], q[1]);
  return lx < b.x1 - 1 && hx > b.x0 + 1 && ly < b.y1 - 1 && hy > b.y0 + 1;
}
function check(svg, view) {
  const problems = [];
  const visible = el => !el.closest('.tm-stepped') || !el.classList.contains('tm-f-lbl');
  const boxes = [...svg.querySelectorAll('.tm-n')].map(g => {
    const r = g.querySelector('.tm-n-box');
    return {id: g.dataset.id, x0: num(r, 'x'), y0: num(r, 'y'), x1: num(r, 'x') + num(r, 'width'), y1: num(r, 'y') + num(r, 'height'), what: g.querySelector('.tm-n-t').textContent.trim()};
  });
  const ends = [...svg.querySelectorAll('.tm-oc-box')].map(r => ({x0: num(r, 'x'), y0: num(r, 'y'), x1: num(r, 'x') + num(r, 'width'), y1: num(r, 'y') + num(r, 'height'), what: 'the ending box'}));
  const labels = [...svg.querySelectorAll('.tm-f-lbl, .tm-st-t, .tm-z-lbl')].filter(visible).map(textBox);
  for (const l of labels) for (const b of [...boxes, ...ends]) if (overlap(l, b, 1)) problems.push(`label ${l.what} lies on box "${b.what}"`);
  for (let i = 0; i < labels.length; i++) for (let j = i + 1; j < labels.length; j++) {
    if (overlap(labels[i], labels[j], 0.5)) problems.push(`labels ${labels[i].what} and ${labels[j].what} overlap`);
  }
  if (view === 'all') {
    for (const g of svg.querySelectorAll('.tm-flow')) {
      const line = pts(g.querySelector('.tm-f-line'));
      const [from, to] = [line[0], line[line.length - 1]];
      for (const b of boxes) {
        const touches = q => q[0] >= b.x0 - 1 && q[0] <= b.x1 + 1 && q[1] >= b.y0 - 1 && q[1] <= b.y1 + 1;
        if (touches(from) || touches(to)) continue;
        for (let k = 1; k < line.length; k++) if (segHitsBox([line[k - 1], line[k]], b)) { problems.push(`flow "${g.dataset.id}" runs through box "${b.what}"`); break; }
      }
    }
  } else {
    const steps = [...svg.querySelectorAll('.tm-st')];
    steps.forEach(s => { if (!s.querySelector('.tm-st-t')) problems.push(`step ${s.querySelector('.tm-st-n').textContent} has no room for its words`); });
    if (steps.length && !ends.length) problems.push('the attack path has no ending box (outcome with a cell)');
    if (!steps.length) problems.push('the attack path has no numbered steps (steps)');
  }
  return [...new Set(problems)];
}

/* ---------- render ---------- */
function rasterise(svg, name) {
  for (const el of [svg, ...svg.querySelectorAll('*')]) {
    const style = {};
    for (const r of rules) { let ok = false; try { ok = el.matches(r.sel); } catch (e) { /* selector jsdom cannot match */ } if (ok) for (const [p, v] of r.decls) style[p] = resolve(v); }
    if (!Object.keys(style).length) continue;
    if (style['font-family']) style['font-family'] = /mono/i.test(style['font-family']) ? 'DejaVu Sans Mono, Menlo, monospace' : 'Archivo, Inter, Helvetica, Arial, sans-serif';
    for (const p of ['transition', 'cursor', 'pointer-events', 'animation']) delete style[p];
    el.setAttribute('style', Object.entries(style).map(([p, v]) => `${p}:${v}`).join(';'));
  }
  const vb = svg.getAttribute('viewBox').split(' ').map(Number);
  svg.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  const text = svg.outerHTML.replace('>', `><rect x="0" y="0" width="${vb[2]}" height="${vb[3]}" fill="${vars['--tm-surface-sunken']}"/>`);
  fs.writeFileSync(path.join(out, `${name}.svg`), text);
  for (const width of [1440, 700]) {
    const png = new Resvg(text, {fitTo: {mode: 'width', value: width}, font: {loadSystemFonts: true, defaultFontFamily: 'Inter'}}).render().asPng();
    fs.writeFileSync(path.join(out, `${name}-${width}.png`), png);
  }
}

setTimeout(() => {
  if (!d.getElementById('tm-dialog').hasAttribute('open')) d.getElementById('tm-open').click();
  const views = ['all', ...[...d.querySelectorAll('#tm-threat option')].map(o => o.value).filter(Boolean)];
  let failed = 0;
  const next = k => {
    if (k === views.length) {
      if (errors.length) { console.log(`${slug}: script errors: ${errors.join('; ')}`); failed++; }
      console.log(`${slug}: ${failed ? 'problems found' : 'no collisions found'}; renders in ${path.relative(process.cwd(), out) || '.'}`);
      process.exit(failed ? 1 : 0);
    }
    const view = views[k];
    if (view === 'all') d.getElementById('tm-all').click();
    else { const t = d.getElementById('tm-threat'); t.value = view; t.dispatchEvent(new w.Event('change', {bubbles: true})); }
    setTimeout(() => {
      const live = d.getElementById('tm-graph');
      const problems = check(live, view);
      problems.forEach(p => console.log(`${slug} ${view}: ${p}`));
      failed += problems.length;
      rasterise(live.cloneNode(true), `${slug}-${view}`);
      next(k + 1);
    }, 50);
  };
  next(0);
}, 400);
