"""Offline qualification only. Run from the repository root with full Git history."""
import hashlib
import io
import json
import platform
import resource
import statistics
import subprocess
import sys
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import duckdb
import ibis
import pyarrow as pa
import pyarrow.parquet as pq

from runtime import ibis_adapter as adapter, marimo_adapter
from scripts import landscape_baselines as seals
import landscape_source_sample as sampler

RUN = '20261209T182254Z'
SCOPE = 'docs-as-code'
PATH = f'{seals.STORE}/runs/{RUN}/evidence.json'
AUTH = 'contracts/workers/upstream-monitor/profiles_oss_landscapes/contract.cue'


def digest(raw):
    return 'sha256:' + hashlib.sha256(raw).hexdigest()


def encoded(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def check(value, message):
    if not value:
        raise ValueError(message)


def rejected(call, errors):
    try:
        call()
    except errors:
        return
    raise ValueError('negative fixture accepted')


def vet(obj, name):
    seals.vet('./contracts/state', '#' + name, obj, Path.cwd())


def interchange(db):
    stamp = datetime.fromisoformat('2026-11-01T01:30:00.123456-04:00')
    schema = pa.schema([('amount', pa.decimal128(18, 4)), ('ts', pa.timestamp('us', 'America/Toronto')),
                        ('nested', pa.list_(pa.struct([('v', pa.int64())])))])
    table = pa.Table.from_pylist([dict(amount=Decimal('123.4500'), ts=stamp, nested=[{'v': 1}, {'v': None}]),
                                  dict(amount=None, ts=None, nested=[]), dict(nested=None)], schema=schema)
    buf = io.BytesIO()
    pq.write_table(table, buf, store_schema=True)
    restored = pq.read_table(pa.BufferReader(buf.getvalue()))
    check(table.equals(restored), 'Parquet round trip')
    out = db.create_table('edge', restored).to_pyarrow()
    check(out['amount'].equals(table['amount']) and out['nested'].equals(table['nested']), 'nested/decimal')
    check(out['ts'].cast(pa.int64()).equals(table['ts'].cast(pa.int64())), 'instant')
    return out.schema.field('ts').type.tz


def replay(n):
    tip = seals.git('rev-parse', 'HEAD').decode().strip()
    publication = next(p for p in seals.publications(tip)
                       if seals.decode(seals.read(p, seals.POINTER))['run_id'] == RUN)
    evidence = seals.verify(publication, tip)
    raw = seals.read(tip, PATH)
    identity = digest(raw)
    result = evidence['results'][SCOPE]
    check(result['status'] == 'baseline', 'scope incomplete')
    observations = result['observations']
    sources = result['registration']['sources']
    check(len(observations) == 9 and len(sources) == 3, 'fixture changed')
    basis = [identity, PATH, RUN, SCOPE, evidence['authority_revision'], f'repeat={n}']
    grain = dict(keys=['replica', 'source', 'channel'], unit='scope-channel occurrence')
    rows = [dict(replica=i, source=o['source'], channel=o['channel'], version=o.get('version'))
            for i in range(n) for o in observations]
    dimension = [dict(url=url, ordinal=i) for i, url in enumerate(sources)]
    facts = pa.Table.from_pylist(rows)
    dim = pa.Table.from_pylist(dimension)

    def ref(name, data):
        return dict(id=name, snapshotDigest=digest(encoded(data)), provenance=basis,
                    admissibility=dict(state='admitted', authority=AUTH, basis=basis))

    left, right = ref('samples', rows), ref('registry', dimension)
    steps = [dict(kind='join', joinType='inner', right=right, on=[dict(left='source', right='url')]),
             dict(kind='group', keys=['ordinal']),
             dict(kind='aggregate', measures=[dict(id='samples', op='count'),
                                              dict(id='versions', op='count', field='version')]),
             dict(kind='order', by=[dict(field='ordinal', direction='asc')])]
    api = 'factory.analytics-ir/v1'
    request = dict(apiVersion=api, kind='AnalyticalRequest', id='sample-counts', source=left,
                   grain=grain, operations=steps)
    plan = dict(apiVersion=api, kind='RelationalPlan', id='counts-by-source', request=request,
                steps=steps, outputGrain=dict(keys=['ordinal'], unit='registered source'),
                provenance=dict(authority=AUTH, basis=basis))
    vet(plan, 'RelationalPlan')
    db = ibis.duckdb.connect(threads=1)
    try:
        tables = {'samples': db.create_table('samples', facts),
                  'registry': db.create_table('registry', dim)}

        def lower(candidate):
            return adapter.lower_relational_plan(candidate, tables, upstream_node=identity).expression

        expr = lower(plan)
        expected = [dict(ordinal=i, samples=3*n, versions=n*sum(
            o.get('version') is not None for o in observations if o['source'] == url))
                    for i, url in enumerate(sources)]
        elapsed = []
        for rep in range(6):
            start = time.perf_counter_ns()
            output = expr.to_pyarrow()
            duration = (time.perf_counter_ns() - start) / 1e6
            if rep:
                elapsed.append(round(duration, 3))
            check(output.to_pylist() == expected, 'aggregate, nulls or order')
            check(output.schema == pa.schema([(k, pa.int64()) for k in expected[0]]), 'schema')
        if n == 1:
            adversarial(plan, lower, evidence, raw, identity)
            presentation(expected, identity, basis + [digest(encoded(plan))])
        return dict(duckTimezone=interchange(db), repeats=n, inputRows=len(rows), inputArrowBytes=facts.nbytes + dim.nbytes,
                    plan=digest(encoded(plan)), native=identity, output=expected,
                    ms=elapsed, medianMs=statistics.median(elapsed),
                    peakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    finally:
        db.disconnect()


def presentation(expected, identity, provenance):
    rows = [dict(id=str(r['ordinal']), cells=[dict(field=k, value=v) for k, v in r.items()])
            for r in expected]
    view = dict(apiVersion='factory.workbook/v1', kind='ProjectionResult', viewID='sample-counts',
                snapshot=identity, subject=dict(authority=dict(id='oss-landscapes', contract=AUTH),
                                                subject=SCOPE), presentation='table', nodes=[],
                edges=[], rows=rows, points=[], provenance=provenance)
    vet(view, 'ProjectionResult')
    for ids in ([], ['1'], ['2', '0']):
        saved = encoded(dict(row_ids=ids))
        replayed = marimo_adapter.filter_projection(json.loads(encoded(view)), **json.loads(saved))
        vet(replayed, 'ProjectionResult')
        rendered = marimo_adapter.render_table(replayed)
        check(rendered['metadata'] == {k: view[k] for k in ('snapshot', 'subject', 'provenance')},
              'lost provenance')
        check(rendered['records'] == [dict(_id=str(i), **r) for i, r in enumerate(expected)
                                      if str(i) in ids], 'table differs')


def adversarial(plan, lower, evidence, raw, identity):
    for step in (dict(kind='join', joinType='inner', right=plan['steps'][0]['right'],
                      on=[dict(left='invented', right='url')]),
                 dict(kind='derive', expressions=[dict(id='guess', expression='eval(x)', basis=['AI'])])):
        candidate = json.loads(encoded(plan))
        candidate['steps'] = candidate['request']['operations'] = [step]
        vet(candidate, 'RelationalPlan')
        rejected(lambda: lower(candidate), (adapter.IbisExpressionError, ibis.common.exceptions.IbisError,
                                            KeyError, AttributeError))
    rejected(lambda: pa.Table.from_pylist([{'id': 1}, {'id': 'x'}],
                                          schema=pa.schema([('id', pa.int64())])), pa.ArrowInvalid)
    sources = evidence['schedule']['landscapes'][SCOPE]['sources']
    with patch.object(sampler, 'acquire_schedule', return_value={'landscapes': {
            k: {'sources': sources} for k in ('a', 'b')}}), patch.object(
            sampler, 'sample', side_effect=lambda url: url) as sample:
        for _ in range(2):
            with patch('sys.stdout', new_callable=io.StringIO) as buf:
                sampler.main()
                check(json.loads(buf.getvalue()) == sorted(sources), 'source reuse')
        check(sample.call_count == 2 * len(sources), 'retry count')

    # Each retry is an independent acquisition. Delivery here is a policy oracle only.
    prior = {}
    history = []
    for i, status in enumerate(('baseline', 'unchanged', 'coverage_gap', 'changed')):
        row = dict(registration=evidence['results'][SCOPE]['registration'], status=status)
        if status in ('changed', 'unchanged'):
            row['baselineRun'] = prior[SCOPE]['run']
        seals.advance(prior, dict(run_id=str(i), results={SCOPE: row}))
        quiet = (status == 'unchanged' and evidence['schedule']['task']['scheduledNotification']
                 ['onNoChange'] == 'suppress')
        history.append((prior[SCOPE]['run'], quiet))
    check(history == [('0', False), ('1', True), ('1', False), ('3', False)], 'history')

    # Explicit test oracle for an unavailable remote. Never run a remote query.
    def fallback(available, allowed):
        try:
            raise TimeoutError('injected')
        except TimeoutError:
            if not allowed or available is None or digest(available) != identity:
                return 'gap'
            check(seals.decode(available) == evidence, 'cache changed')
            return lower(plan).to_pyarrow().num_rows
    for data, allowed, want in [(raw, True, 3), (raw + b' ', True, 'gap'),
                                (None, True, 'gap'), (raw, False, 'gap')]:
        check(fallback(data, allowed) == want, 'recovery decision')


if __name__ == '__main__':
    if len(sys.argv) == 2:
        print(json.dumps(replay(int(sys.argv[1])), sort_keys=True))
    else:
        print(platform.python_version(), ibis.__version__, duckdb.__version__, pa.__version__, flush=True)
        for size in (1, 1000, 25000):
            subprocess.run([sys.executable, __file__, str(size)], check=True)
