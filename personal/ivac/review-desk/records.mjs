const sections = {
  visit: ['Documents', 'Review questions'],
  recent: ['Timeline'],
  function: ['Daily functioning', 'Observations'],
  assessments: ['Case records', 'Assessment comparisons', 'Workbench statements'],
  sources: ['Source passages', 'Disclosure pages', 'Provenance'],
  research: ['Case topics', 'Research', 'Provisions'],
};
const labels = {
  visit: 'Appointment brief and questions',
  recent: 'Recent timeline',
  function: 'Daily functioning',
  assessments: 'IVAC assessments and decisions',
  sources: 'Source evidence',
  research: 'Research and provisions',
};
function flatten(value) {
  if (Array.isArray(value)) return value.map(flatten).join(' ');
  if (value && typeof value === 'object') return Object.values(value).map(flatten).join(' ');
  return String(value ?? '');
}
function normalized(value) {
  return flatten(value).normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
}
function viewRows(pack, key) {
  let rows = (sections[key] || []).flatMap((name) =>
    (pack.sections[name] || []).map((row) => ({ ...row, section: name })),
  );
  if (key === 'visit')
    rows = rows.filter((r) => r.section !== 'Documents' || r.status === 'Appointment copy');
  if (key === 'recent') {
    const dated = rows
      .filter((r) => /^\d{4}-\d\d-\d\d$/.test(r.sort || ''))
      .sort((a, b) => b.sort.localeCompare(a.sort));
    rows = dated.slice(0, 20);
  }
  return rows;
}
function searchRecords(pack, query, section, limit = 12) {
  const tokens = normalized(query)
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean);
  if (!tokens.length) return [];
  const hits = [];
  for (const [collection, rows] of Object.entries(pack.sections)) {
    if (section && section !== collection) continue;
    for (const row of rows) {
      const title = normalized([row.title, row.id]);
      const content = normalized([row.title, row.id, row.description, row.date, row.status, row.fields]);
      if (tokens.every((word) => content.includes(word)))
        hits.push({ row, collection, score: tokens.filter((word) => title.includes(word)).length });
    }
  }
  return hits
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((h) => ({
      id: h.row.id,
      title: h.row.title,
      collection: h.collection,
      date: h.row.date,
      status: h.row.status,
    }));
}

// Legacy collections remain readable. A legal projection must be self-contained.
function validMatrix(pack, ids) {
  if (
    Object.values(pack.sections).some((rows) =>
      rows.some(
        (row) => !Array.isArray(row.links ?? []) || (row.links ?? []).some((id) => !ids.has(id)),
      ),
    )
  )
    return false;
  if (!Object.hasOwn(pack, 'desk')) return true;
  const d = pack.desk;
  if (
    d?.version !== 'ivac.desk/v1' ||
    d.asOf !== pack.asOf ||
    !Array.isArray(d.units) ||
    !d.governingProvision ||
    !d.effective ||
    !d.snapshot ||
    !Array.isArray(d.gaps) ||
    d.calculation?.adjudication !== 'not-determined' ||
    (d.usage !== 'synthetic-test' && (d.calculation.state !== 'unresolved' || 'amount' in d.calculation))
  )
    return false;
  const rows = new Map(
    Object.values(pack.sections)
      .flat()
      .map((r) => [r.id, r]),
  );
  if (!['synthetic-test', 'private-assessment', 'reference-only'].includes(d.usage)) return false;
  if (d.usage !== 'reference-only' && !/^sha256:[a-f0-9]{64}$/.test(d.inputDigest)) return false;
  return d.units.every((u) => {
    if (!u?.citation || !Array.isArray(u.links) || u.links.some((id) => !ids.has(id))) return false;
    if (u.referenceOnly)
      return (
        d.usage === 'reference-only' &&
        !u.evaluation &&
        !u.links.length &&
        u.citation.sourceVersion === d.sourceVersion
      );
    if (
      d.usage === 'reference-only' ||
      u.links.some((id) => {
        const scope = rows.get(id)?.scope;
        return (
          !scope ||
          scope.unitID !== u.id ||
          scope.schedule !== u.schedule ||
          scope.snapshotID !== d.snapshot.id ||
          scope.sourceVersion !== d.sourceVersion
        );
      })
    )
      return false;
    if (u.schedule === 'II') return !u.evaluation && typeof u.rating === 'string';
    const e = u.evaluation;
    return (
      u.schedule === 'I' &&
      u.citation.sourceVersion === d.sourceVersion &&
      e?.adjudication === 'not-determined' &&
      Array.isArray(e.candidateClasses) &&
      Array.isArray(e.paths) &&
      e.paths.every(
        (p) =>
          p?.citation?.sourceVersion === d.sourceVersion &&
          Array.isArray(p.gaps) &&
          Array.isArray(p.criteria) &&
          p.criteria.every(
            (c) =>
              c?.citation?.sourceVersion === d.sourceVersion &&
              Array.isArray(c.missing) &&
              ['supporting', 'contrary', 'context'].every(
                (k) =>
                  Array.isArray(c[k]) &&
                  c[k].every((id) => {
                    const t = rows.get(id)?.scope?.target;
                    return (
                      u.links.includes(id) &&
                      t?.classID === p.classID &&
                      t.alternativeID === p.alternativeID &&
                      t.criterionID === c.id
                    );
                  }),
              ),
          ),
      )
    );
  });
}
