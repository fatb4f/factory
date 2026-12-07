"""Project one weekly candidate. Offline and stdout-only by default."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from monitoring.defensive import watch
from monitoring.defensive.observations import record_counts, snapshot, validated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--snapshot-dir", type=Path, help="existing external Parquet directory")
    parser.add_argument("--metrics", action="store_true", help="emit category counts to the local OTel API")
    parser.add_argument("--taxii", action="store_true", help="also read public MITRE collection metadata")
    parser.add_argument("--reference", nargs=3, action="append", default=[],
                        metavar=("ACQUISITION", "CAPTURE_ID", "PAYLOAD"))
    args = parser.parse_args()
    try:
        result, rows = watch.project(args.evidence)
        if args.taxii or args.reference:
            from monitoring.defensive.references import collections, public_report
            if args.taxii:
                rows.extend(collections(result["landscapeRun"]))
            for catalog, key, payload in args.reference:
                rows.append(public_report(json.loads(Path(catalog).read_bytes()), key,
                                          Path(payload).read_bytes()))
            rows = validated(rows)
        if args.snapshot_dir:
            if args.snapshot_dir.resolve().is_relative_to(watch.ROOT):
                raise ValueError("keep analytical snapshots outside the repository")
            snapshot(rows, args.snapshot_dir, result["landscapeRun"])
        result["observationCounts"] = dict(Counter(row.kind for row in rows))
        if args.metrics:
            record_counts(result["observationCounts"])
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Weekly projection unavailable: {exc}\n")


if __name__ == "__main__":
    main()
