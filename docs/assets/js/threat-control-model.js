(() => {
  'use strict';
  const dialog = document.getElementById('tm-dialog');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  const model = JSON.parse(dialog.dataset.model);
  const taxonomy = JSON.parse(dialog.dataset.taxonomy);
  const slug = dialog.dataset.guide;
  const openButton = document.getElementById('tm-open');
  const find = selector => dialog.querySelector(selector);
  const select = {threat: find('#tm-threat'), control: find('#tm-control')};
  const headings = new Map();
  const controls = Object.keys(model.controls);
  const threats = Object.keys(model.threats);
  const tabs = [...dialog.querySelectorAll('[role="tab"]')];
  let selection = '';
  let opener = openButton;
  let returnHash = '';

  function element(tag, text) {
    const item = document.createElement(tag);
    if (text !== undefined) item.textContent = text;
    return item;
  }

  function title(id) {
    return model.threats[id] ? id.toUpperCase() + ' · ' + model.threats[id].title : headings.get(id).textContent.trim();
  }

  function modelHash(id) {
    return id ? '#' + slug + '/tm-' + id.replace('.', '-') : '#threat-control-model';
  }

  // Compare exact known routes. Ordinary anchors and foreign or malformed model links stay native.
  const routes = new Map([['#threat-control-model', ''], ['#' + slug + '/threat-control-model', '']]);
  for (const id of [...controls, ...threats]) {
    routes.set(modelHash(id), id);
    routes.set('#tm-' + id.replace('.', '-'), id);
    const technique = model.controls[id]?.monitoring.technique;
    if (technique) routes.set(modelHash(id) + '/' + technique, id);
  }

  function navigate(id, hash = modelHash(id)) {
    if (!dialog.open) returnHash = location.hash;
    if (location.hash !== hash) {
      history.pushState({tmReturnHash: returnHash}, '', hash);
    }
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
        opener.focus({preventScroll: true});
      }
      const pack = document.getElementById(location.hash.slice(1));
      if (pack?.matches('details[id^="monitor-"]')) {
        window.setGuideView('full');
        pack.open = true;
        pack.querySelector('summary').focus();
        pack.scrollIntoView({block: 'start'});
      }
      return;
    }
    selection = routes.get(location.hash);
    returnHash = history.state?.tmReturnHash || '';
    if (!dialog.open) {
      showTab(tabs[0]);
      dialog.showModal();
      find('#tm-close').focus();
      find('.tm-body').scrollTop = 0;
    }
    if (location.hash.includes('/monitor-')) showTab(find('#tm-tab-Details'));
    render();
  }

  function showTab(tab) {
    for (const button of tabs) {
      const active = button === tab;
      button.setAttribute('aria-selected', String(active));
      button.tabIndex = active ? 0 : -1;
      document.getElementById(button.getAttribute('aria-controls')).hidden = !active;
    }
  }

  function chooseButton(id, label = title(id)) {
    const button = element('button', label);
    button.type = 'button';
    button.className = 'tm-text-button';
    button.dataset.choose = id;
    return button;
  }

  // Each node occupies a fixed slot in its zone. Base and overlay share the same
  // edge geometry, including arrow direction. Parallel routes never imply a hop.
  const positions = new Map();
  const laneWidth = 207;
  const cardWidth = 155;
  const cardHeight = 48;
  let rows = 0;
  model.zones.forEach((zone, column) => {
    const entries = Object.entries(model.nodes).filter(([, node]) => node.zone === zone);
    rows = Math.max(rows, entries.length);
    entries.forEach(([id], index) => {
      positions.set(id, {x: column * laneWidth + 25, y: 46 + index * 78});
    });
  });

  function svg(tag, attrs, text) {
    const item = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [name, value] of Object.entries(attrs)) item.setAttribute(name, value);
    if (text !== undefined) item.textContent = text;
    return item;
  }

  function edgeShape([from, to], active, dim) {
    const a = positions.get(from);
    const b = positions.get(to);
    const x = a.x + cardWidth, y = a.y + cardHeight / 2;
    const endX = b.x - 2, endY = b.y + cardHeight / 2;
    // Adjacent forward zones share a gutter. Other links cross above the cards.
    let d;
    if (b.x === a.x) {
      const gutter = x + 8 + Math.abs(a.y - b.y) / 40;
      d = `M ${x} ${y} H ${gutter} V ${endY} H ${x + 2}`;
    } else if (b.x === a.x + laneWidth) {
      d = `M ${x} ${y} H ${(x + endX) / 2} V ${endY} H ${endX}`;
    } else {
      d = `M ${x} ${y} h 9 V ${Math.min(a.y, b.y) - 9} H ${endX - 9} V ${endY} H ${endX}`;
    }
    return svg('path', {d, class: 'tm-edge' + (active ? ' tm-path' : dim ? ' tm-dim' : ''),
      'marker-end': active ? 'url(#tm-active-arrow)' : 'url(#tm-arrow)'});
  }

  function pathNodes(threat) {
    const edges = threat.path.map(id => model.edges[id]);
    return [edges[0][0], ...edges.map(pair => pair[1])];
  }

  function renderDiagram(threat, control) {
    const graph = find('#tm-graph');
    const caption = find('#tm-diagram-caption');
    const path = threat ? pathNodes(threat) : [];
    const active = new Set(control ? control.at : path);
    const description = threat ? 'Conceptual path: ' + path.map(id => model.nodes[id].label).join(' → ')
      : control ? 'Enforcement points: ' + control.at.map(id => model.nodes[id].label).join(', ')
      : 'Arrows show the direction of modeled relationships. Choose a threat to trace its path or a control to locate its enforcement points.';
    caption.replaceChildren();
    if (threat) {
      caption.append(element('h3', 'Conceptual path'), element('p', path.map(id => model.nodes[id].label).join(' → ')));
      listChoices(caption, 'Mapped controls', controls.filter(id => model.controls[id].coverage[selection])
        .map(id => [id, model.controls[id].coverage[selection]]), true);
    } else if (control) {
      caption.append(element('h3', 'Enforcement points'), element('p', control.at.map(id => model.nodes[id].label).join(', ')));
      listChoices(caption, 'Mapped threats', Object.entries(control.coverage), true);
    } else {
      caption.append(element('h3', 'Reading the diagram'), element('p', description),
        element('h3', 'Control coverage'), element('p', 'Blocks prevents the modeled event. Limits reduces its reach or impact. Detects identifies evidence of activity.'));
    }
    graph.replaceChildren(svg('title', {id: 'tm-graph-title'}, 'System boundaries and relationships'),
      svg('desc', {id: 'tm-graph-desc'}, description));
    const height = 52 + rows * 78;
    graph.setAttribute('viewBox', `0 0 ${model.zones.length * laneWidth} ${height}`);
    const defs = svg('defs', {});
    for (const [id, color] of [['tm-arrow', 'var(--color-text-muted)'], ['tm-active-arrow', 'var(--color-link)']]) {
      const marker = svg('marker', {id, viewBox: '0 0 8 8', refX: 8, refY: 4, markerWidth: 6, markerHeight: 6, orient: 'auto'});
      marker.append(svg('path', {d: 'M0 0 L8 4 L0 8 Z', fill: color}));
      defs.append(marker);
    }
    graph.append(defs);
    model.zones.forEach((zone, i) => {
      const x = i * laneWidth;
      graph.append(svg('rect', {x: x + 3, y: 4, width: laneWidth - 6, height: height - 8, rx: 8, class: 'tm-lane'}),
        svg('text', {x: x + 25, y: 26, class: 'tm-zone'}, zone));
    });
    for (const edge of Object.values(model.edges)) graph.append(edgeShape(edge, false, !!selection));
    if (threat) {
      const overlay = svg('g', {class: 'tm-overlay'});
      for (const id of threat.path) overlay.append(edgeShape(model.edges[id], true, false));
      graph.append(overlay);
    }
    for (const [id, node] of Object.entries(model.nodes)) {
      const {x, y} = positions.get(id);
      const state = active.has(id) ? ' tm-active' : selection ? ' tm-dim' : '';
      const group = svg('g', {class: 'tm-node' + state});
      const step = path.indexOf(id);
      const label = (step >= 0 ? (step + 1) + ' · ' : '') + node.kind.toUpperCase();
      group.append(svg('rect', {x, y, width: cardWidth, height: cardHeight, rx: 6}),
        svg('text', {x: x + 9, y: y + 17, class: 'tm-kind'}, label),
        svg('text', {x: x + 9, y: y + 35, class: 'tm-label'}, node.label));
      graph.append(group);
    }
  }

  function buildMatrix() {
    const table = element('table');
    table.setAttribute('aria-label', 'Threat coverage by guide control');
    const header = table.createTHead().insertRow();
    header.append(element('th', 'Control'));
    for (const id of threats) {
      const cell = element('th');
      cell.scope = 'col';
      const button = chooseButton(id, id.toUpperCase());
      button.setAttribute('aria-label', title(id));
      button.title = title(id);
      cell.append(button);
      cell.dataset.column = id;
      header.append(cell);
    }
    const body = table.createTBody();
    for (const id of controls) {
      const row = body.insertRow();
      const heading = element('th');
      heading.scope = 'row';
      const button = chooseButton(id, id);
      button.setAttribute('aria-label', title(id));
      button.title = title(id);
      heading.append(button);
      row.dataset.row = id;
      row.append(heading);
      for (const t of threats) {
        const cell = row.insertCell();
        const effect = model.controls[id].coverage[t];
        if (effect) {
          const badge = element('span', effect);
          badge.className = 'tm-effect tm-' + effect;
          cell.append(badge);
        } else {
          cell.textContent = '—';
        }
        cell.dataset.column = t;
      }
    }
    const region = element('div');
    region.className = 'tm-table-scroll';
    region.tabIndex = 0;
    region.setAttribute('role', 'region');
    region.setAttribute('aria-label', 'Scrollable coverage matrix');
    region.append(table);
    find('#tm-Matrix').append(region, element('p', 'A dash means no relationship is mapped. Select a row or column heading to explore it.'));
  }

  function listChoices(panel, label, items, compact = false) {
    panel.append(element('h3', label));
    const list = element('ul');
    for (const [id, effect] of items) {
      const li = element('li');
      if (effect) {
        const badge = element('span', effect);
        badge.className = 'tm-effect tm-' + effect;
        li.append(badge, ' ');
      }
      const button = chooseButton(id, compact ? id.toUpperCase() : title(id));
      button.setAttribute('aria-label', title(id));
      button.title = title(id);
      li.append(button);
      list.append(li);
    }
    panel.append(list);
  }

  function renderMappings(panel, label, ids) {
    panel.append(element('h3', label));
    if (!ids.length) {
      panel.append(element('p', 'No reviewed mapping.'));
      return;
    }
    const list = element('ul');
    for (const id of ids) {
      const item = element('li');
      const link = element('a', id + ' · ' + taxonomy[id].name);
      link.href = taxonomy[id].url;
      item.append(link);
      list.append(item);
    }
    panel.append(list);
  }

  function renderMonitoring(panel, control) {
    const signal = control.monitoring;
    panel.append(element('h3', 'Monitoring evidence'));
    const evidence = element('dl');
    for (const [key, label] of Object.entries({
      configuration: 'Configuration evidence', functional: 'Functional evidence',
      trigger: 'When to review', failure: 'Failure', unknown: 'Unknown'
    })) {
      evidence.append(element('dt', label), element('dd', signal[key]));
    }
    const source = element('a', 'Vendor documentation');
    source.href = signal.source;
    panel.append(evidence, source);
    if (signal.technique) {
      const link = element('a', 'Open monitoring Code Pack');
      link.href = '#' + signal.technique;
      const paragraph = element('p');
      paragraph.append(link);
      panel.append(paragraph);
    } else {
      panel.append(element('p', 'Monitoring gap · No fixture-checked Code Pack for this control.'));
    }
  }

  function renderDetails(threat, control) {
    const panel = find('#tm-Details');
    panel.replaceChildren();
    if (threat) {
      panel.append(element('p', threat.impact), element('h3', 'Conceptual path'));
      const steps = element('ol');
      for (const id of pathNodes(threat)) steps.append(element('li', model.nodes[id].label));
      panel.append(steps);
      renderMappings(panel, 'ATT&CK and ATLAS', threat.mappings);
      listChoices(panel, 'Mapped controls', controls.filter(id => model.controls[id].coverage[selection])
        .map(id => [id, model.controls[id].coverage[selection]]));
    } else if (control) {
      const link = element('a', 'Read guide control ' + selection);
      link.href = '#' + headings.get(selection).id;
      link.dataset.guideControl = selection;
      panel.append(link, element('h3', 'Enforcement points'), element('p', control.at.map(id => model.nodes[id].label).join(', ')));
      listChoices(panel, 'Mapped threats', Object.entries(control.coverage));
      panel.append(element('h3', 'Basis for proposed coverage'), element('p', control.basis));
      renderMappings(panel, 'D3FEND', control.d3fend);
      renderMonitoring(panel, control);
    } else {
      listChoices(panel, 'Threats', threats.map(id => [id]));
      listChoices(panel, 'Guide controls', controls.map(id => [id]));
    }
  }

  function render() {
    const threat = model.threats[selection], control = model.controls[selection];
    select.threat.value = threat ? selection : '';
    select.control.value = control ? selection : '';
    find('#tm-all').setAttribute('aria-pressed', String(!selection));
    find('#tm-selection').textContent = selection ? title(selection) : `Whole model · ${threats.length} threats · ${controls.length} controls`;
    renderDiagram(threat, control);
    for (const cell of dialog.querySelectorAll('[data-column], [data-row]')) {
      cell.classList.toggle('tm-current', cell.dataset.column === selection || cell.dataset.row === selection);
    }
    renderDetails(threat, control);
  }

  for (const heading of document.querySelectorAll('.guide-body h3')) {
    const id = heading.textContent.trim().split(/\s+/)[0];
    if (!controls.includes(id)) continue;
    headings.set(id, heading);
    const link = element('a', 'View in Threat & Control Model');
    link.className = 'tm-control-link';
    link.href = modelHash(id);
    link.setAttribute('aria-haspopup', 'dialog');
    link.setAttribute('aria-label', link.textContent + ' · ' + id);
    link.addEventListener('click', event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      opener = link;
      navigate(id);
    });
    heading.after(link);
  }
  for (const [kind, ids] of [['threat', threats], ['control', controls]]) {
    for (const id of ids) select[kind].add(new Option(title(id), id));
    select[kind].addEventListener('change', () => navigate(select[kind].value));
  }
  for (const link of document.querySelectorAll('.guide-body details[id^="monitor-"] a[href^="#"]')) {
    link.addEventListener('click', event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || !routes.has(link.hash)) return;
      event.preventDefault();
      opener = link;
      navigate(routes.get(link.hash), link.hash);
    });
  }
  for (const tab of tabs) {
    tab.addEventListener('click', () => showTab(tab));
    tab.addEventListener('keydown', event => {
      const i = tabs.indexOf(tab);
      const index = {ArrowRight: (i + 1) % tabs.length, ArrowLeft: (i + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1}[event.key];
      if (index === undefined) return;
      event.preventDefault();
      showTab(tabs[index]);
      tabs[index].focus();
    });
  }
  dialog.addEventListener('click', event => {
    const button = event.target.closest('button, a');
    if (!button) return;
    if (button.dataset.choose) {
      navigate(button.dataset.choose);
      // Details lists are rebuilt on selection. Keep keyboard focus inside the current view.
      if (!button.isConnected) find('[role="tabpanel"]:not([hidden])').focus();
    }
    if (button.dataset.step) {
      const ids = button.dataset.picker === 'control' ? controls : threats;
      const step = Number(button.dataset.step), i = ids.indexOf(selection);
      const index = i < 0 ? (step > 0 ? 0 : ids.length - 1) : (i + step + ids.length) % ids.length;
      navigate(ids[index]);
    }
    if (button.dataset.guideControl) {
      event.preventDefault();
      const heading = headings.get(button.dataset.guideControl);
      window.setGuideView('full');
      history.pushState(null, '', '#' + heading.id);
      syncLocation();
      heading.tabIndex = -1;
      heading.focus();
      heading.scrollIntoView({block: 'center'});
    }
  });
  find('#tm-all').addEventListener('click', () => navigate(''));
  find('#tm-zoom').addEventListener('click', event => {
    const enlarged = find('.tm-canvas').classList.toggle('tm-enlarged');
    event.currentTarget.setAttribute('aria-pressed', String(enlarged));
    event.currentTarget.textContent = enlarged ? 'Fit diagram' : 'Enlarge diagram';
  });
  find('#tm-close').addEventListener('click', closeModel);
  dialog.addEventListener('keydown', event => {
    if (event.key !== 'Tab') return;
    const targets = [...dialog.querySelectorAll('button, select, a[href], summary, [tabindex]')]
      .filter(el => el.tabIndex >= 0 && el.getClientRects().length);
    const first = targets[0], last = targets[targets.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });
  dialog.addEventListener('cancel', event => { event.preventDefault(); closeModel(); });
  openButton.addEventListener('click', () => { opener = openButton; navigate(''); });
  window.addEventListener('popstate', syncLocation);
  window.addEventListener('hashchange', syncLocation);
  buildMatrix();
  openButton.hidden = false;
  // Apply direct pack fragments after the guide initializes its full/cheat preference.
  if (document.readyState === 'complete') syncLocation();
  else document.addEventListener('DOMContentLoaded', syncLocation, {once: true});
})();
