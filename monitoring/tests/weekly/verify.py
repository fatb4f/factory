"""Reproduce the retained weekly gap. CLI additionally replays pinned external catalogs."""
import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from monitoring.results.cyber_weekly import qualify
from monitoring.results.project import cue_export, decode, encode, retained_git

ROOT = Path(__file__).resolve().parent
REVISION = "005656a691cc585aadc523450d675fb85d4cfa5d"
IDENTITY = "ae7c2659248540a52362cf1d165dacd67d049bc1d670b43b69d652fc992f3b2c"


def verify(native, qualified, identity):
    if sha256(identity).hexdigest() != IDENTITY:
        raise ValueError("weekly identity differs from retained qualification")
    receipt = decode(identity)
    if (receipt["normalizerRevision"] != REVISION
            or receipt["nativeSHA256"] != sha256(native).hexdigest()
            or receipt["qualifiedSHA256"] != sha256(qualified).hexdigest()):
        raise ValueError("weekly revision or artifact digest differs")
    retained_git("merge-base", "--is-ancestor", REVISION, "HEAD")
    payload = dict(review=decode(native), qualification=decode(qualified), identity=receipt)
    if cue_export("#WeeklyGapPublication", payload) != payload:
        raise ValueError("incomplete weekly qualification")
    return receipt["publicationID"]


def artifacts():
    return tuple((ROOT / name).read_bytes() for name in ("review.json", "qualification.json", "identity.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repos", type=Path)
    args = parser.parse_args()
    native, qualified, identity = artifacts()
    publication = verify(native, qualified, identity)
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "review.json"
        path.write_bytes(native)
        if encode(qualify(path, args.repos)) != qualified:
            raise ValueError("weekly replay differs from retained qualification")
    print(publication)
