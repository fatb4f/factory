"""Read sealed Cyber evidence from a single committed publication history."""
from hashlib import sha1, sha256
import subprocess

from .project import ROOT, cue_export, decode

HOME = "projects/cyber-incidents/upstream-monitor"
STREAMS = {"global-cyber-incidents", "canadian-surveillance"}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def exact_schema(definition, obj):
    if cue_export(definition, obj) != obj:
        raise ValueError("incomplete native Cyber publication")


def verified_bundle(revision, run_id):
    directory = f"{HOME}/runs/{run_id}"
    path = f"{directory}/manifest.json"
    commit = git("log", "-1", "--format=%H", revision, "--", directory).decode().strip()
    if not commit:
        raise ValueError("missing sealed Cyber manifest")
    raw = git("show", f"{commit}:{path}")
    manifest = decode(raw)
    exact_schema("#CyberManifest", manifest)
    if manifest["run_id"] != run_id:
        raise ValueError("Cyber manifest run differs from path")
    evidence = None
    for ref in manifest["artifacts"]:
        data = git("show", f"{commit}:{directory}/{ref['filename']}")
        header = f"blob {len(data)}\0".encode("ascii")
        if sha1(header + data).hexdigest() != ref["gitBlobSHA"]:
            raise ValueError(f"Cyber artifact digest mismatch: {ref['filename']}")
        if ref["kind"] == "evidence":
            evidence = decode(data)
    exact_schema("#CyberEvidence", evidence)
    if (evidence["run_id"] != run_id or evidence["authority_revision"] != manifest["authority_revision"]
            or manifest["subject_revision"] != evidence["authority_revision"]):
        raise ValueError("Cyber manifest and evidence identities differ")
    previous = evidence["previous_run"]
    if previous is not None and previous >= run_id:
        raise ValueError("invalid Cyber predecessor order")
    prefix = f"https://github.com/fatb4f/factory/blob/{commit}/{directory}/"
    return {
        "manifest": manifest, "evidence": evidence, "evidenceURI": prefix + "evidence.json",
        "artifact": {"uri": prefix + "manifest.json", "sha256": sha256(raw).hexdigest()},
    }


def project_daily(target, requested):
    revision = git("rev-parse", "HEAD").decode().strip()
    pointer = decode(git("show", f"{revision}:{HOME}/latest.json"))
    exact_schema("#CyberPointer", pointer)
    run_id = pointer["run_id"]
    while run_id is not None:
        bundle = verified_bundle(revision, run_id)
        if run_id == pointer["run_id"] and pointer["authority_revision"] != bundle["manifest"]["authority_revision"]:
            raise ValueError("Cyber pointer authority differs from its manifest")
        if run_id == requested:
            candidate = {"target": target, **bundle}
            exported = cue_export("#CyberDaily", candidate)
            if any(exported[k] != v for k, v in candidate.items()):
                raise ValueError("incomplete Cyber publication")
            return exported["run"]
        run_id = bundle["evidence"]["previous_run"]
    raise ValueError("Cyber run is outside the sealed publication chain")
