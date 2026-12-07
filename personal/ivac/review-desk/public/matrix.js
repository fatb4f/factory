// Only render the supplied projection. Class selection and arithmetic stay upstream.
function showView() {
  const matrix = $('view').value === 'matrix';
  $('matrix').hidden = !matrix;
  $('browser').hidden = matrix;
  setNotice('');
  if (!matrix) filter(true);
}

function cite(citation) {
  const details = make('details');
  details.append(
    make('summary', citation.locator),
    make('blockquote', citation.exactText),
    make('small', citation.sourceVersion + ' · characters ' + citation.start + '–' + citation.end),
  );
  return details;
}

function recordButton(id, role) {
  const record = state.byId.get(id);
  const b = make('button', undefined, 'source');
  b.append(
    make(
      'span',
      [role || record.section, record.date, plainStatus(record.status)].filter(Boolean).join(' · '),
    ),
    make('strong', record.title),
  );
  b.onclick = () => detail(record);
  return b;
}

function renderPath(path) {
  const el = make('details', undefined, 'path');
  const summary = make('summary', path.label + ' · ' + path.alternativeID);
  summary.append(make('span', path.gaps.length ? 'Needs review' : 'Candidate', 'pill'));
  el.append(summary, cite(path.citation), definition([['Schedule percentage', path.percentage]]));
  if (path.applicability) {
    el.append(
      make('p', 'Applicability · ' + path.applicability.state + ' — ' + path.applicability.rationale),
    );
    el.append(
      make(
        'p',
        'Assessment by ' +
          path.evaluator +
          ' · Causation ' +
          path.causation.state +
          ' — ' +
          path.causation.rationale,
      ),
    );
  }
  for (const c of path.criteria) {
    const item = make('div', undefined, 'criterion');
    item.append(
      make('span', plainStatus(c.disposition), 'pill ' + c.disposition),
      make('h4', c.citation.exactText),
      cite(c.citation),
    );
    if (c.rationale) item.append(make('p', c.rationale));
    if (c.findings?.length)
      item.append(make('small', 'Finding references · ' + c.findings.map((f) => f.id).join(', ')));
    for (const reason of c.missing) item.append(make('p', reason, 'gap'));
    for (const [field, label] of [
      ['supporting', 'Support'],
      ['contrary', 'Contrary'],
      ['context', 'Context'],
    ]) {
      for (const id of c[field]) item.append(recordButton(id, label));
    }
    el.append(item);
  }
  for (const gap of path.gaps) el.append(make('p', gap, 'gap'));
  return el;
}

function renderUnit(unit) {
  const el = make('details', undefined, 'unit');
  const summary = make('summary');
  const e = unit.evaluation;
  const outcome = unit.referenceOnly
    ? 'Reference only'
    : e
      ? e.candidateClasses.length
        ? 'Candidate · ' + e.candidateClasses.join(', ')
        : 'Abstained'
      : 'Rating ' + unit.rating + ' · ' + unit.applicability;
  summary.append(
    make('strong', unit.label),
    make('span', outcome, 'pill'),
    make('span', unit.links.length + ' linked', 'meta'),
  );
  el.append(summary);
  const content = make('div', undefined, 'content');
  content.append(cite(unit.citation));
  for (const rule of unit.evaluationRules || []) content.append(cite(rule));
  if (unit.referenceOnly) {
    content.append(make('p', 'Applicability unresolved. No case assessment.'));
    el.append(content);
    return el;
  }
  const reported = unit.links.flatMap((id) => {
    const record = state.byId.get(id);
    const fields = new Map(record.fields || []);
    return (fields.get('Statements') || []).map((statement) => {
      const reportedClass = statement.reportedClass;
      const value = reportedClass.state === 'recorded' ? reportedClass.label : 'Unknown';
      const b = make(
        'button',
        plainStatus(fields.get('Record type')) + ' · Reported class ' + value,
        'related',
      );
      b.onclick = () => detail(record);
      return b;
    });
  });
  if (reported.length) content.append(make('h3', 'Reported assessments'), ...reported);
  if (e) {
    content.append(make('h3', 'Class evaluation'));
    if (e.abstentionReason) content.append(make('p', e.abstentionReason, 'gap'));
    for (const path of e.paths) content.append(renderPath(path));
  } else {
    content.append(make('p', unit.rationale));
  }
  content.append(make('h3', 'Evidence and assessments'));
  for (const id of unit.links) content.append(recordButton(id));
  if (!unit.links.length) content.append(make('p', 'No linked evidence in this snapshot.'));
  el.append(content);
  return el;
}

