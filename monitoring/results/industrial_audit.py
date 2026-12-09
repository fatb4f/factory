"""Qualify each retained Industrial Signals manifest at a Git revision."""
import argparse
import subprocess
import sys

from .project import ROOT, cue_export, encode, retained_manifest


def disposition(manifest, artifact):
    try:
        checked = cue_export("#IndustrialSignalInputs", {"manifest": manifest})
    except subprocess.CalledProcessError:
        return ["invalid-native-manifest"]
    if checked["manifest"] != manifest:
        return ["incomplete-native-manifest"]
    reasons = sorted(set(checked["reasons"]))
    if reasons:
        return reasons
    try:
        projected = cue_export("#IndustrialSignals", {
            "target": "industrial-signals", "manifest": manifest, "artifact": artifact,
        })
    except subprocess.CalledProcessError:
        return ["invalid-evidence-relationship"]
    return [] if projected["manifest"] == manifest else ["incomplete-native-manifest"]


def audit(ref):
    # Keep an unavailable schema or a shallow checkout distinct from a rejected run.
    subprocess.run(["cue", "vet", "./monitoring/results"], cwd=ROOT, check=True)
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        cwd=ROOT, text=True,
    ).strip()
    names = subprocess.check_output(["git", "ls-tree", "--name-only",
        revision + ":world/industrial-signals/runs"], cwd=ROOT, text=True).splitlines()
    rows = []
    for run_id in names:
        manifest, artifact = retained_manifest("industrial-signals", run_id, revision)
        reasons = disposition(manifest, artifact)
        rows.append({"runID": run_id, "status": "rejected" if reasons else "admitted",
                     "reasons": reasons, "events": len(manifest["events"]), "artifact": artifact})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    sys.stdout.buffer.write(encode(audit(parser.parse_args().revision)))
