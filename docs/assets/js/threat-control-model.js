/* Threat & Control Model: the modal behind the guide header button.
   Draws the diagram, details panel and coverage matrix from the model JSON on
   #tm-dialog, and adds a "View in Threat & Control Model" row under each
   covered guideline. Deep links: #threat-control-model,
   #{slug}/threat-control-model, #{slug}/tm-1-2, #{slug}/tm-t3 and
   #{slug}/tm-1-2/{monitoring technique}. */
(() => {
  'use strict';
  const dialog = document.getElementById('tm-dialog');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  const raw = JSON.parse(dialog.dataset.model);
  const taxonomy = JSON.parse(dialog.dataset.taxonomy || '{}');
  const slug = dialog.dataset.guide;
  const vendor = dialog.dataset.name || '';
  const openButton = document.getElementById('tm-open');
  const $ = selector => dialog.querySelector(selector);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const VERBS = ['blocks', 'limits', 'detects'];
  const VLABEL = {blocks: 'Blocks', limits: 'Limits', detects: 'Detects'};
  const KIND_LABEL = {actor: 'Actor', identity: 'Identity', entry: 'Entry point', boundary: 'Boundary', service: 'Service', asset: 'Data asset'};
  const ZONE_CLASS = {external: 'tm-z-int', tenant: 'tm-z-org', vendor: 'tm-z-ven', boundary: 'tm-z-enc', operations: 'tm-z-ops'};
  const CATALOG = {attack: 'MITRE ATT&CK', atlas: 'MITRE ATLAS', d3fend: 'MITRE D3FEND'};
  const ICON_DIAG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="7" height="6" rx="1.5"/><rect x="15" y="3" width="7" height="6" rx="1.5"/><rect x="8.5" y="15" width="7" height="6" rx="1.5"/><path d="M5.5 9v3h13V9M12 12v3"/></svg>';
  const XL = '<svg class="tm-xl" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7M8 7h9v9"/></svg>';
  const SHIELD = '<path d="M0 -6 -5 -4.2v3.6C-5 2.6-2.8 4.9 0 5.8 2.8 4.9 5 2.6 5-.6v-3.6Z"/>';
  const human = id => String(id).replace(/[-_]+/g, ' ');
  const mq = matchMedia('(max-width: 860px)');
  const tq = matchMedia('(min-width: 600px) and (max-width: 860px)');
  const RM = matchMedia('(prefers-reduced-motion: reduce)');

  /* ---------- model ---------- */
  const NODES = Object.entries(raw.nodes).map(([id, n]) => ({
    id, label: n.label, kind: n.kind, zone: n.zone, sub: n.sub || KIND_LABEL[n.kind] || '', col: n.col, row: n.row,
  }));
  const NODE = id => NODES.find(n => n.id === id);
  const EDGES = Object.entries(raw.edges).map(([id, e]) => Array.isArray(e)
    ? {id, from: e[0], to: e[1], label: e[2] || human(id), drawn: true}
    : {id, from: e.from, to: e.to, label: e.label || human(id), drawn: e.drawn !== false, pts: e.points, lab: e.label_at});
  const EDGE = id => EDGES.find(e => e.id === id);
  const FLOWS = EDGES.filter(e => e.drawn);
  const THREATS = Object.entries(raw.threats).map(([id, t]) => {
    const hops = (t.path || []).map(EDGE).filter(Boolean);
    const m = /^t(\d+)$/i.exec(id);
    return {
      id, n: m ? 'T' + m[1] : id.toUpperCase(), title: t.title, desc: t.description || t.impact || '',
      target: t.target, hops, path: hops.length ? [hops[0].from, ...hops.map(e => e.to)] : [],
      marker: t.marker || t.target, mappings: t.mappings || [],
    };
  });
  const TH = id => THREATS.find(t => t.id === id);
  const startsPath = new Set(THREATS.map(t => t.path[0]).filter(Boolean));

  // Guideline headings on the page: the first word of a covered h3 is its control id.
  const headings = new Map();
  for (const heading of document.querySelectorAll('.guide-body h3')) {
    const id = heading.textContent.trim().split(/\s+/)[0];
    if (raw.controls[id] && !headings.has(id)) headings.set(id, heading);
  }
  function levelOf(heading) {
    for (let el = heading?.nextElementSibling; el && !/^H[1-3]$/.test(el.tagName); el = el.nextElementSibling) {
      const m = /Profile Level:\s*L([1-3])/.exec(el.textContent);
      if (m) return 'L' + m[1];
    }
    return '';
  }
  const num = s => s.split('.').map(Number);
  const CONTROLS = Object.keys(raw.controls).sort((a, b) => {
    const x = num(a), y = num(b);
    return x[0] - y[0] || (x[1] || 0) - (y[1] || 0);
  }).map(s => {
    const c = raw.controls[s], heading = headings.get(s);
    const title = heading ? heading.textContent.trim().replace(/^\S+\s+/, '').replace(/\s*[#¶]\s*$/, '') : 'Guideline ' + s;
    const notes = c.coverage_notes || {};
    return {
      s, heading, title, lvl: levelOf(heading), at: c.at || [], basis: c.basis || '', d3fend: c.d3fend || [], monitoring: c.monitoring || {},
      cov: Object.entries(c.coverage || {}).map(([t, v]) => ({t, v, h: notes[t] || ''})).filter(x => TH(x.t)),
    };
  });
  const CTRL = s => CONTROLS.find(c => c.s === s);
  const coverageOf = tid => {
    const out = {blocks: [], limits: [], detects: []};
    CONTROLS.forEach(c => c.cov.forEach(x => { if (x.t === tid) out[x.v].push({c, h: x.h}); }));
    return out;
  };

  /* ---------- layout ---------- */
  let COL, ROW, NH, VB;
  const ZONES = raw.zones || [];
  if (raw.layout) {
    const L = raw.layout;
    COL = L.columns.map(([x, w]) => ({x, w}));
    ROW = L.rows.slice();
    NH = L.node_height || 50;
    const right = Math.max(...COL.map(c => c.x + c.w));
    VB = L.size || [right + 24, Math.max(...ROW) + NH + 66];
  } else autoLayout();

  // Grid placement for models without a hand layout: one or more columns per
  // zone, six rows at most, each node nearest the mean row of its placed neighbours.
  function autoLayout() {
    const W = 160, GAP_IN = 52, GAP_OUT = 64, STEP = 88, Y0 = 64;
    NH = 50;
    const byZone = ZONES.map(z => NODES.filter(n => n.zone === z));
    const ROWS = Math.max(1, Math.min(6, Math.max(...byZone.map(z => z.length))));
    COL = []; ROW = Array.from({length: ROWS}, (_, i) => Y0 + i * STEP);
    const neighbours = id => EDGES.flatMap(e => e.from === id ? [e.to] : e.to === id ? [e.from] : []);
    let x = 36;
    byZone.forEach((nodes, zi) => {
      const ncols = Math.max(1, Math.ceil(nodes.length / ROWS));
      const first = COL.length;
      for (let i = 0; i < ncols; i++) { COL.push({x, w: W}); x += W + (i < ncols - 1 ? GAP_IN : GAP_OUT); }
      const taken = new Set();
      const bary = n => {
        const rows = neighbours(n.id).map(NODE).filter(m => m && m.row !== undefined && m.zone !== n.zone).map(m => m.row);
        return rows.length ? rows.reduce((a, b) => a + b, 0) / rows.length : Infinity;
      };
      const order = zi === 0 ? nodes.slice() : nodes.map((n, i) => ({n, i, b: bary(n)})).sort((a, b) => (a.b - b.b) || (a.i - b.i)).map(o => o.n);
      let next = 0;
      order.forEach(n => {
        const want = zi === 0 ? null : bary(n);
        let best = null, bestScore = Infinity;
        for (let c = 0; c < ncols; c++) for (let r = 0; r < ROWS; r++) {
          const key = c + ':' + r;
          if (taken.has(key)) continue;
          const score = want === null || want === Infinity ? (c * ROWS + r >= next ? c * ROWS + r : 1e6 + c * ROWS + r) : Math.abs(r - want) * 10 + c;
          if (score < bestScore) { bestScore = score; best = [c, r]; }
        }
        taken.add(best[0] + ':' + best[1]);
        if (want === null || want === Infinity) next = best[0] * ROWS + best[1] + 1;
        n.col = first + best[0]; n.row = best[1];
      });
    });
    VB = [x - GAP_OUT + 36, ROW[ROW.length - 1] + NH + 66];
  }

  const ZSTYLE = raw.zone_styles || {};
  const MID = ['tm-z-enc', 'tm-z-ven', 'tm-z-ops'];
  const ZRECTS = ZONES.map((z, i) => {
    const cls = ZONE_CLASS[ZSTYLE[z]] || (i === 0 ? 'tm-z-int' : i === ZONES.length - 1 ? 'tm-z-org' : MID[(i - 1) % MID.length]);
    const cols = [...new Set(NODES.filter(n => n.zone === z).map(n => n.col))].map(c => COL[c]).filter(Boolean);
    if (!cols.length) return null;
    const lo = Math.min(...cols.map(c => c.x)), hi = Math.max(...cols.map(c => c.x + c.w));
    const pad = Math.max(8, Math.min(16, VB[0] - 12 - hi, lo - 8));
    const x = lo - pad;
    return {id: 'z' + i, label: z, cls, x, y: 20, w: hi - lo + 2 * pad, h: VB[1] - 40, lx: x + (pad >= 16 ? 12 : 10), ly: 40};
  }).filter(Boolean);
  dialog.style.setProperty('--tm-aspect', String(VB[1] / VB[0]));

  /* ---------- routing ---------- */
  const box = id => { const n = NODE(id), c = COL[n.col]; return {x: c.x, y: ROW[n.row], w: c.w, h: NH}; };
  const COLLIDE = (p, q, skip) => {
    const lx = Math.min(p[0], q[0]), hx = Math.max(p[0], q[0]), ly = Math.min(p[1], q[1]), hy = Math.max(p[1], q[1]);
    return NODES.some(n => {
      if (skip.includes(n.id)) return false;
      const b = box(n.id);
      return lx < b.x + b.w + 4 && hx > b.x - 4 && ly < b.y + b.h + 4 && hy > b.y - 4;
    });
  };
  const clear = (pts, skip) => pts.every((q, i) => i === 0 || !COLLIDE(pts[i - 1], q, skip));
  // Right angles only, never through another box: straight, elbow, then gutter dog-legs.
  function hop(aId, bId) {
    const A = NODE(aId), B = NODE(bId), a = box(aId), b = box(bId);
    const acx = a.x + a.w / 2, acy = a.y + a.h / 2, bcx = b.x + b.w / 2, bcy = b.y + b.h / 2, rt = bcx > acx, dn = bcy > acy, c = [];
    if (A.col === B.col) c.push([[acx, dn ? a.y + a.h : a.y], [acx, dn ? b.y : b.y + b.h]]);
    else if (A.row === B.row) c.push([[rt ? a.x + a.w : a.x, acy], [rt ? b.x : b.x + b.w, acy]]);
    else {
      c.push([[rt ? a.x + a.w : a.x, acy], [bcx, acy], [bcx, dn ? b.y : b.y + b.h]]);
      c.push([[acx, dn ? a.y + a.h : a.y], [acx, bcy], [rt ? b.x : b.x + b.w, bcy]]);
    }
    const nc = COL[A.col + (rt ? 1 : -1)];
    if (A.col !== B.col && nc) {
      const gx = rt ? (a.x + a.w + nc.x) / 2 : (nc.x + nc.w + a.x) / 2;
      c.push([[rt ? a.x + a.w : a.x, acy], [gx, acy], [gx, bcy], [rt ? b.x : b.x + b.w, bcy]]);
    }
    const nr = ROW[A.row + (dn ? 1 : -1)];
    if (A.row !== B.row && nr !== undefined) {
      const gy = dn ? (a.y + a.h + nr) / 2 : (nr + NH + a.y) / 2;
      c.push([[acx, dn ? a.y + a.h : a.y], [acx, gy], [bcx, gy], [bcx, dn ? b.y : b.y + b.h]]);
    }
    if (A.col === B.col) {
      const R = COL[A.col + 1], L = COL[A.col - 1];
      if (R) { const gx = (a.x + a.w + R.x) / 2; c.push([[a.x + a.w, acy], [gx, acy], [gx, bcy], [b.x + b.w, bcy]]); }
      { const gx = L ? (L.x + L.w + a.x) / 2 : a.x - 12; c.push([[a.x, acy], [gx, acy], [gx, bcy], [b.x, bcy]]); }
    }
    if (A.row === B.row) {
      const D = ROW[A.row + 1], U = ROW[A.row - 1];
      if (D !== undefined) { const gy = (a.y + a.h + D) / 2; c.push([[acx, a.y + a.h], [acx, gy], [bcx, gy], [bcx, b.y + b.h]]); }
      if (U !== undefined) { const gy = (U + NH + a.y) / 2; c.push([[acx, a.y], [acx, gy], [bcx, gy], [bcx, b.y]]); }
    }
    return c.find(pts => clear(pts, [aId, bId])) || gutterRoute(aId, bId);
  }
  // Last resort: out to the gutter beside the first box, along the row gap above
  // the target's row, down the gutter beside the target, then in. Gutters hold no boxes.
  function gutterRoute(aId, bId) {
    const A = NODE(aId), B = NODE(bId), a = box(aId), b = box(bId), acy = a.y + a.h / 2, bcy = b.y + b.h / 2;
    const rt = B.col > A.col || (B.col === A.col);
    const gapOf = (col, right) => {
      const c = COL[col], n = COL[col + (right ? 1 : -1)];
      return right ? (n ? (c.x + c.w + n.x) / 2 : c.x + c.w + 12) : (n ? (n.x + n.w + c.x) / 2 : c.x - 12);
    };
    const gx1 = gapOf(A.col, rt), gx2 = gapOf(B.col, !rt || B.col === A.col ? rt : false);
    const gy = ROW[B.row] - (B.row > 0 ? (ROW[B.row] - ROW[B.row - 1] - NH) / 2 : 12);
    const into = gx2 > b.x ? b.x + b.w : b.x;
    return [[rt ? a.x + a.w : a.x, acy], [gx1, acy], [gx1, gy], [gx2, gy], [gx2, bcy], [into, bcy]];
  }
  function autoLab(pts) {
    let k = 1, L = -1;
    for (let i = 1; i < pts.length; i++) {
      const l = Math.abs(pts[i][0] - pts[i - 1][0]) + Math.abs(pts[i][1] - pts[i - 1][1]);
      if (l > L) { L = l; k = i; }
    }
    const p = pts[k - 1], q = pts[k];
    return p[1] === q[1] ? [(p[0] + q[0]) / 2, p[1] - 7, 'middle'] : [p[0] + 6, (p[1] + q[1]) / 2 + 4, 'start'];
  }
  function route(f) {
    if (f.pts) return {pts: f.pts, lab: f.lab || autoLab(f.pts)};
    const A = NODE(f.from), B = NODE(f.to), a = box(f.from), b = box(f.to);
    if (A.row === B.row) {
      const y = a.y + a.h / 2, rt = b.x > a.x, pts = [[rt ? a.x + a.w : a.x, y], [rt ? b.x : b.x + b.w, y]];
      if (clear(pts, [f.from, f.to])) return {pts, lab: f.lab || [(pts[0][0] + pts[1][0]) / 2, y - 7, 'middle']};
    }
    const pts = hop(f.from, f.to);
    return {pts, lab: f.lab || autoLab(pts)};
  }
  const ROUTES = new Map(FLOWS.map(f => [f.id, route(f)]));
  const AP = {};
  THREATS.forEach(t => {
    AP[t.id] = t.hops.map(e => {
      if (e.pts) return e.pts;
      if (e.drawn) return ROUTES.get(e.id).pts;
      const back = EDGES.find(x => x.pts && x.from === e.to && x.to === e.from);
      if (back) return back.pts.slice().reverse();
      return hop(e.from, e.to);
    });
  });
  const linking = (a, b) => FLOWS.filter(f => (f.from === a && f.to === b) || (f.from === b && f.to === a)).map(f => f.id);
  const pl = pts => pts.map(q => q.join(',')).join(' ');
  const apSvg = tid => {
    const hs = AP[tid] || [];
    if (!hs.length) return '';
    return hs.map(h => `<polyline class="tm-ap-halo" points="${pl(h)}"/>`).join('') +
      hs.map(h => `<polyline class="tm-ap-line" points="${pl(h)}" marker-end="url(#tm-aph)"/>`).join('') +
      `<circle class="tm-ap-start" cx="${hs[0][0][0]}" cy="${hs[0][0][1]}" r="4.5"/>`;
  };

  /* ---------- diagram ---------- */
  const nodeClass = n => n.kind === 'actor' ? (startsPath.has(n.id) ? 'tm-k-threat' : 'tm-k-actor')
    : n.kind === 'entry' || n.kind === 'boundary' ? 'tm-k-entry' : n.kind === 'asset' ? 'tm-k-asset' : 'tm-k-comp';
  const svg = $('#tm-graph');
  function buildSvg() {
    svg.setAttribute('viewBox', `0 0 ${VB[0]} ${VB[1]}`);
    const desc = `${THREATS.length} threats drawn over ${NODES.length} parts in ${ZONES.length} zones. Each numbered marker is a threat; select one to see its attack path and the guidelines that cover it.`;
    let s = `<title id="tm-graph-title">${esc(vendor)} Threat &amp; Control Model diagram</title><desc id="tm-graph-desc">${esc(desc)}</desc>
    <defs><marker id="tm-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="tm-arrowhead" d="M0 0 10 5 0 10z"/></marker><marker id="tm-aph" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path class="tm-ap-head" d="M0 0 10 5 0 10z"/></marker></defs>`;
    ZRECTS.forEach(z => { s += `<g class="tm-el tm-zone" data-id="${z.id}"><rect class="tm-z-rect ${z.cls}" x="${z.x}" y="${z.y}" width="${z.w}" height="${z.h}" rx="12"/><text class="tm-z-lbl" x="${z.lx}" y="${z.ly}">${esc(z.label)}</text></g>`; });
    FLOWS.forEach(f => {
      const r = ROUTES.get(f.id);
      s += `<g class="tm-el tm-flow" data-id="${esc(f.id)}"><polyline class="tm-f-line" points="${pl(r.pts)}" marker-end="url(#tm-ah)"/><text class="tm-f-lbl" x="${r.lab[0]}" y="${r.lab[1]}" text-anchor="${r.lab[2]}">${esc(f.label)}</text></g>`;
    });
    NODES.forEach(n => {
      const b = box(n.id), rx = n.kind === 'actor' ? 25 : 7, tx = b.x + (rx > 10 ? 18 : 12);
      s += `<g class="tm-el tm-n ${nodeClass(n)}" data-id="${esc(n.id)}"><rect class="tm-n-box" x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="${rx}"/><text class="tm-n-t" x="${tx}" y="${b.y + 21}">${esc(n.label)}</text><text class="tm-n-s" x="${tx}" y="${b.y + 37}">${esc(n.sub)}</text><g class="tm-enf" transform="translate(${b.x + 2},${b.y + 2})"><circle r="9.5"/>${SHIELD}</g></g>`;
    });
    s += '<g id="tm-ap-layer" aria-hidden="true"></g>';
    const slots = {};
    THREATS.forEach(t => {
      const node = NODE(t.marker) ? t.marker : t.target, b = box(node);
      const slot = slots[node] = (slots[node] ?? -1) + 1;
      const perRow = Math.max(1, Math.floor((b.w - 16) / 26));
      const x = b.x + b.w - 8 - (slot % perRow) * 26, y = b.y + Math.floor(slot / perRow) * b.h;
      s += `<g class="tm-el tm-mk" data-t="${esc(t.id)}" tabindex="0" role="button" aria-label="${esc(t.n + ': ' + t.title)}. Show which guidelines cover it." transform="translate(${x},${y})"><circle r="11.5"/><text text-anchor="middle" y="3.4">${esc(t.n)}</text></g>`;
    });
    svg.innerHTML = s;
  }
  // Long names shrink to their box rather than spilling over its edge.
  function fitLabels() {
    for (const t of svg.querySelectorAll('.tm-n-t, .tm-n-s')) {
      const g = t.closest('.tm-n'), b = box(g.dataset.id), max = b.w - (Number(t.getAttribute('x')) - b.x) - 10;
      t.removeAttribute('textLength'); t.removeAttribute('lengthAdjust');
      let len = 0;
      try { len = t.getComputedTextLength(); } catch { len = 0; }
      if (len > max) { t.setAttribute('textLength', String(max)); t.setAttribute('lengthAdjust', 'spacingAndGlyphs'); }
    }
  }
  buildSvg();

  /* ---------- state + rendering ---------- */
  let selection = '';
  let mview = 'd', lastStage = 'd';
  let opener = openButton, returnHash = '';
  const modeOf = id => !id ? 'all' : CTRL(id) ? 'ctrl' : TH(id) ? 'threat' : 'all';
  const sel = $('#tm-control'), thSel = $('#tm-threat');
  CONTROLS.forEach(c => sel.add(new Option(c.s + ' ' + c.title, c.s)));
  THREATS.forEach(t => thSel.add(new Option(t.n + ' ' + t.title, t.id)));

  function paint() {
    const mode = modeOf(selection);
    const els = svg.querySelectorAll('.tm-el');
    els.forEach(e => e.classList.remove('tm-on'));
    svg.querySelectorAll('.tm-n').forEach(e => e.classList.remove('tm-enforced'));
    svg.querySelectorAll('.tm-mk').forEach(e => e.classList.remove('tm-v-blocks', 'tm-v-limits', 'tm-v-detects', 'tm-sel'));
    const on = new Set(ZRECTS.map(z => z.id));
    const enforce = id => { on.add(id); svg.querySelector(`.tm-n[data-id="${CSS.escape(id)}"]`)?.classList.add('tm-enforced'); };
    const mark = id => svg.querySelector(`.tm-mk[data-t="${CSS.escape(id)}"]`);
    if (mode === 'ctrl') {
      const c = CTRL(selection);
      svg.classList.add('tm-focus');
      c.at.forEach(enforce);
      c.cov.forEach(x => { const t = TH(x.t); on.add(t.target); on.add(t.marker); mark(x.t)?.classList.add('tm-v-' + x.v, 'tm-on'); });
    } else if (mode === 'threat') {
      const t = TH(selection);
      svg.classList.add('tm-focus');
      on.add(t.target); on.add(t.marker);
      t.path.forEach(id => on.add(id));
      t.hops.forEach(e => linking(e.from, e.to).forEach(id => on.add(id)));
      CONTROLS.forEach(c => { if (c.cov.some(x => x.t === t.id)) c.at.forEach(enforce); });
      mark(t.id)?.classList.add('tm-sel', 'tm-on');
    } else svg.classList.remove('tm-focus');
    els.forEach(e => { if (on.has(e.dataset.id)) e.classList.add('tm-on'); });
    $('#tm-ap-layer').innerHTML = mode === 'threat' ? apSvg(selection) : '';
    sel.value = mode === 'ctrl' ? selection : '';
    thSel.value = mode === 'threat' ? selection : '';
    sel.classList.toggle('tm-has', mode === 'ctrl');
    thSel.classList.toggle('tm-has', mode === 'threat');
    $('#tm-all').setAttribute('aria-pressed', String(mode === 'all'));
    const i = mode === 'ctrl' ? CONTROLS.findIndex(c => c.s === selection) : -1;
    const j = mode === 'threat' ? THREATS.findIndex(t => t.id === selection) : -1;
    const btn = (picker, step) => $(`[data-picker="${picker}"][data-step="${step}"]`);
    btn('control', -1).disabled = i === 0; btn('control', 1).disabled = i === CONTROLS.length - 1;
    btn('threat', -1).disabled = j === 0; btn('threat', 1).disabled = j === THREATS.length - 1;
    renderPanel(); renderMatrix(); focusView();
  }

  const dots = o => VERBS.filter(v => o[v]).map(v => `<span class="tm-cov"><i class="tm-dot tm-d-${v}"></i>${VLABEL[v]} ${o[v]}</span>`).join('');
  const covItem = (tid, label, title, v, h, choose, small = false) =>
    `<li><button type="button" class="tm-cov-item tm-v-${v}" data-choose="${esc(choose)}"><span class="tm-tid${small ? ' tm-tid-c' : ''}">${esc(label)}</span><b>${esc(title)}</b>${h ? `<small>${esc(h)}</small>` : ''}</button></li>`;
  const tech = id => taxonomy[id] || {};
  function fwThreat(t) {
    let h = '<div class="tm-fw"><p class="tm-p-h">Classification</p>';
    ['attack', 'atlas'].forEach(cat => {
      const ids = t.mappings.filter(id => (tech(id).catalog || (id.startsWith('AML.') ? 'atlas' : 'attack')) === cat);
      if (!ids.length) return;
      h += `<section class="tm-fw-s"><h4>${CATALOG[cat]}</h4><ul class="tm-fw-l">${ids.map(id => {
        const x = tech(id);
        const idHtml = x.url ? `<a class="tm-fw-id" href="${esc(x.url)}" target="_blank" rel="noopener">${esc(id)}${XL}</a>` : `<span class="tm-fw-id">${esc(id)}</span>`;
        return `<li class="tm-fw-row">${idHtml}<span class="tm-fw-n">${esc(x.name || id)}${x.status && x.status !== 'active' ? `<small>${esc(x.status)}</small>` : ''}</span></li>`;
      }).join('')}</ul></section>`;
    });
    if (!t.mappings.length) h += '<p class="tm-fw-na">No ATT&amp;CK or ATLAS technique is mapped to this threat yet. Unreviewed candidates are left out rather than guessed.</p>';
    return h + '</div>';
  }
  function fwControl(c) {
    let h = '<div class="tm-fw"><p class="tm-p-h">MITRE D3FEND countermeasures</p>';
    if (!c.d3fend.length) return h + '<p class="tm-fw-na">None mapped. No D3FEND technique was confirmed as a fit for this guideline.</p></div>';
    return h + `<section class="tm-fw-s"><ul class="tm-fw-l">${c.d3fend.map(id => {
      const x = tech(id);
      const idHtml = x.url ? `<a class="tm-fw-id" href="${esc(x.url)}" target="_blank" rel="noopener">${esc(id)}${XL}</a>` : `<span class="tm-fw-id">${esc(id)}</span>`;
      return `<li class="tm-fw-row">${idHtml}<span class="tm-fw-n">${esc(x.name || id)}<small>Countermeasure</small></span></li>`;
    }).join('')}</ul></section></div>`;
  }
  function monitoringHtml(c) {
    const m = c.monitoring;
    if (!m || !Object.keys(m).length) return '';
    const pack = m.status === 'pack' && m.technique;
    let h = `<div class="tm-fw" id="tm-monitoring"><p class="tm-p-h">Continuous monitoring<span class="tm-mon-state ${pack ? 'tm-mon-pack' : 'tm-mon-gap'}">${pack ? 'Code Pack' : 'Gap'}</span></p><dl class="tm-fw-p">`;
    [['configuration', 'Configuration evidence'], ['functional', 'Functional evidence'], ['trigger', 'When to review'], ['failure', 'Failure'], ['unknown', 'Unknown']]
      .forEach(([k, label]) => { if (m[k]) h += `<dt>${label}</dt><dd>${esc(m[k])}</dd>`; });
    h += '</dl>';
    if (m.source) h += `<p class="tm-muted"><a href="${esc(m.source)}" target="_blank" rel="noopener">Vendor documentation${XL}</a></p>`;
    h += pack
      ? `<div class="tm-p-actions"><a class="tm-p-btn" href="#${esc(m.technique)}" data-pack="${esc(m.technique)}">Open monitoring Code Pack</a></div>`
      : '<p class="tm-gap-note">Monitoring gap · No fixture-checked Code Pack for this control.</p>';
    return h + '</div>';
  }
  const panel = $('#tm-panel');
  function renderPanel() {
    const mode = modeOf(selection);
    let h = '';
    if (mode === 'ctrl') {
      const c = CTRL(selection), i = CONTROLS.indexOf(c);
      h = `<div class="tm-sub">${c.lvl ? `<span class="tm-lvl tm-lvl-${c.lvl}">${c.lvl}</span>` : ''}<span>Guideline ${esc(c.s)}, ${i + 1} of ${CONTROLS.length}</span></div><h3>${esc(c.title)}</h3>
      <p class="tm-p-h">Configured at</p><div class="tm-pills">${c.at.map(id => `<span class="tm-pill">${esc(NODE(id)?.label || id)}</span>`).join('')}</div>`;
      VERBS.forEach(v => {
        const xs = c.cov.filter(x => x.v === v);
        if (xs.length) h += `<p class="tm-p-h">${VLABEL[v]}</p><ul class="tm-cov-list">${xs.map(x => { const t = TH(x.t); return covItem(t.id, t.n, t.title, v, x.h, t.id); }).join('')}</ul>`;
      });
      if (c.basis) h += `<p class="tm-p-h">Why</p><p>${esc(c.basis)}</p>`;
      h += fwControl(c) + monitoringHtml(c);
      const missed = THREATS.length - new Set(c.cov.map(x => x.t)).size;
      h += `<p class="tm-p-h">Not touched by this guideline</p><p class="tm-muted">${missed} of ${THREATS.length} threats, dimmed in the diagram. Select a marker to see what covers it.</p>`;
      if (c.heading) h += `<div class="tm-p-actions"><button type="button" class="tm-p-btn tm-primary" data-guide-control="${esc(c.s)}">Read guideline ${esc(c.s)}</button></div>`;
    } else if (mode === 'threat') {
      const t = TH(selection), cv = coverageOf(t.id), i = THREATS.indexOf(t);
      h = `<div class="tm-sub"><span class="tm-tid tm-tid-s">${esc(t.n)}</span><span>Threat ${i + 1} of ${THREATS.length}</span></div><h3>${esc(t.title)}</h3><p>${esc(t.desc)}</p>
      <p class="tm-p-h">Attack path</p><ol class="tm-ap-txt">${t.path.map(id => `<li><span>${esc(NODE(id)?.label || id)}</span></li>`).join('')}</ol>`;
      if (!cv.blocks.length) {
        const parts = [cv.limits.length ? 'limited' : '', cv.detects.length ? 'detected' : ''].filter(Boolean);
        h += `<p class="tm-gap-note">${parts.length ? `No guideline in this guide blocks this outright. It is only ${parts.join(' and ')}.` : 'No guideline in this guide covers this threat.'}</p>`;
      }
      VERBS.forEach(v => {
        if (cv[v].length) h += `<p class="tm-p-h">${VLABEL[v]} it</p><ul class="tm-cov-list">${cv[v].map(({c, h: why}) => covItem(c.s, c.s, c.title, v, why, c.s, true)).join('')}</ul>`;
      });
      h += fwThreat(t);
      h += '<div class="tm-p-actions"><button type="button" class="tm-p-btn" data-choose="">Back to whole model</button></div>';
    } else {
      h = `<h3>Whole model</h3>${raw.scope ? `<p class="tm-only-sm tm-muted">${esc(raw.scope)}</p>` : ''}<p>${THREATS.length} threats across ${NODES.length} parts of ${esc(vendor)}, covered by ${CONTROLS.length} guidelines. Select a threat to see its attack path and what covers it, or use Choose a control and Choose a threat.</p><ul class="tm-cov-list">` +
        THREATS.map(t => {
          const cv = coverageOf(t.id), o = {};
          VERBS.forEach(v => { o[v] = cv[v].length; });
          return `<li><button type="button" class="tm-cov-item" data-choose="${esc(t.id)}"><span class="tm-tid">${esc(t.n)}</span><b>${esc(t.title)}</b><small class="tm-cov-sum">${dots(o)}${cv.blocks.length ? '' : '<span class="tm-nogap">No blocking guideline</span>'}</small></button></li>`;
        }).join('') + '</ul>';
    }
    panel.innerHTML = h;
    if (mode === 'all') { const notes = $('#tm-notes'); if (notes) panel.append(notes.content.cloneNode(true)); }
    panel.scrollTop = 0;
    renderPeek();
  }
  function renderPeek() {
    const mode = modeOf(selection);
    let t, s;
    if (mode === 'ctrl') {
      const c = CTRL(selection), o = {};
      c.cov.forEach(x => { o[x.v] = (o[x.v] || 0) + 1; });
      t = `${esc(c.s)} ${esc(c.title)}`;
      s = dots(o) + `<span>Set in ${c.at.map(id => esc(NODE(id)?.label || id)).join(', ')}</span>`;
    } else if (mode === 'threat') {
      const x = TH(selection), cv = coverageOf(x.id), o = {};
      VERBS.forEach(v => { o[v] = cv[v].length; });
      t = `${esc(x.n)} ${esc(x.title)}`;
      s = dots(o) + (cv.blocks.length ? '' : '<span class="tm-nogap">No blocking guideline</span>');
    } else {
      t = 'Whole model';
      s = `<span>${THREATS.length} threats. Tap a marker, or choose a control or threat below.</span>`;
    }
    $('#tm-peek').innerHTML = `<div class="tm-pk-t"><b>${t}</b><small>${s}</small></div><button type="button" class="tm-p-btn" data-show-p>Details</button>`;
  }
  function renderMatrix() {
    const mode = modeOf(selection);
    let h = `<table class="tm-mx"><caption class="tm-sr">Which guidelines block, limit or detect each threat</caption><thead><tr><th scope="col">Guideline</th>${THREATS.map(t => `<th scope="col" class="${mode === 'threat' && selection === t.id ? 'tm-hl' : ''}" title="${esc(t.title)}"><button type="button" data-choose="${esc(t.id)}">${esc(t.n)}<span class="tm-sr"> ${esc(t.title)}</span></button></th>`).join('')}</tr></thead><tbody>`;
    CONTROLS.forEach(c => {
      const rh = mode === 'ctrl' && selection === c.s;
      h += `<tr><th scope="row" class="${rh ? 'tm-hl' : ''}"><button type="button" data-choose="${esc(c.s)}" data-tab-d><span class="tm-n">${esc(c.s)}</span><span>${esc(c.title)}</span></button></th>${THREATS.map(t => {
        const x = c.cov.find(y => y.t === t.id);
        return `<td class="${rh || (mode === 'threat' && selection === t.id) ? 'tm-hl' : ''}">${x ? `<span class="tm-cell tm-cell-${x.v}" title="${VLABEL[x.v]}" aria-hidden="true">${x.v[0].toUpperCase()}</span><span class="tm-sr">${VLABEL[x.v]}</span>` : ''}</td>`;
      }).join('')}</tr>`;
    });
    h += `</tbody><tfoot><tr><th scope="row">Blocked by</th>${THREATS.map(t => { const n = coverageOf(t.id).blocks.length; return `<td class="${n ? '' : 'tm-cell-gap'}">${n || 'none'}</td>`; }).join('')}</tr></tfoot></table>
    <p class="tm-mx-note">B blocks, L limits, D detects. Select a guideline or a threat to see it on the diagram.</p>
    <ul class="tm-mx-key">${THREATS.map(t => `<li><b>${esc(t.n)}</b> ${esc(t.title)}</li>`).join('')}</ul>`;
    $('#tm-mx').innerHTML = h;
  }

  /* ---------- zoom (small screens only; desktop keeps the fitted diagram) ---------- */
  const canvas = $('#tm-canvas');
  const ZL = [1, 1.5, 2, 2.5, 3];
  let zi = 0;
  function applyZoom() {
    if (!mq.matches) { svg.style.width = ''; $('#tm-zm-out').disabled = $('#tm-zm-in').disabled = false; return; }
    svg.style.width = (ZL[zi] * 100) + '%';
    $('#tm-zm-out').disabled = zi === 0;
    $('#tm-zm-in').disabled = zi === ZL.length - 1;
    $('#tm-zm-fit').setAttribute('aria-pressed', String(zi === 0));
  }
  function setZoom(i) {
    const cx = (canvas.scrollLeft + canvas.clientWidth / 2) / canvas.scrollWidth;
    const cy = (canvas.scrollTop + canvas.clientHeight / 2) / canvas.scrollHeight;
    zi = Math.max(0, Math.min(ZL.length - 1, i));
    applyZoom();
    canvas.scrollLeft = cx * canvas.scrollWidth - canvas.clientWidth / 2;
    canvas.scrollTop = cy * canvas.scrollHeight - canvas.clientHeight / 2;
  }
  // On small screens, bring the lit part of the diagram into view.
  function focusView() {
    if (!mq.matches || !dialog.open || mview !== 'd' || zi === 0) return;
    const els = [...svg.querySelectorAll('.tm-mk.tm-on, .tm-n.tm-enforced')];
    if (!els.length) return;
    const cr = canvas.getBoundingClientRect();
    let l = 1e9, t = 1e9, r = -1e9, b = -1e9;
    els.forEach(e => { const q = e.getBoundingClientRect(); l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom); });
    canvas.scrollTo({left: Math.max(0, canvas.scrollLeft + (l + r) / 2 - cr.left - canvas.clientWidth / 2), top: Math.max(0, canvas.scrollTop + (t + b) / 2 - cr.top - canvas.clientHeight / 2), behavior: RM.matches ? 'auto' : 'smooth'});
  }
  const syncLegend = () => { $('#tm-legend-d').open = !mq.matches; };

  /* ---------- tabs ---------- */
  function setTab(k) {
    if (k === 'p' && (!mq.matches || tq.matches)) k = lastStage;
    mview = k;
    dialog.dataset.mview = k;
    if (k !== 'p') { lastStage = k; ['d', 'm'].forEach(x => { $('#tm-view-' + x).hidden = x !== k; }); }
    ['d', 'm', 'p'].forEach(x => { const tab = $('#tm-tab-' + x), on = x === k; tab.setAttribute('aria-selected', String(on)); tab.tabIndex = on ? 0 : -1; });
    if (k === 'd') requestAnimationFrame(focusView);
  }
  tq.addEventListener('change', () => { if (tq.matches && mview === 'p') setTab(lastStage); });
  mq.addEventListener('change', () => {
    syncLegend();
    if (!mq.matches && mview === 'p') setTab(lastStage);
    if (dialog.open) { if (mq.matches) zi = 0; applyZoom(); }
  });

  /* ---------- routes ---------- */
  const modelHash = id => id ? '#' + slug + '/tm-' + id.replace('.', '-') : '#threat-control-model';
  const routes = new Map([['#threat-control-model', ''], ['#' + slug + '/threat-control-model', '']]);
  for (const id of [...CONTROLS.map(c => c.s), ...THREATS.map(t => t.id)]) {
    routes.set(modelHash(id), id);
    routes.set('#tm-' + id.replace('.', '-'), id);
    const technique = raw.controls[id]?.monitoring?.technique;
    if (technique) routes.set(modelHash(id) + '/' + technique, id);
  }
  function navigate(id, hash = modelHash(id)) {
    // Each selection is a history entry, so Back steps through what was viewed.
    if (!dialog.open) returnHash = location.hash;
    if (location.hash !== hash) history.pushState({tmReturnHash: returnHash}, '', hash);
    syncLocation();
  }
  function closeModel() {
    const url = new URL(location.href);
    url.hash = returnHash;
    history.pushState(null, '', url);
    syncLocation();
  }
  function syncLocation() {
    if (!routes.has(location.hash)) {
      if (dialog.open) {
        dialog.close();
        opener?.focus({preventScroll: true});
      }
      const pack = location.hash.length > 1 ? document.getElementById(decodeURIComponent(location.hash.slice(1))) : null;
      if (pack?.matches('details[id^="monitor-"]')) {
        window.setGuideView?.('full');
        pack.open = true;
        pack.querySelector('summary')?.focus();
        pack.scrollIntoView({block: 'start'});
      }
      return;
    }
    selection = routes.get(location.hash);
    if (history.state?.tmReturnHash !== undefined) returnHash = history.state.tmReturnHash;
    if (!dialog.open) {
      dialog.showModal();
      syncLegend();
      setTab('d');
      zi = 0; applyZoom();
      fitLabels();
      $('#tm-close').focus({preventScroll: true});
    }
    paint();
    if (location.hash.includes('/monitor-')) {
      setTab('p');
      requestAnimationFrame(() => panel.querySelector('#tm-monitoring')?.scrollIntoView({block: 'start'}));
    }
  }

  /* ---------- the guide page ---------- */
  for (const c of CONTROLS) {
    if (!c.heading) continue;
    const o = {};
    c.cov.forEach(x => { o[x.v] = (o[x.v] || 0) + 1; });
    const row = document.createElement('div');
    row.className = 'tm-ctrl-row';
    // The design shows the profile level in the same row. The guide's own "Profile Level" paragraph stays in
    // the page, hidden, because the cheat sheet reads it.
    let level = '';
    for (let el = c.heading.nextElementSibling; el && !/^H[1-4]$/.test(el.tagName); el = el.nextElementSibling) {
      const m = el.tagName === 'P' && /^Profile Level:\s*(L[1-3])\s*\(?([^)]*)\)?/.exec(el.textContent.trim());
      if (!m) continue;
      level = `<span class="tm-level"><strong>Profile Level:</strong> <span class="tm-lvl tm-lvl-${m[1]}">${m[1]}</span> ${esc(m[2].trim())}</span>`;
      el.classList.add('tm-level-src');
      break;
    }
    row.innerHTML = `${level}<a class="tm-control-link" href="${esc(modelHash(c.s))}" aria-haspopup="dialog">${ICON_DIAG}View in Threat &amp; Control Model</a>${dots(o)}`;
    c.heading.after(row);
    row.querySelector('a').addEventListener('click', event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      opener = event.currentTarget;
      navigate(c.s);
    });
  }
  for (const link of document.querySelectorAll('.guide-body details[id^="monitor-"] a[href^="#"]')) {
    link.addEventListener('click', event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || !routes.has(link.hash)) return;
      event.preventDefault();
      opener = link;
      navigate(routes.get(link.hash), link.hash);
    });
  }

  /* ---------- wiring ---------- */
  function choose(id) { navigate(id); }
  function step(picker, d) {
    const list = picker === 'control' ? CONTROLS.map(c => c.s) : THREATS.map(t => t.id);
    const i = list.indexOf(selection);
    choose(list[Math.min(list.length - 1, Math.max(0, i + d))]);
  }
  openButton?.addEventListener('click', () => { opener = openButton; navigate(''); });
  dialog.addEventListener('click', event => {
    if (event.target === dialog) { closeModel(); return; }
    const t = event.target;
    if (t.closest('#tm-close')) { closeModel(); return; }
    if (t.closest('#tm-all')) { choose(''); return; }
    const stepBtn = t.closest('[data-step]');
    if (stepBtn) { step(stepBtn.dataset.picker, Number(stepBtn.dataset.step)); return; }
    if (t.closest('[data-show-p]')) { setTab('p'); $('#tm-tab-p').focus(); return; }
    const tab = t.closest('[role="tab"]');
    if (tab) { setTab(tab.id.slice(-1)); return; }
    const zoom = t.closest('#tm-zm-in, #tm-zm-out, #tm-zm-fit');
    if (zoom) { setZoom(zoom.id === 'tm-zm-in' ? zi + 1 : zoom.id === 'tm-zm-out' ? zi - 1 : 0); return; }
    const marker = t.closest('.tm-mk');
    if (marker) { choose(marker.dataset.t); return; }
    const pick = t.closest('[data-choose]');
    if (pick) {
      if (pick.hasAttribute('data-tab-d')) setTab('d');
      choose(pick.dataset.choose);
      if (pick.closest('#tm-panel')) panel.focus({preventScroll: true});
      return;
    }
    const pack = t.closest('[data-pack]');
    if (pack) {
      event.preventDefault();
      opener = null;
      returnHash = '#' + pack.dataset.pack;
      closeModel();
      return;
    }
    const read = t.closest('[data-guide-control]');
    if (read) {
      const heading = CTRL(read.dataset.guideControl)?.heading;
      if (!heading) return;
      opener = null;
      dialog.close();
      window.setGuideView?.('full');
      history.pushState(null, '', '#' + heading.id);
      heading.tabIndex = -1;
      heading.focus({preventScroll: true});
      heading.scrollIntoView({block: 'start'});
    }
  });
  sel.addEventListener('change', () => choose(sel.value));
  thSel.addEventListener('change', () => choose(thSel.value));
  svg.addEventListener('keydown', event => {
    const marker = event.target.closest('.tm-mk');
    if (marker && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault();
      choose(marker.dataset.t);
      svg.querySelector(`.tm-mk[data-t="${CSS.escape(marker.dataset.t)}"]`)?.focus();
    }
  });
  $('.tm-tabs').addEventListener('keydown', event => {
    const keys = mq.matches && !tq.matches ? ['d', 'm', 'p'] : ['d', 'm'];
    const i = Math.max(0, keys.indexOf(mview));
    const k = {ArrowRight: keys[(i + 1) % keys.length], ArrowLeft: keys[(i + keys.length - 1) % keys.length], Home: keys[0], End: keys[keys.length - 1]}[event.key];
    if (!k) return;
    event.preventDefault();
    event.stopPropagation();
    setTab(k);
    $('#tm-tab-' + k).focus();
  });
  dialog.addEventListener('keydown', event => {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    const t = event.target;
    if (t.closest('select, input, textarea, .tm-tabs, .tm-canvas, .tm-matrix')) return;
    event.preventDefault();
    step(modeOf(selection) === 'threat' ? 'threat' : 'control', event.key === 'ArrowRight' ? 1 : -1);
  });
  dialog.addEventListener('cancel', event => { event.preventDefault(); closeModel(); });
  addEventListener('popstate', syncLocation);
  addEventListener('hashchange', syncLocation);
  if (openButton) openButton.hidden = false;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', syncLocation);
  else syncLocation();
})();
