"""Project the worktree transport using the IVAC generator."""

import argparse

from generate_ivac_regulatory_types import generate
from ivac_regulatory import ROOT

parser = argparse.ArgumentParser()
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
schema, code = generate("#EnvironmentTransport", "./ivac")
code = code.replace(b"CUE regulatoryRowSchemas", b"CUE #EnvironmentTransport")
for suffix, data in (("schema.json", schema), ("py", code)):
    path = ROOT / "ivac/generated" / f"environment.{suffix}"
    if args.check:
        if path.read_bytes() != data:
            raise SystemExit(f"generated drift: {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