function renderMatrix(pack) {
  const d = pack.desk;
  for (const id of ['basis', 'units', 'calculation']) $(id).replaceChildren();
  $('instrument').textContent = d ? d.instrument + ' · ' + d.sourceVersion : 'Coverage gap';
  $('stamp').textContent = !d
    ? 'Legacy snapshot'
    : d.usage === 'synthetic-test'
      ? 'Invented example'
      : d.usage === 'reference-only'
        ? 'Reference only'
        : 'Imported reading copy';
  $('first').parentElement.hidden = !d;
  if (!d) {
    const b = make('button', 'Open Collections Browser');
    b.onclick = () => {
      $('view').value = '';
      showView();
    };
    $('basis').append(
      make('p', 'This snapshot has no verified legal-unit links. Class evaluation is unavailable.'),
      b,
    );
    return;
  }
  const basis = make('details');
  basis.append(
    make('summary', 'Legal basis · ' + d.review + ' · as of ' + d.asOf),
    cite(d.governingProvision),
    make(
      'p',
      !d.effective.from
        ? 'Case applicability unresolved.'
        : 'Effective from ' +
            d.effective.from +
            (d.effective.until ? ' until ' + d.effective.until : ' · end ' + d.effective.end),
    ),
    make('p', d.coverage),
    ...d.gaps.map((g) => make('p', g, 'gap')),
    definition([['Snapshot', d.snapshot]]),
  );
  $('basis').append(
    basis,
    make(
      'p',
      d.usage === 'reference-only'
        ? d.coverage
        : 'Analytical candidates only. Clinical findings and IVAC decisions remain separate.',
      'meta',
    ),
  );
  const groups = {};
  const search = make('input');
  search.type = 'search';
  search.placeholder = 'Find a unit or phrase in the legal text';
  search.setAttribute('aria-label', search.placeholder);
  const empty = make('p', 'No matching entries.');
  empty.hidden = true;
  $('units').append(search, empty);
  search.oninput = () => {
    const term = norm(search.value.trim());
    for (const group of Object.values(groups)) {
      const entries = [...group.querySelectorAll('.unit')];
      for (const entry of entries) entry.hidden = !norm(entry.textContent).includes(term);
      if (!group.hidden) empty.hidden = !entries.length || entries.some((entry) => !entry.hidden);
    }
  };
  for (const [schedule, id] of [
    ['I', 'first'],
    ['II', 'second'],
  ]) {
    const group = make('div');
    const units = d.units.filter((u) => u.schedule === schedule);
    group.append(
      make('h2', schedule === 'I' ? 'Permanent functional and esthetic impairments' : 'Bodily injuries'),
    );
    if (!units.length)
      group.append(
        make('p', 'No entries supplied for this schedule. Applicability is unresolved.', 'gap'),
      );
    for (const unit of units) group.append(renderUnit(unit));
    groups[schedule] = group;
    $('units').append(group);
    $(id).onclick = () => {
      for (const [key, button] of [
        ['I', 'first'],
        ['II', 'second'],
      ]) {
        groups[key].hidden = schedule !== key;
        $(button).setAttribute('aria-pressed', String(schedule === key));
      }
      search.value = '';
      search.oninput();
    };
  }
  $('first').click();
  const calc = make('details');
  calc.append(
    make('summary', 'Percentage and lump sum · ' + plainStatus(d.calculation.state)),
    make('p', d.calculation.reason || 'Illustrative calculation only. No award determined.'),
    definition(Object.entries(d.calculation)),
  );
  $('calculation').append(calc);
}
