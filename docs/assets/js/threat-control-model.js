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
  const taxData = JSON.parse(dialog.dataset.taxonomy || '{}');
  const taxonomy = taxData.techniques || {};
  const CAMPAIGN = raw.campaign && taxData.campaign ? {...taxData.campaign, id: raw.campaign.id, note: raw.campaign.note} : null;
  const SOURCES = raw.sources || {};
  const ver = (key, fallback) => ((taxData.versions || {})[key] || fallback).replace(/^Enterprise\s+/, '');
  // Framework labels as the design shows them: "MITRE ATT&CK v20.1", "MITRE ATLAS 2026.11", "MITRE D3FEND 1.6.0".
  const FWV = {
    attack: ver('attack', 'ATT&CK').replace(/^ATT&CK\s+(\d)/, 'ATT&CK v$1'), atlas: ver('atlas', 'ATLAS'),
    d3fend: ver('d3fend', 'D3FEND'), phantomb: 'PHANTOM-B 1.0',
  };
  const STRIDE_P = {Spoofing: 'Authentication', Tampering: 'Integrity', Repudiation: 'Non-repudiation', 'Information disclosure': 'Confidentiality', 'Denial of service': 'Availability', 'Elevation of privilege': 'Authorization'};
  const PB = {P: 'Prompt injection', H: 'Hallucination', A: 'Anthropomorphization', N: 'Non-explainable answers', T: 'Training issues and poisoning', O: 'Over-reliance on a model', M: 'Missing security engineering', B: 'Biases'};
  const PB_URL = 'https://shostack.org/files/papers/PHANTOM-B_Whitepaper_Shostack.pdf';
  const NO_AI = 'Not applicable. Nothing in this model is an AI or LLM component, and both frameworks only cover those parts.';
  const slug = dialog.dataset.guide;
  const vendor = dialog.dataset.name || '';
  const openButton = document.getElementById('tm-open');
  const $ = selector => dialog.querySelector(selector);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const VERBS = ['blocks', 'limits', 'detects'];
  const VLABEL = {blocks: 'Blocks', limits: 'Limits', detects: 'Detects'};
  const KIND_LABEL = {actor: 'Actor', identity: 'Identity', entry: 'Entry point', boundary: 'Boundary', service: 'Service', asset: 'Data asset'};
  const ZONE_CLASS = {external: 'tm-z-int', tenant: 'tm-z-org', vendor: 'tm-z-ven', boundary: 'tm-z-enc', operations: 'tm-z-ops'};
  const ICON_DIAG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2" y="3" width="7" height="6" rx="1.5"/><rect x="15" y="3" width="7" height="6" rx="1.5"/><rect x="8.5" y="15" width="7" height="6" rx="1.5"/><path d="M5.5 9v3h13V9M12 12v3"/></svg>';
  const XL = '<svg class="tm-xl" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7M8 7h9v9"/></svg>';
  const SHIELD = '<path d="M0 -6 -5 -4.2v3.6C-5 2.6-2.8 4.9 0 5.8 2.8 4.9 5 2.6 5-.6v-3.6Z"/>';
  const human = id => String(id).replace(/[-_]+/g, ' ');
  // Estimated width of a flow label at 10.5px, with a little room either side.
  const LW = text => String(text).length * 6 + 6;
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
      marker: t.marker || t.target, stride: t.stride || [], attack: t.attack || [], atlas: t.atlas || [],
      pb: t.phantom_b || [], pasta: t.pasta || null, incidents: t.incidents || [], aiNote: t.ai_note || '',
      // One short action per hop, numbered along the path, and the state the attack ends in.
      steps: (t.steps || []).length === hops.length ? t.steps : [], outcome: t.outcome || null,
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
      s, heading, title, lvl: levelOf(heading), at: c.at || [], basis: c.basis || '', monitoring: c.monitoring || {},
      d3fend: (c.d3fend || []).map(d => typeof d === 'string' ? {id: d} : d), d3Note: c.d3fend_note || '',
      used: c.public_use || [], changed: c.changed_since_guide || [],
      cov: Object.entries(c.coverage || {}).map(([t, v]) => ({t, v, h: notes[t] || ''})).filter(x => TH(x.t)),
    };
  });
  const CTRL = s => CONTROLS.find(c => c.s === s);
  const coverageOf = tid => {
    const out = {blocks: [], limits: [], detects: []};
    CONTROLS.forEach(c => c.cov.forEach(x => { if (x.t === tid) out[x.v].push({c, h: x.h}); }));
    return out;
  };

  /* ---------- node text ---------- */
  // Names and kinds wrap onto as many lines as they need, and boxes grow to hold
  // them. Text is never squeezed to fit. Measured with the diagram's own font.
  const T_TOP = 21, T_LINE = 16, T_TO_SUB = 16, S_LINE = 13.5, S_BOTTOM = 13, PAD_R = 10, MIN_H = 50;
  const measurer = document.createElement('canvas').getContext('2d');
  const uiFont = () => getComputedStyle(dialog).getPropertyValue('--tm-font-ui').trim() || 'sans-serif';
  const indent = n => n.kind === 'actor' ? 18 : n.kind === 'outcome' ? 14 : 12;
  // If the browser draws the SVG text wider than the canvas measures it, the
  // ratio found in fitCheck() scales every measurement from then on.
  const SCALE = {t: 1, s: 1, p: 1};
  const FONT = {t: fam => `600 13px ${fam}`, s: fam => `400 10.5px ${fam}`, p: fam => `600 10.5px ${fam}`};
  const width = (str, k) => { measurer.font = FONT[k](uiFont()); return measurer.measureText(str).width * SCALE[k]; };
  function wrap(text, k, max) {
    const fits = str => width(str, k) <= max;
    const lines = [];
    let line = '';
    for (const word of String(text || '').split(/\s+/).filter(Boolean)) {
      const next = line ? line + ' ' + word : word;
      if (fits(next)) { line = next; continue; }
      if (line) lines.push(line);
      line = word;
      // A single word wider than the box breaks where it stops fitting.
      while (!fits(line) && line.length > 1) {
        let k = line.length - 1;
        while (k > 1 && !fits(line.slice(0, k) + '-')) k--;
        lines.push(line.slice(0, k) + '-');
        line = line.slice(k);
      }
    }
    if (line) lines.push(line);
    return lines;
  }
  const textOf = (n, w) => {
    const max = w - indent(n) - PAD_R;
    return {t: wrap(n.label, 't', max), s: wrap(n.sub, 's', max)};
  };
  const needH = L => T_TOP + Math.max(0, L.t.length - 1) * T_LINE + (L.s.length ? T_TO_SUB + (L.s.length - 1) * S_LINE : 0) + S_BOTTOM;
  const longestWord = (n, k) => Math.max(0, ...String(n || '').split(/\s+/).map(w => width(w, k)));

  /* ---------- layout ---------- */
  let COL, ROW, RH, VB, TEXT, ZRECTS, ROUTES, AP, MARKS, ENDS, STEPS;
  let mapY = y => y;
  const ZONES = raw.zones || [];
  const rowH = r => RH[r] ?? MIN_H;
  // Hand-drawn coordinates follow their rows when a row grows to hold its names.
  const MP = pts => pts && pts.map(([x, y]) => [x, mapY(y)]);
  const ML = lab => lab && [lab[0], mapY(lab[1]), ...lab.slice(2)];
  function layoutAll() {
    if (raw.layout) handLayout(); else autoLayout();
    ZRECTS = zoneRects();
    dialog.style.setProperty('--tm-aspect', String(VB[1] / VB[0]));
    routeAll();
  }
  // A hand layout keeps its positions. A row whose names need more room than the
  // drawn node height grows, and everything below it moves down by the same amount.
  function handLayout() {
    const L = raw.layout, nh = L.node_height || MIN_H, rows0 = L.rows.slice();
    COL = L.columns.map(([x, w]) => ({x, w}));
    TEXT = new Map(NODES.map(n => [n.id, textOf(n, COL[n.col].w)]));
    const ex = rows0.map((_, r) => Math.max(0, Math.ceil(Math.max(0, ...NODES.filter(n => n.row === r).map(n => needH(TEXT.get(n.id)))) - nh)));
    const order = rows0.map((_, r) => r).sort((a, b) => rows0[a] - rows0[b]);
    mapY = y => {
      let shift = 0;
      for (const r of order) {
        const top = rows0[r], bottom = top + nh;
        if (y >= bottom) { shift += ex[r]; continue; }
        if (y > top) return y + shift + (y - top) * ex[r] / nh;
        break;
      }
      return y + shift;
    };
    ROW = rows0.map(mapY);
    RH = rows0.map((_, r) => nh + ex[r]);
    const right = Math.max(...COL.map(c => c.x + c.w));
    VB = L.size ? [L.size[0], mapY(L.size[1])] : [right + 24, Math.max(...ROW.map((y, r) => y + RH[r])) + 66];
  }

  // Grid placement for models without a hand layout: one or more columns per
  // zone, six rows at most, each node nearest the mean row of its placed neighbours.
  function autoLayout() {
    // Gaps between columns are wide enough for the longest flow label, which sits
    // in a gap whenever a flow crosses or runs down it.
    const LABW = Math.max(0, ...FLOWS.map(f => LW(f.label)));
    const GAP_IN = Math.max(52, LABW + 24), GAP_OUT = Math.max(64, LABW + 24), ROW_GAP = 38, Y0 = 64;
    let W = 160;
    const tooNarrow = w => NODES.some(n => {
      const max = w - indent(n) - PAD_R;
      return longestWord(n.label, 't') > max || longestWord(n.sub, 's') > max || textOf(n, w).t.length > 4;
    });
    while (W < 240 && tooNarrow(W)) W += 20;
    const byZone = ZONES.map(z => NODES.filter(n => n.zone === z));
    const ROWS = Math.max(1, Math.min(6, Math.max(...byZone.map(z => z.length))));
    COL = [];
    NODES.forEach(n => { n.col = undefined; n.row = undefined; });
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
    TEXT = new Map(NODES.map(n => [n.id, textOf(n, W)]));
    RH = Array.from({length: ROWS}, (_, r) => Math.max(MIN_H, ...NODES.filter(n => n.row === r).map(n => Math.ceil(needH(TEXT.get(n.id))))));
    ROW = [];
    RH.forEach((h, r) => ROW.push(r ? ROW[r - 1] + RH[r - 1] + ROW_GAP : Y0));
    VB = [x - GAP_OUT + 36, ROW[ROWS - 1] + RH[ROWS - 1] + 66];
  }

  const ZSTYLE = raw.zone_styles || {};
  const MID = ['tm-z-enc', 'tm-z-ven', 'tm-z-ops'];
  const zoneRects = () => ZONES.map((z, i) => {
    const cls = ZONE_CLASS[ZSTYLE[z]] || (i === 0 ? 'tm-z-int' : i === ZONES.length - 1 ? 'tm-z-org' : MID[(i - 1) % MID.length]);
    // A hand layout may place a zone itself, for zones nested inside another or shorter than the diagram.
    const fixed = raw.layout && raw.layout.zones && raw.layout.zones[z];
    if (fixed) { const [x, y0, w, h0, lx, ly] = fixed, y = mapY(y0); return {id: 'z' + i, label: z, cls, x, y, w, h: mapY(y0 + h0) - y, lx: lx ?? x + 12, ly: ly === undefined ? y + 20 : mapY(ly)}; }
    const cols = [...new Set(NODES.filter(n => n.zone === z).map(n => n.col))].map(c => COL[c]).filter(Boolean);
    if (!cols.length) return null;
    const lo = Math.min(...cols.map(c => c.x)), hi = Math.max(...cols.map(c => c.x + c.w));
    const pad = Math.max(8, Math.min(16, VB[0] - 12 - hi, lo - 8));
    const x = lo - pad;
    return {id: 'z' + i, label: z, cls, x, y: 20, w: hi - lo + 2 * pad, h: VB[1] - 40, lx: x + (pad >= 16 ? 12 : 10), ly: 40};
  }).filter(Boolean);
  /* ---------- routing ---------- */
  const box = id => { const n = NODE(id), c = COL[n.col]; return {x: c.x, y: ROW[n.row], w: c.w, h: rowH(n.row)}; };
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
      const gy = dn ? (a.y + a.h + nr) / 2 : (nr + rowH(A.row - 1) + a.y) / 2;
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
      if (U !== undefined) { const gy = (U + rowH(A.row - 1) + a.y) / 2; c.push([[acx, a.y], [acx, gy], [bcx, gy], [bcx, b.y]]); }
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
    const gy = ROW[B.row] - (B.row > 0 ? (ROW[B.row] - ROW[B.row - 1] - rowH(B.row - 1)) / 2 : 12);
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
    if (f.pts) { const pts = MP(f.pts); return {pts, lab: ML(f.lab) || autoLab(pts)}; }
    const A = NODE(f.from), B = NODE(f.to), a = box(f.from), b = box(f.to);
    if (A.row === B.row) {
      const y = a.y + a.h / 2, rt = b.x > a.x, pts = [[rt ? a.x + a.w : a.x, y], [rt ? b.x : b.x + b.w, y]];
      if (clear(pts, [f.from, f.to])) return {pts, lab: ML(f.lab) || [(pts[0][0] + pts[1][0]) / 2, y - 7, 'middle']};
    }
    const pts = hop(f.from, f.to);
    return {pts, lab: ML(f.lab) || autoLab(pts)};
  }
  function routeAll() {
    ROUTES = new Map(FLOWS.map(f => [f.id, route(f)]));
    // Threat markers: on a node's top-right corner, or on the middle of a flow's first segment.
    MARKS = new Map();
    {
      const slots = {};
      THREATS.forEach(t => {
        let x, y;
        if (!NODE(t.marker) && ROUTES.has(t.marker)) {
          const p = ROUTES.get(t.marker).pts; x = (p[0][0] + p[1][0]) / 2; y = (p[0][1] + p[1][1]) / 2;
        } else {
          const node = NODE(t.marker) ? t.marker : t.target, b = box(node);
          const slot = slots[node] = (slots[node] ?? -1) + 1;
          const perRow = Math.max(1, Math.floor((b.w - 16) / 26));
          x = b.x + b.w - 8 - (slot % perRow) * 26; y = b.y + Math.floor(slot / perRow) * b.h;
        }
        MARKS.set(t.id, [x, y]);
      });
    }
    // In a drawn-to-grid diagram, each flow label takes the first spot along its own
    // line that clears every box, marker and label already placed. Hand layouts keep theirs.
    if (!raw.layout) {
      const taken = [
        ...NODES.map(n => { const b = box(n.id); return [b.x - 3, b.y - 3, b.x + b.w + 3, b.y + b.h + 3]; }),
        ...[...MARKS.values()].map(([x, y]) => [x - 13, y - 13, x + 13, y + 13]),
      ];
      const free = r => r[0] >= 4 && r[2] <= VB[0] - 4 && r[1] >= 4 && r[3] <= VB[1] - 4 &&
        !taken.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1]);
      FLOWS.forEach(f => {
        const r = ROUTES.get(f.id), w = LW(f.label) - 6, segs = [];
        for (let i = 1; i < r.pts.length; i++) segs.push([r.pts[i - 1], r.pts[i]]);
        segs.sort((u, v) => (Math.abs(v[1][0] - v[0][0]) + Math.abs(v[1][1] - v[0][1])) - (Math.abs(u[1][0] - u[0][0]) + Math.abs(u[1][1] - u[0][1])));
        for (const [p, q] of segs) {
          for (const k of [0.5, 0.35, 0.65, 0.2, 0.8]) {
            const x = p[0] + (q[0] - p[0]) * k, y = p[1] + (q[1] - p[1]) * k;
            // Above a level line, or centred on an upright one, where its halo hides the line.
            const spots = p[1] === q[1] ? [[x, y - 7], [x, y + 13]] : [[x, y + 4]];
            for (const [lx, ly] of spots) {
              const box2 = [lx - w / 2 - 2, ly - 11, lx + w / 2 + 2, ly + 3];
              if (free(box2)) { r.lab = [lx, ly, 'middle']; taken.push(box2); return; }
            }
          }
        }
      });
    }
    AP = {};
    THREATS.forEach(t => {
      AP[t.id] = t.hops.map(e => {
        if (e.pts) return MP(e.pts);
        if (e.drawn) return ROUTES.get(e.id).pts;
        const back = EDGES.find(x => x.pts && x.from === e.to && x.to === e.from);
        if (back) return MP(back.pts).reverse();
        return hop(e.from, e.to);
      });
    });
    placeEnds();
    placeSteps();
  }
  // The ending box: drawn only while its threat is selected, in a layout cell no
  // part uses, with one more hop from the threat's target into it.
  function placeEnds() {
    ENDS = {};
    if (!raw.layout) return;
    THREATS.forEach(t => {
      const o = t.outcome;
      if (!o || !Array.isArray(o.cell) || !COL[o.cell[0]] || ROW[o.cell[1]] === undefined) return;
      const c = COL[o.cell[0]], n = {label: o.label, sub: o.sub || '', kind: 'outcome'}, L = textOf(n, c.w);
      const b = {x: c.x, y: ROW[o.cell[1]], w: c.w, h: Math.max(rowH(o.cell[1]), Math.ceil(needH(L)))};
      let pts = o.points ? MP(o.points) : null;
      if (!pts) {
        const a = box(t.target), acx = a.x + a.w / 2, acy = a.y + a.h / 2, bcx = b.x + b.w / 2, bcy = b.y + b.h / 2;
        if (Math.abs(acx - bcx) < 1) pts = bcy > acy ? [[acx, a.y + a.h], [acx, b.y]] : [[acx, a.y], [acx, b.y + b.h]];
        else if (Math.abs(acy - bcy) < 1) pts = bcx > acx ? [[a.x + a.w, acy], [b.x, acy]] : [[a.x, acy], [b.x + b.w, acy]];
        else pts = [[bcx > acx ? a.x + a.w : a.x, acy], [bcx, acy], [bcx, bcy > acy ? b.y : b.y + b.h]];
      }
      ENDS[t.id] = {b, L, n, pts};
      AP[t.id] = AP[t.id].concat([pts]);
    });
  }
  // Number every hop of an attack path and name its action beside the number, in
  // the first spot along the hop that clears every box, marker, zone name and
  // label already placed. A hop with no free spot for its words keeps its number;
  // the details panel lists every step in words.
  function placeSteps() {
    STEPS = {};
    const fixed = [
      ...NODES.map(n => { const b = box(n.id); return [b.x - 3, b.y - 3, b.x + b.w + 3, b.y + b.h + 3]; }),
      ...[...MARKS.values()].map(([x, y]) => [x - 13, y - 13, x + 13, y + 13]),
      ...ZRECTS.map(z => [z.lx - 2, z.ly - 12, z.lx + String(z.label).length * 7 + 4, z.ly + 4]),
    ];
    THREATS.forEach(t => {
      if (!t.steps.length) return;
      const end = ENDS[t.id], taken = fixed.slice();
      if (end) taken.push([end.b.x - 3, end.b.y - 3, end.b.x + end.b.w + 3, end.b.y + end.b.h + 3]);
      const hit = (r, list) => list.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1]);
      const free = r => r[0] >= 2 && r[2] <= VB[0] - 2 && r[1] >= 2 && r[3] <= VB[1] - 2 && !hit(r, taken);
      // Words never sit on the path's own lines; numbers sit on them by design.
      const lines = AP[t.id].flatMap(pts => pts.slice(1).map((q, k) => {
        const p = pts[k];
        return [Math.min(p[0], q[0]) - 2, Math.min(p[1], q[1]) - 2, Math.max(p[0], q[0]) + 2, Math.max(p[1], q[1]) + 2];
      }));
      const clearText = r => free(r) && !hit(r, lines);
      STEPS[t.id] = t.steps.map((text, i) => {
        const pts = AP[t.id][i], segs = [];
        for (let k = 1; k < pts.length; k++) segs.push([pts[k - 1], pts[k]]);
        segs.sort((u, v) => (Math.abs(v[1][0] - v[0][0]) + Math.abs(v[1][1] - v[0][1])) - (Math.abs(u[1][0] - u[0][0]) + Math.abs(u[1][1] - u[0][1])));
        const w = width(text, 'p') + 4;
        let first = null;
        for (const [p, q] of segs) for (const f of [0.5, 0.35, 0.65, 0.2, 0.8]) {
          const x = p[0] + (q[0] - p[0]) * f, y = p[1] + (q[1] - p[1]) * f, badge = [x - 9, y - 9, x + 9, y + 9];
          if (!free(badge)) continue;
          first = first || {x, y, badge};
          const right = [x + 12, y + 4, 'start', [x + 11, y - 8, x + 13 + w, y + 6]];
          const left = [x - 12, y + 4, 'end', [x - 13 - w, y - 8, x - 11, y + 6]];
          const above = [x, y - 13, 'middle', [x - w / 2 - 1, y - 24, x + w / 2 + 1, y - 9]];
          const below = [x, y + 21, 'middle', [x - w / 2 - 1, y + 10, x + w / 2 + 1, y + 25]];
          // Words sit beside an upright line and over or under a level one.
          const spots = p[1] === q[1] ? [above, below, right, left] : [right, left, above, below];
          for (const [tx, ty, anchor, r] of spots) {
            if (!clearText(r)) continue;
            taken.push(badge, r);
            return {n: i + 1, text, x, y, tx, ty, anchor};
          }
        }
        // No room right beside the number: put the words, with their own copy of
        // the number, in the nearest free spot within reach of it.
        if (first) {
          const W = w + 20, far = [];
          for (let dy = -64; dy <= 64; dy += 4) for (let dx = -80; dx <= 80; dx += 8) {
            if (Math.abs(dy) < 14) continue;
            far.push([first.x + dx, first.y + dy, dx * dx + dy * dy * 1.5]);
          }
          far.sort((a, b) => a[2] - b[2]);
          for (const [cx, cy] of far) {
            const r = [cx - W / 2, cy - 9, cx + W / 2, cy + 8];
            if (!clearText(r) || !free(first.badge)) continue;
            taken.push(first.badge, r);
            return {n: i + 1, text, x: first.x, y: first.y, tx: r[0] + 19, ty: cy + 4, anchor: 'start', tag: [r[0] + 8, cy]};
          }
        }
        const p0 = first || (() => { const [p, q] = segs[0]; const x = (p[0] + q[0]) / 2, y = (p[1] + q[1]) / 2; return {x, y, badge: [x - 9, y - 9, x + 9, y + 9]}; })();
        taken.push(p0.badge);
        return {n: i + 1, text, x: p0.x, y: p0.y, tx: null};
      });
    });
  }
  layoutAll();
  const linking = (a, b) => FLOWS.filter(f => (f.from === a && f.to === b) || (f.from === b && f.to === a)).map(f => f.id);
  const pl = pts => pts.map(q => q.join(',')).join(' ');
  const apSvg = tid => {
    const hs = AP[tid] || [];
    if (!hs.length) return '';
    return hs.map(h => `<polyline class="tm-ap-halo" points="${pl(h)}"/>`).join('') +
      hs.map(h => `<polyline class="tm-ap-line" points="${pl(h)}" marker-end="url(#tm-aph)"/>`).join('') +
      `<circle class="tm-ap-start" cx="${hs[0][0][0]}" cy="${hs[0][0][1]}" r="4.5"/>` + endSvg(tid) +
      (STEPS[tid] || []).map(s => `<g class="tm-st"><circle cx="${s.x}" cy="${s.y}" r="8"/><text class="tm-st-n" x="${s.x}" y="${s.y + 3.3}" text-anchor="middle">${s.n}</text>${s.tag ? `<circle class="tm-st-tag" cx="${s.tag[0]}" cy="${s.tag[1]}" r="7"/><text class="tm-st-n" x="${s.tag[0]}" y="${s.tag[1] + 3.1}" text-anchor="middle">${s.n}</text>` : ''}${s.tx === null ? '' : `<text class="tm-st-t" x="${s.tx}" y="${s.ty}" text-anchor="${s.anchor}">${esc(s.text)}</text>`}</g>`).join('');
  };
  function endSvg(tid) {
    const e = ENDS[tid];
    if (!e) return '';
    const {b, L} = e, tx = b.x + 14, ty = b.y + Math.max(0, (b.h - needH(L)) / 2) + T_TOP, sy = ty + (L.t.length - 1) * T_LINE + T_TO_SUB;
    const lines = (arr, y0, step) => arr.map((l, i) => `<tspan x="${tx}" y="${y0 + i * step}">${esc(l)}</tspan>`).join(' ');
    return `<g class="tm-oc"><rect class="tm-oc-box" x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="3"/><text class="tm-oc-t" x="${tx}" y="${ty}">${lines(L.t, ty, T_LINE)}</text><text class="tm-oc-s" x="${tx}" y="${sy}">${lines(L.s, sy, S_LINE)}</text></g>`;
  }

  /* ---------- diagram ---------- */
  const nodeClass = n => n.kind === 'actor' ? (startsPath.has(n.id) ? 'tm-k-threat' : 'tm-k-actor')
    : n.kind === 'entry' || n.kind === 'boundary' ? 'tm-k-entry' : n.kind === 'asset' ? 'tm-k-asset' : 'tm-k-comp';
  const svg = $('#tm-graph');
  function buildSvg() {
    svg.setAttribute('viewBox', `0 0 ${VB[0]} ${VB[1]}`);
    const desc = raw.diagram_description || `${THREATS.length} threats drawn over ${NODES.length} parts in ${ZONES.length} zones. Each numbered marker is a threat; select one to see its attack path and the guidelines that cover it.`;
    let s = `<title id="tm-graph-title">${esc(vendor)} Threat &amp; Control Model diagram</title><desc id="tm-graph-desc">${esc(desc)}</desc>
    <defs><marker id="tm-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path class="tm-arrowhead" d="M0 0 10 5 0 10z"/></marker><marker id="tm-aph" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path class="tm-ap-head" d="M0 0 10 5 0 10z"/></marker></defs>`;
    ZRECTS.forEach(z => { s += `<g class="tm-el tm-zone" data-id="${z.id}"><rect class="tm-z-rect ${z.cls}" x="${z.x}" y="${z.y}" width="${z.w}" height="${z.h}" rx="12"/><text class="tm-z-lbl" x="${z.lx}" y="${z.ly}">${esc(z.label)}</text></g>`; });
    FLOWS.forEach(f => {
      const r = ROUTES.get(f.id);
      s += `<g class="tm-el tm-flow" data-id="${esc(f.id)}"><polyline class="tm-f-line" points="${pl(r.pts)}" marker-end="url(#tm-ah)"/><text class="tm-f-lbl" x="${r.lab[0]}" y="${r.lab[1]}" text-anchor="${r.lab[2]}">${esc(f.label)}</text></g>`;
    });
    NODES.forEach(n => {
      const b = box(n.id), rx = n.kind === 'actor' ? 25 : 7, tx = b.x + indent(n), L = TEXT.get(n.id);
      const ty = b.y + Math.max(0, (b.h - needH(L)) / 2) + T_TOP, sy = ty + (L.t.length - 1) * T_LINE + T_TO_SUB;
      const lines = (arr, y0, step) => arr.map((l, i) => `<tspan x="${tx}" y="${y0 + i * step}">${esc(l)}</tspan>`).join(' ');
      s += `<g class="tm-el tm-n ${nodeClass(n)}" data-id="${esc(n.id)}"><rect class="tm-n-box" x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="${rx}"/><text class="tm-n-t" x="${tx}" y="${ty}">${lines(L.t, ty, T_LINE)}</text><text class="tm-n-s" x="${tx}" y="${sy}">${lines(L.s, sy, S_LINE)}</text><g class="tm-enf" transform="translate(${b.x + 2},${b.y + 2})"><circle r="9.5"/>${SHIELD}</g></g>`;
    });
    s += '<g id="tm-ap-layer" aria-hidden="true"></g>';
    THREATS.forEach(t => {
      const [x, y] = MARKS.get(t.id);
      s += `<g class="tm-el tm-mk" data-t="${esc(t.id)}" tabindex="0" role="button" aria-label="${esc(t.n + ': ' + t.title)}. Show which guidelines cover it." transform="translate(${x},${y})"><circle r="11.5"/><text text-anchor="middle" y="3.4">${esc(t.n)}</text></g>`;
    });
    svg.innerHTML = s;
  }
  // The first layout may be measured with a fallback font. Once the diagram's
  // font has loaded, lay out again if any name now wraps differently.
  const signature = () => [...TEXT.values()].map(L => L.t.join('|') + '/' + L.s.join('|')).join('\n');
  function relayoutIfFontChanged() {
    const before = signature();
    layoutAll();
    if (signature() !== before) {
      buildSvg();
      if (dialog.open) paint();
    }
    if (dialog.open) requestAnimationFrame(fitCheck);
  }
  // Check the drawn text against the measurements. Where the browser draws a
  // line wider than measured, scale the measurements up and lay out again.
  function fitCheck() {
    let changed = false;
    for (const k of ['t', 's']) {
      let ratio = 1;
      svg.querySelectorAll(`.tm-n-${k} tspan`).forEach(ts => {
        const drawn = ts.getComputedTextLength(), measured = width(ts.textContent, k) / SCALE[k];
        if (drawn > 0 && measured > 0) ratio = Math.max(ratio, drawn / measured);
      });
      if (ratio > SCALE[k] + 0.002) { SCALE[k] = Math.min(ratio, 2); changed = true; }
    }
    if (!changed) return;
    layoutAll();
    buildSvg();
    paint();
  }
  buildSvg();
  if (document.fonts) {
    const fam = uiFont();
    Promise.all([document.fonts.load(FONT.t(fam)), document.fonts.load(FONT.s(fam))])
      .then(relayoutIfFontChanged, () => {});
  }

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
    svg.querySelectorAll('.tm-flow').forEach(e => e.classList.remove('tm-stepped'));
    if (mode === 'threat' && TH(selection).steps.length) TH(selection).hops.forEach(e => svg.querySelector(`.tm-flow[data-id="${CSS.escape(e.id)}"]`)?.classList.add('tm-stepped'));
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
  const ext = (url, text) => `<a href="${esc(url)}" target="_blank" rel="noopener">${text}${XL}</a>`;
  const fwRow = (id, name, meta, url, extra = '') =>
    `<li class="tm-fw-row">${url ? `<a class="tm-fw-id" href="${esc(url)}" target="_blank" rel="noopener">${esc(id)}${XL}</a>` : `<span class="tm-fw-id">${esc(id)}</span>`}<span class="tm-fw-n">${esc(name)}<small>${meta}</small></span>${extra}</li>`;
  function fwThreat(t) {
    let h = '<div class="tm-fw"><p class="tm-p-h">Classification</p>';
    if (t.stride.length) h += `<section class="tm-fw-s"><h4>STRIDE</h4><ul class="tm-fw-l">${t.stride.map(s => `<li class="tm-fw-row"><span class="tm-fw-id tm-fw-tag">${esc(s[0])}</span><span class="tm-fw-n">${esc(s)}<small>Violates ${esc((STRIDE_P[s] || '').toLowerCase())}</small></span></li>`).join('')}</ul></section>`;
    const C = CAMPAIGN, camp = C && t.attack.some(a => a.campaign);
    if (t.attack.length) h += `<section class="tm-fw-s"><h4>MITRE ${esc(FWV.attack)}</h4><ul class="tm-fw-l">${t.attack.map(a => fwRow(a.id, tech(a.id).name || a.id, esc(a.tactic), tech(a.id).url,
      a.campaign && C ? `<span class="tm-fw-c" title="Used in campaign ${esc(C.id)}">${esc(C.id)}</span>` : '')).join('')}</ul>${camp ? `<p class="tm-fw-note"><span class="tm-fw-c">${esc(C.id)}</span> marks techniques ATT&amp;CK records for ${ext(C.url, esc(`${C.id}, ${C.name}`))} (${esc(C.note)}).</p>` : ''}</section>`;
    if (t.atlas.length) {
      h += `<section class="tm-fw-s"><h4>MITRE ${esc(FWV.atlas)}</h4><ul class="tm-fw-l">${t.atlas.map(a => fwRow(a.id, tech(a.id).name || a.id, esc(a.tactic), tech(a.id).url)).join('')}</ul></section>`;
      h += `<section class="tm-fw-s"><h4>${FWV.phantomb}</h4><ul class="tm-fw-l">${t.pb.map(b => `<li class="tm-fw-row"><a class="tm-fw-id tm-fw-tag" href="${PB_URL}" target="_blank" rel="noopener" title="${esc(PB[b.letter])}">${esc(b.letter)}${XL}</a><span class="tm-fw-n">${esc(PB[b.letter] || b.letter)}<small>${esc(b.why)}</small></span></li>`).join('')}</ul></section>`;
    } else h += `<section class="tm-fw-s"><h4>MITRE ${esc(FWV.atlas)} and ${FWV.phantomb}</h4><p class="tm-fw-na">${esc(raw.ai_components && t.aiNote ? t.aiNote : NO_AI)}</p></section>`;
    const P = t.pasta;
    if (P) h += `<section class="tm-fw-s"><h4>PASTA, stages 4 to 7</h4><dl class="tm-fw-p"><dt>4 Threat analysis</dt><dd>${esc(P.threat_analysis)}</dd><dt>5 Weakness</dt><dd>${esc(P.weakness)}</dd><dt>6 Attack path</dt><dd>${esc(P.attack_path)}</dd><dt>7 Impact</dt><dd>${esc(P.impact)}</dd></dl></section>`;
    return h + '</div>';
  }
  function incList(t) {
    const xs = t.incidents.filter(x => SOURCES[x.source]);
    if (!xs.length) return '<p class="tm-p-h">Real-world incidents</p><p class="tm-fw-na tm-ev-none">No public incident is linked to this threat yet.</p>';
    return `<p class="tm-p-h">Real-world incidents</p><ul class="tm-ev-l">${xs.map(x => { const s = SOURCES[x.source];
      return `<li>${ext(s.url, esc(s.title))}<small>${esc(s.date)} · ${esc(s.by)}</small><span>${esc(x.summary)}</span></li>`; }).join('')}</ul>`;
  }
  function exList(c) {
    const xs = c.used.filter(x => SOURCES[x.source]);
    if (!xs.length) return '<p class="tm-p-h">Publicly reported use</p><p class="tm-fw-na tm-ev-none">No company has published its use of this guideline that we could find yet.</p>';
    return `<p class="tm-p-h">Publicly reported use</p><ul class="tm-ev-l">${xs.map(x => { const s = SOURCES[x.source];
      return `<li><b>${esc(x.company)}</b><small>${esc(s.date)}</small><span>${esc(x.summary)}</span>${ext(s.url, esc(s.title))}</li>`; }).join('')}</ul>`;
  }
  function fwControl(c) {
    let h = `<div class="tm-fw"><p class="tm-p-h">MITRE ${esc(FWV.d3fend)} countermeasures</p>`;
    if (!c.d3fend.length) return h + `<p class="tm-fw-na">${esc(c.d3Note || 'None mapped.')}</p></div>`;
    return h + `<section class="tm-fw-s"><ul class="tm-fw-l">${c.d3fend.map(d => {
      const x = tech(d.id);
      return fwRow(d.id, x.name || d.id, esc((x.tactics || []).join(', ')) + (d.fit ? '' : ' · direct fit'), x.url).replace('</small></span>', `</small>${d.fit ? `<em class="tm-fw-fit">${esc(d.fit)}</em>` : ''}</span>`);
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
      h += exList(c) + fwControl(c) + monitoringHtml(c);
      const missed = THREATS.length - new Set(c.cov.map(x => x.t)).size;
      h += `<p class="tm-p-h">Not touched by this guideline</p><p class="tm-muted">${missed} of ${THREATS.length} threats, dimmed in the diagram. Select a marker to see what covers it.</p>`;
      if (c.heading) h += `<div class="tm-p-actions"><button type="button" class="tm-p-btn tm-primary" data-guide-control="${esc(c.s)}">Read guideline ${esc(c.s)}</button></div>`;
    } else if (mode === 'threat') {
      const t = TH(selection), cv = coverageOf(t.id), i = THREATS.indexOf(t);
      h = `<div class="tm-sub"><span class="tm-tid tm-tid-s">${esc(t.n)}</span><span>${t.stride.length ? `STRIDE: ${esc(t.stride.join(', '))}` : `Threat ${i + 1} of ${THREATS.length}`}</span></div><h3>${esc(t.title)}</h3><p>${esc(t.desc)}</p>
      <p class="tm-p-h">Attack path</p>${apText(t)}`;
      if (!cv.blocks.length) {
        const parts = [cv.limits.length ? 'limited' : '', cv.detects.length ? 'detected' : ''].filter(Boolean);
        h += `<p class="tm-gap-note">${parts.length ? `No guideline in this guide blocks this outright. It is only ${parts.join(' and ')}.` : 'No guideline in this guide covers this threat.'}</p>`;
      }
      VERBS.forEach(v => {
        if (cv[v].length) h += `<p class="tm-p-h">${VLABEL[v]} it</p><ul class="tm-cov-list">${cv[v].map(({c, h: why}) => covItem(c.s, c.s, c.title, v, why, c.s, true)).join('')}</ul>`;
      });
      h += fwThreat(t) + incList(t);
      h += '<div class="tm-p-actions"><button type="button" class="tm-p-btn" data-choose="">Back to whole model</button></div>';
    } else {
      h = `<h3>Whole model</h3>${raw.scope ? `<p class="tm-only-sm tm-muted">${esc(raw.scope)}</p>` : ''}<p>${THREATS.length} threats across ${NODES.length} parts of ${esc(raw.parts_label || vendor)}, covered by ${CONTROLS.length} guidelines. Select a threat to see its attack path and what covers it, or use Choose a control and Choose a threat.</p><ul class="tm-cov-list">` +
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
  function apText(t) {
    if (!t.steps.length) return `<ol class="tm-ap-txt">${t.path.map(id => `<li><span>${esc(NODE(id)?.label || id)}</span></li>`).join('')}</ol>`;
    const o = t.outcome;
    return `<ol class="tm-ap-steps"><li class="tm-ap-from"><span class="tm-ap-n" aria-hidden="true"></span><span>Starts at <b>${esc(NODE(t.path[0])?.label || t.path[0])}</b></span></li>` +
      t.steps.map((s, i) => `<li><span class="tm-ap-n">${i + 1}</span><span>${esc(s)}<small>${esc(NODE(t.hops[i].to)?.label || t.hops[i].to)}</small></span></li>`).join('') +
      (o ? `<li class="tm-ap-end"><span class="tm-ap-n" aria-hidden="true"></span><span>Ends: <b>${esc(o.label)}</b>${o.sub ? `<small>${esc(o.sub)}</small>` : ''}</span></li>` : '') + '</ol>';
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

  /* ---------- zoom (level 1 is Fit; the stylesheet decides what Fit means at each width) ---------- */
  const canvas = $('#tm-canvas');
  const ZL = [1, 1.5, 2, 2.5, 3];
  let zi = 0;
  function applyZoom() {
    const out = $('#tm-zm-out'), into = $('#tm-zm-in'), fit = $('#tm-zm-fit');
    const atMin = zi === 0, atMax = zi === ZL.length - 1;
    svg.style.setProperty('--tm-zoom', ZL[zi]);
    // A disabled button drops keyboard focus, so hand it to Fit first.
    if ((atMin && document.activeElement === out) || (atMax && document.activeElement === into)) fit.focus({preventScroll: true});
    out.disabled = atMin;
    into.disabled = atMax;
    fit.setAttribute('aria-pressed', String(atMin));
    // Zoomed in on desktop, the canvas takes focus so the arrow keys can scroll it.
    if (mq.matches || atMin) canvas.removeAttribute('tabindex'); else canvas.tabIndex = 0;
  }
  function setZoom(i) {
    const cx = (canvas.scrollLeft + canvas.clientWidth / 2) / canvas.scrollWidth;
    const cy = (canvas.scrollTop + canvas.clientHeight / 2) / canvas.scrollHeight;
    zi = Math.max(0, Math.min(ZL.length - 1, i));
    applyZoom();
    $('#tm-zm-level').textContent = zi === 0 ? 'Whole diagram shown' : 'Zoom ' + ZL[zi] * 100 + '%';
    canvas.scrollLeft = cx * canvas.scrollWidth - canvas.clientWidth / 2;
    canvas.scrollTop = cy * canvas.scrollHeight - canvas.clientHeight / 2;
  }
  // When zoomed in, bring the lit part of the diagram into view.
  function focusView() {
    if (!dialog.open || mview !== 'd' || zi === 0) return;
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
    if (dialog.open) { zi = 0; applyZoom(); }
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
      let target = '';
      // A link with a broken % code names nothing on the page.
      try { target = decodeURIComponent(location.hash.slice(1)); } catch { /* malformed */ }
      const pack = target ? document.getElementById(target) : null;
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
      relayoutIfFontChanged();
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
    // A vendor change the guide predates shows under the guideline's Description, as in the design.
    if (c.changed.length) {
      let desc = null;
      for (let el = row.nextElementSibling; el && !/^H[1-3]$/.test(el.tagName); el = el.nextElementSibling) {
        if (el.tagName === 'H4' && /^Description$/i.test(el.textContent.trim())) { desc = el; continue; }
        if (desc && el.tagName === 'P') { desc = el; break; }
      }
      // Each note names the vendor's own page it rests on, so a reader can check it.
      let after = desc || row;
      for (const x of c.changed) {
        const note = document.createElement('p');
        note.className = 'tm-chg';
        const cites = x.sources.map(k => SOURCES[k]).filter(Boolean)
          .map(src => `<a href="${esc(src.url)}" target="_blank" rel="noopener">${esc(src.title)}</a>`).join(', ');
        note.innerHTML = `<strong>Changed since this guide was written:</strong> ${esc(x.note)} <span class="tm-chg-src">${esc(x.date)}${cites ? ` · ${cites}` : ''}</span>`;
        after.after(note);
        after = note;
      }
    }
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
