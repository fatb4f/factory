#!/usr/bin/env python3
"""Load a private review profile through canonical CUE and generated Pydantic types.

Run `python scripts/ivac_review_profile.py validate PROFILE.json` to validate it.
Add `--json` to print the complete round-tripped document.
Use `trace PROFILE.json LOOP_ID` to print the selected loop and its cited evidence.
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from ivac_workbench import cue_validate
from personal.ivac.workbench.generated.review_profile import ReviewProfileTransport


def validate_profile(value: dict) -> ReviewProfileTransport:
    """Check the complete instance, including cross-record CUE constraints."""
    cue_validate(value, '#ReviewEvidenceProfile')
    profile = ReviewProfileTransport.model_validate(value)
    if profile.model_dump(mode='json', by_alias=True, exclude_unset=True) != value:
        raise ValueError('generated review profile changed the input during validation')
    return profile


def _unique_object(pairs: list[tuple]) -> dict:
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f'duplicate JSON key: {key!r}')
        value[key] = item
    return value


def load_profile(path: Path) -> ReviewProfileTransport:
    """Read JSON without dropping conflicting keys, then validate its full graph."""
    with Path(path).open(encoding='utf-8') as source:
        value = json.load(source, object_pairs_hook=_unique_object)
    return validate_profile(value)


def trace_loop(profile: ReviewProfileTransport, loop_id: str) -> dict:
    """Trace a loop in a CUE-validated profile, keeping shared source origins intact."""
    if loop_id not in profile.loops:
        raise ValueError(f'unknown loop ID: {loop_id!r}')
    loop = profile.loops[loop_id]
    steps = []
    observations = {}

    def include_observations(ids: list[str]) -> None:
        for key in ids:
            if key in observations:
                continue
            record = profile.observations[key]
            source = profile.sources[record.sourceID.root]
            observations[key] = {
                **record.model_dump(mode='json', exclude_unset=True),
                'source': source.model_dump(mode='json', exclude_unset=True),
            }

    for edge_id in loop.edgeIDs:
        edge = profile.edges[edge_id.root]
        step = edge.model_dump(mode='json', by_alias=True, exclude_unset=True)
        include_observations(step['observationIDs'])
        include_observations(step.get('contraryIDs', []))
        for endpoint in ('from', 'to'):
            claim_id = step[endpoint]
            claim = profile.claims[claim_id].model_dump(mode='json', exclude_unset=True)
            include_observations(claim['supportIDs'])
            include_observations(claim.get('contraryIDs', []))
            step[endpoint] = {'id': claim_id, **claim}
        steps.append({'edgeID': edge_id.root, **step})

    return {
        'loopID': loop_id,
        'challenge': loop.challenge,
        'snapshot': profile.snapshot.model_dump(mode='json'),
        'adjudication': profile.adjudication,
        'steps': steps,
        'observations': observations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    validate = commands.add_parser('validate', help='validate one complete review profile')
    validate.add_argument('profile', type=Path, metavar='PROFILE.json')
    validate.add_argument('--json', action='store_true', help='print the complete validated profile')
    trace = commands.add_parser('trace', help='print one candidate loop and its cited evidence as JSON')
    trace.add_argument('profile', type=Path, metavar='PROFILE.json')
    trace.add_argument('loop_id', metavar='LOOP_ID')
    args = parser.parse_args()
    try:
        profile = load_profile(args.profile)
        if args.command == 'trace':
            print(json.dumps(trace_loop(profile, args.loop_id), ensure_ascii=False, indent=2))
        elif args.json:
            print(profile.model_dump_json(by_alias=True, exclude_unset=True, indent=2))
        else:
            print('Valid review profile.')
    except subprocess.CalledProcessError as error:
        print(error.stderr.decode(errors='replace').strip() or 'CUE validation failed', file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1

    return 0


if __name__ == '__main__':
    sys.exit(main())
