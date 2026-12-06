'use strict';
const $ = (id) => document.getElementById(id);
const make = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
const norm = (s) =>
  String(s)
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
const state = {
  pack: null,
  section: 'Timeline',
  rows: [],
  byId: new Map(),
  limit: 35,
  selection: null,
  active: null,
};
const setNotice = (msg) => {
  $('notice').textContent = msg;
};
const years = (r) => [...new Set(String(r.date || r.sort || '').match(/\b(?:19|20)\d{2}\b/g) || [])];
function fieldText(value) {
  if (Array.isArray(value)) return value.map(fieldText).join(' ');
  if (value && typeof value === 'object')
    return Object.entries(value)
      .map(([k, v]) => k + ' ' + fieldText(v))
      .join(' ');
  return value == null ? '' : String(value);
}
function setOptions(select, items, label, prior = '') {
  select.replaceChildren(new Option(label, ''));
  for (const s of items) select.add(new Option(s, s));
  select.value = items.includes(prior) ? prior : '';
}
function plainStatus(s) {
  return s.replaceAll('_', ' ').replaceAll('-', ' ');
}
function indexPack(pack) {
  if (pack?.format !== 'review-desk/1' || !pack.sections || typeof pack.label !== 'string')
    throw Error('Choose a Review Desk JSON export.');
  const records = [];
  const byId = new Map();
  for (const [section, rows] of Object.entries(pack.sections)) {
    if (!Array.isArray(rows)) throw Error('Invalid collection.');
    for (const row of rows) {
      if (typeof row.id !== 'string' || typeof row.title !== 'string' || byId.has(row.id))
        throw Error('Invalid or duplicate record.');
      const r = { ...row, section, years: years(row) };
      r.search = norm(
        [r.id, r.title, r.date, r.status, r.description, fieldText(r.fields), fieldText(r.links)].join(
          ' ',
        ),
      );
      records.push(r);
      byId.set(r.id, r);
    }
  }
  if (!validMatrix(pack, new Set(byId.keys())))
    throw Error('The legal projection has invalid or missing links.');
  return { records, byId };
}
function usePack(pack) {
  const { records, byId } = indexPack(pack);
  state.pack = pack;
  state.rows = records;
  state.byId = byId;
  if (!Object.hasOwn(pack.sections, state.section)) state.section = Object.keys(pack.sections)[0];
  $('collection').replaceChildren();
  for (const [name, items] of Object.entries(pack.sections)) {
    $('collection').add(new Option(name + ' (' + items.length + ')', name));
  }
  $('collection').value = state.section || '';
  $('view').replaceChildren(
    new Option('Sequela Matrix', 'matrix'),
    new Option('Collections Browser', ''),
  );
  for (const [key, label] of Object.entries(labels)) {
    if (viewRows(pack, key).length) $('view').add(new Option(label, key));
  }
  $('view').onchange = () => {
    resetFilters();
    showView();
  };
  resetFilters();
  renderMatrix(pack);
  showView();
}
function resetFilters() {
  state.limit = 35;
  $('q').value = '';
  $('global').checked = false;
  $('year').value = '';
  $('status').value = '';
}
function selectCollection(name) {
  $('view').value = '';
  state.section = name;
  resetFilters();
  showView();
}
function filter(refreshOptions = false) {
  if (!state.pack || $('view').value === 'matrix') return;
  const all = $('global').checked,
    view = $('view').value,
    records = all
      ? state.rows
      : view
        ? viewRows(state.pack, view).map((r) => state.byId.get(r.id))
        : state.rows.filter((r) => r.section === state.section);
  if (refreshOptions) {
    setOptions(
      $('year'),
      [...new Set(records.flatMap((r) => r.years))].sort().reverse(),
      'All years',
      $('year').value,
    );
    setOptions(
      $('status'),
      [...new Set(records.map((r) => r.status).filter(Boolean))].sort(),
      'All statuses',
      $('status').value,
    );
  }
  $('collection').value = state.section || '';
  $('heading').textContent = all ? 'All collections' : view ? labels[view] : state.section;
  const tokens = norm($('q').value).trim().split(/\s+/).filter(Boolean);
  const yr = $('year').value,
    st = $('status').value;
  const matches = records.filter(
    (r) =>
      (!yr || r.years.includes(yr)) &&
      (!st || st === r.status) &&
      tokens.every((t) => r.search.includes(t)),
  );
  if (!all && !view && state.section === 'Timeline')
    matches.sort((a, b) => (b.sort || '').localeCompare(a.sort || ''));
  $('count').textContent =
    matches.length.toLocaleString() + ' ' + (matches.length === 1 ? 'record' : 'records');
  setNotice(matches.length ? '' : 'No records match these filters.');
  $('rows').replaceChildren();
  for (const r of matches.slice(0, state.limit)) {
    const b = make('button', undefined, 'row');
    const meta = make('span', undefined, 'meta');
    if (all || view) meta.append(make('span', r.section));
    if (r.date) meta.append(make('span', r.date));
    if (r.status) meta.append(make('span', plainStatus(r.status)));
    b.append(meta, make('span', r.title, 'row-title'));
    b.onclick = () => detail(r);
    $('rows').append(b);
  }
  $('more').hidden = matches.length <= state.limit;
}
function valueNode(v) {
  if (v === null || v === undefined || v === '') return make('span', 'Unknown / unrecorded');
  if (Array.isArray(v)) {
    const list = make('ul');
    for (const x of v) {
      const li = make('li');
      li.append(valueNode(x));
      list.append(li);
    }
    return list;
  }
  if (typeof v === 'object') {
    return definition(Object.entries(v));
  }
  return make('span', String(v));
}
function definition(pairs) {
  const dl = make('dl');
  for (const [k, v] of pairs) {
    dl.append(make('dt', String(k)));
    const dd = make('dd');
    dd.append(valueNode(v));
    dl.append(dd);
  }
  return dl;
}
let pdfURL = null;
$('detail').onclose = () => {
  if (pdfURL) URL.revokeObjectURL(pdfURL);
  pdfURL = null;
};
function detail(r) {
  const body = $('detail-body');
  body.replaceChildren();
  $('detail-title').textContent = r.title;
  $('detail-collection').textContent = r.section + ' · ' + state.pack.label;
  if (r.status || r.date) body.append(make('p', [r.date, r.status].filter(Boolean).join(' · '), 'meta'));
  if (r.description) body.append(make('p', r.description));
  if (r.document) {
    const [name, page] = r.document,
      encoded = state.pack.documents?.[name];
    if (encoded) {
      if (pdfURL) URL.revokeObjectURL(pdfURL);
      const bytes = Uint8Array.from(atob(encoded), (c) => c.charCodeAt(0));
      pdfURL = URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' }));
      const a = make('a', 'Open PDF' + (page > 1 ? ' at page ' + page : ''));
      a.href = pdfURL + '#page=' + Number(page);
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      body.append(a);
    }
  }
  if (r.fields?.length) body.append(definition(r.fields));
  for (const [title, href] of r.urls || []) {
    try {
      if (new URL(href).protocol !== 'https:') continue;
    } catch {
      continue;
    }
    const a = make('a', title);
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    body.append(a);
  }
  if (r.links?.length) {
    body.append(make('h3', 'Related records'));
    for (const id of r.links) {
      const item = state.byId.get(id);
      if (!item) continue;
      const b = make('button', item.title, 'related');
      b.onclick = () => detail(item);
      body.append(b);
    }
  }
  if (!$('detail').open) $('detail').showModal();
  $('detail').scrollTop = 0;
}
$('collection').onchange = (e) => selectCollection(e.target.value);
$('q').oninput = () => {
  state.limit = 35;
  filter();
};
$('global').onchange = () => {
  if ($('global').checked) $('view').value = '';
  state.limit = 35;
  filter(true);
};
$('year').onchange = $('status').onchange = () => {
  state.limit = 35;
  filter();
};
$('reset').onclick = () => selectCollection(state.section);
$('more').onclick = () => {
  state.limit += 35;
  filter();
};
$('close').onclick = () => $('detail').close();
$('detail').onclick = (e) => {
  if (e.target === $('detail')) $('detail').close();
};
