import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from industrial_constraints_seal import RUNS, digest, seal, verified_artifacts


class ArtifactIntegrity(unittest.TestCase):
    def test_historical_dispositions(self):
        for path in sorted(RUNS.glob("*/manifest.json")):
            manifest = json.loads(path.read_bytes())
            def read(name):
                return (path.parent / name).read_bytes()
            with self.subTest(run=path.parent.name):
                if path.parent.name == "20260907T121304Z":
                    with self.assertRaisesRegex(ValueError, "artifact_digest_mismatch: evidence.json"):
                        verified_artifacts(manifest, read)
                    raw = read("evidence.json")
                    other = (json.dumps(json.loads(raw), indent=2) + "\n").encode()
                    self.assertEqual((len(raw), len(other)), (3904, 4220))
                    self.assertEqual(manifest["digests"]["evidence"], digest(other))
                else:
                    self.assertEqual(set(verified_artifacts(manifest, read)), {"report", "summary", "evidence"})

    def test_seal_rejects_missing_event_and_symlink(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            candidate = root / "candidate"
            runs = root / "runs"
            runs.mkdir()
            shutil.copytree(RUNS / "20260905T171620Z", candidate)
            manifest = candidate / "manifest.json"
            authored = json.loads(manifest.read_bytes())
            del authored["digests"]
            manifest.write_text(json.dumps(authored))
            evidence = candidate / "evidence.json"
            evidence.write_text("[]")
            with self.assertRaises(subprocess.CalledProcessError):
                seal(candidate, runs)
            evidence.unlink()
            evidence.symlink_to(RUNS / authored["runID"] / "evidence.json")
            with self.assertRaises(OSError):
                seal(candidate, runs)
            self.assertEqual(list(runs.iterdir()), [])

    def test_seal_refuses_tampering_and_replacement(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "candidate"
            runs = root / "runs"
            runs.mkdir()
            shutil.copytree(RUNS / "20260905T171620Z", source)
            evidence = source / "evidence.json"
            raw = evidence.read_bytes()
            for modified in (raw + b" ", b"[]"):
                evidence.write_bytes(modified)
                with self.assertRaisesRegex(ValueError, "artifact_digest_mismatch"):
                    seal(source, runs)
                self.assertEqual(list(runs.iterdir()), [])
            evidence.write_bytes(raw + b" ")
            manifest = source / "manifest.json"
            candidate = json.loads(manifest.read_bytes())
            del candidate["digests"]
            manifest.write_text(json.dumps(candidate))
            seal(source, runs)
            output = runs / candidate["runID"]
            sealed = json.loads((output / "manifest.json").read_bytes())
            self.assertEqual(sealed["digests"]["evidence"], digest((output / "evidence.json").read_bytes()))
            with self.assertRaises(FileExistsError):
                seal(source, runs)


if __name__ == "__main__":
    unittest.main()
