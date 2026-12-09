"""Verify byte-addressed artifacts from a native role-to-filename manifest."""

from hashlib import sha256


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
