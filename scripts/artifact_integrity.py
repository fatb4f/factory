"""Verify byte-addressed artifacts from a native role-to-filename manifest."""

from hashlib import sha256
import re
import subprocess


def digest(data):
    return "sha256:" + sha256(data).hexdigest()


def verified_artifacts(manifest, read):
    """Return the exact bytes verified against every native artifact digest."""
    if set(manifest["artifacts"]) != set(manifest["digests"]):
        raise ValueError("artifact and digest roles differ")
    artifacts = {}
    for role, name in manifest["artifacts"].items():
        data = read(name)
        if digest(data) != manifest["digests"][role]:
            raise ValueError(f"artifact_digest_mismatch: {name}")
        artifacts[role] = data
    return artifacts


def verify_contract_revision(repo, manifest, tree):
    revision = manifest["contractRevision"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("invalid native contract revision")
    subprocess.run(["git", "merge-base", "--is-ancestor", revision, tree], cwd=repo, check=True)
    path = manifest["contractPath"]
    kind = subprocess.check_output(["git", "cat-file", "-t", f"{revision}:{path}"], cwd=repo)
    if kind.strip() != b"blob":
        raise ValueError("native contract revision does not identify a file")
