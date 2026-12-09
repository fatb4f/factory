"""Append acquisition-only supplements to a caller-authorized private workbench."""
from copy import deepcopy

import ibis
import pyarrow as pa

import ivac_regulatory as regulatory
import ivac_workbench as workbench
from personal.ivac.workbench.generated.transitions import TransitionReport, TransitionRow


def digest(value):
    return regulatory.digest(regulatory.exact_json(value).encode())


def append(base, history, supplement, *, bindings):
    """Verify the full chain, returning detached history and the latest projection.

    The caller supplies the trusted base, accepted prefix and file bindings.
    No files are written. The digest commits to the preceding link recursively.
    """
    base = deepcopy(base)
    chain = deepcopy([*history, supplement])
    workbench.verify(base, **bindings)
    snapshots = base['snapshots']
    head = max(snapshots.values(), key=lambda s: s['ordinal'])
    if sum(s['ordinal'] == head['ordinal'] for s in snapshots.values()) != 1:
        raise ValueError('ambiguous snapshot head')
    seen = set(snapshots)
    anchors = set(base['anchors'])
    reports = set()
    previous = digest(base)
    for link in chain:
        workbench.cue_validate(link, '#TransitionSupplement')
        current = link['snapshot']
        if (link['previousDigest'] != previous or current['id'] in seen
                or current['caseID'] != base['caseID']
                or current['previousSnapshotID'] != head['id']
                or current['ordinal'] != head['ordinal'] + 1):
            raise ValueError('invalid supplement lineage')
        if anchors.intersection(link['anchors']):
            raise ValueError('anchor identity reused')
        workbench.verify_anchors(link['anchors'], bindings['evidence_paths'],
                                 bindings['anchor_text_paths'])
        anchors.update(link['anchors'])
        for report in link['reports']:
            if report['id'] in reports:
                raise ValueError('report identity reused')
            reports.add(report['id'])
        seen.add(current['id'])
        previous, head = digest(link), current
    return chain, _project(chain[-1], previous)


def _project(link, fingerprint):
    rows = []
    for position, report in enumerate(link['reports']):
        native = TransitionReport.model_validate(report).model_dump(mode='json', exclude_unset=True)
        if native != report:
            raise ValueError('lossy report transport')
        row = TransitionRow(snapshotID=link['snapshot']['id'], snapshotDigest=fingerprint,
                            position=position, reportID=report['id'], episodeID=report['episodeID'],
                            semanticAdmission=link['semanticAdmission'],
                            reportJSON=regulatory.exact_json(native))
        rows.append(row.model_dump(mode='json'))
    source = {'id': 'transitions', 'snapshotDigest': fingerprint, 'provenance': [fingerprint],
              'admissibility': {'state': 'admitted', 'authority': 'private-diagnostic-execution-only',
                                'basis': ['does-not-admit-clinical-or-legal-facts']}}
    grain = {'keys': ['snapshotID', 'reportID'], 'unit': 'unadmitted-source-observation'}
    steps = [{'kind': 'order', 'by': [{'field': 'position', 'direction': 'asc'}]}]
    request = {'apiVersion': 'factory.analytics-ir/v1', 'kind': 'AnalyticalRequest',
               'id': 'ivac-transition-reports', 'source': source, 'grain': grain, 'operations': steps}
    plan = {'apiVersion': request['apiVersion'], 'kind': 'RelationalPlan', 'id': request['id'],
            'request': request, 'steps': steps, 'outputGrain': grain,
            'provenance': {'authority': 'contracts/personal/ivac/workbench/transitions.cue',
                           'basis': ['private-diagnostic-projection']}}
    con = ibis.duckdb.connect()
    try:
        table = con.create_table('transitions', pa.Table.from_pylist(rows))
        result = workbench.execute_plan(plan, {'transitions': table}).expression.to_pyarrow().to_pylist()
        if result != rows:
            raise ValueError('lossy transition projection')
        return result
    finally:
        con.disconnect()
