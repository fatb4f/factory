"""Offline qualification against retained manifests, CUE, and an isolated POSIX store."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from monitoring.results import project as p, storage
from monitoring.results.review import collections

TARGET = "engineering-signals"
NEW = "20261127T153805Z"
OLD = "20260914T123200Z"
ERROR = (ValueError, subprocess.CalledProcessError)


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_data = p.project(TARGET, NEW)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / TARGET
        self.run_data = deepcopy(self.run_data)
        self.item = self.run_data["results"][0]

    def reject(self, run):
        with self.assertRaises(ERROR):
            p.check_run(run)

    def publish(self, run_id=NEW):
        storage.publish(self.root, TARGET, run_id)

    def test_real_manifest_projection(self):
        for target in [TARGET, "canada-clean-energy", "canada-climate-readiness"]:
            data = p.project(target, NEW)
            raw = (p.ROOT / f"world/{target}/runs/{NEW}/manifest.json").read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), data["artifact"]["sha256"])
            for row in data["results"]:
                event = p.decode(raw)["events"][int(row["evidence"][0]["locator"].split("/")[-1])]
                self.assertEqual(row["title"], event["headline"])
                self.assertEqual(row["source"]["revision"], event["provenance"]["revision"])
                self.assertEqual(row["assessment"], "unassessed")

    def test_deterministic_serialization(self):
        clean = p.project(TARGET, NEW)
        self.assertEqual(p.encode(self.run_data), p.encode(clean))
        self.assertEqual(p.markdown(self.run_data), p.markdown(clean))

    def test_enclosing_identity(self):
        for name, wrong in [("taskID", "world.industrial-signals.monitor"), ("targetID", "canada-clean-energy"),
                            ("runID", OLD)]:
            with self.subTest(name):
                data = deepcopy(self.run_data)
                data["results"][0][name] = wrong
                self.reject(data)

    def test_missing_provenance(self):
        for field in ("recordID", "channel", "acquiredAt", "uri"):
            data = deepcopy(self.run_data)
            del data["results"][0]["source"][field]
            self.reject(data)

    def test_opaque_record_is_not_a_uri(self):
        with self.assertRaises(subprocess.CalledProcessError):
            p.project(TARGET, "20260921T122701Z")

    def test_source_identity_conflict(self):
        other = deepcopy(self.item)
        other["itemID"] += "-another"
        self.run_data["results"].append(other)
        p.check_run(self.run_data)
        other["source"]["uri"] = "https://example.org/conflict"
        self.reject(self.run_data)

    def test_duplicate_item(self):
        self.run_data["results"].append(self.item)
        self.reject(self.run_data)

    def test_partial_and_blocked(self):
        self.assertEqual(self.run_data["coverage"], "partial")
        self.assertIn("gap.qualification", p.markdown(self.run_data).decode())
        self.reject({**self.run_data, "gaps": []})
        blocked = {**self.run_data, "coverage": "blocked"}
        self.reject(blocked)
        p.check_run({**blocked, "results": []})

    def test_contradictory_evidence(self):
        self.item.update(kind="assessment", assessment="contradicted")
        self.reject(self.run_data)
        self.item["evidence"].append({"role": "counterevidence", "uri": "https://example.org/contrary",
                                      "locator": "section 1"})
        p.check_run(self.run_data)
        self.item.update(assessment="supported")
        self.reject(self.run_data)

    def test_unsupported_claim_promotion(self):
        self.item.update(kind="supported-claim", assessment="supported")
        self.reject(self.run_data)
        self.item.update(decisionRef="https://example.org/decision")
        p.check_run(self.run_data)
        self.item["assessment"] = "insufficient-evidence"
        self.reject(self.run_data)

    def test_binding_drift(self):
        # Exercise the actual projector against a copy with a changed registry.
        repo = self.root / "factory"
        subprocess.run(["git", "clone", "-q", "--local", "--no-hardlinks", str(p.ROOT), str(repo)], check=True)
        shutil.copytree(p.STORE, repo / "monitoring/results", dirs_exist_ok=True)
        f = repo / "registry.cue"
        f.write_text(f.read_text().replace("world/engineering-signals/.agents/AGENTS.md",
                                           "world/industrial-signals/.agents/AGENTS.md"))
        with patch.object(p, "ROOT", repo), self.assertRaises(subprocess.CalledProcessError):
            p.project(TARGET, NEW)

    def test_native_phase_binding(self):
        repo = self.root / "factory"
        subprocess.run(["git", "clone", "-q", "--local", "--no-hardlinks", str(p.ROOT), str(repo)], check=True)
        shutil.copytree(p.STORE, repo / "monitoring/results", dirs_exist_ok=True)
        contract = repo / "contracts/world/engineering-signals/contract.cue"
        contract.write_text(contract.read_text().replace("execution: #EventWatchExecution\n",
                                                        "execution: #EngineeringGraphExecution\n"))
        with patch.object(p, "ROOT", repo), self.assertRaises(subprocess.CalledProcessError):
            p.project(TARGET, NEW)

    def test_provenance_uses_original_git_history(self):
        repo = self.root / "originals"
        subprocess.run(["git", "init", "-q", str(repo)], check=True)

        def git(*args, data=None):
            return subprocess.check_output(["git", *args], cwd=repo, input=data).strip()

        (repo / "source").write_bytes(b"retained")
        git("add", "source")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.org", "commit", "-qm", "source")
        source_commit = git("rev-parse", "HEAD")
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.org", "commit", "--allow-empty",
            "-qm", "later")
        git("replace", git("rev-parse", "HEAD:source"), git("hash-object", "-w", "--stdin", data=b"alternate"))
        grafts = repo / ".git/info/grafts"
        grafts.write_bytes(git("rev-parse", "HEAD") + b"\n")
        with patch.object(p, "ROOT", repo), patch.dict(os.environ, {"GIT_DIR": str(self.root / "elsewhere")}):
            self.assertEqual(p.retained_git("cat-file", "blob", "HEAD:source"), b"retained")
            self.assertEqual(p.retained_git("log", "-1", "--format=%H", "HEAD", "--", "source").strip(),
                             source_commit)

    def test_missing_fields_and_duplicate_json_keys(self):
        for key in ["gaps", "results", "schemaVersion"]:
            self.reject({k: v for k, v in self.run_data.items() if k != key})
        with self.assertRaises(ValueError):
            p.decode('{"target":1,"target":2}')

    def test_duplicate_and_backfill(self):
        self.publish()
        original = (self.target / f"{NEW}.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.publish()
        self.publish(OLD)
        index = p.decode((self.target / "index.json").read_bytes())
        self.assertEqual(index["latest"], NEW)
        self.assertEqual(set(index["runs"]), {OLD, NEW})
        self.assertEqual(original, (self.target / f"{NEW}.json").read_bytes())

    def test_corrupt_or_missing_history(self):
        self.publish(OLD)
        index = (self.target / "index.json").read_bytes()
        md = self.target / f"{OLD}.md"
        md.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.publish()
        md.unlink()
        with self.assertRaises(FileNotFoundError):
            self.publish()
        self.assertEqual(index, (self.target / "index.json").read_bytes())

    def test_lost_index_is_not_a_new_store(self):
        self.publish()
        (self.target / "index.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing publication index"):
            self.publish()

    def test_failed_commit_and_exact_retry(self):
        self.publish(OLD)
        index = (self.target / "index.json").read_bytes()
        with patch.object(storage.os, "replace", side_effect=OSError("injected failure")), self.assertRaises(OSError):
            self.publish()
        self.assertEqual(index, (self.target / "index.json").read_bytes())
        self.publish()
        self.assertEqual(NEW, p.decode((self.target / "index.json").read_bytes())["latest"])

    def test_readback_before_index_advancement(self):
        self.publish(OLD)
        pointer = self.target / "index.json"
        prior = pointer.read_bytes()
        write = storage.write

        def changed_bytes(fd, name, data, **kwargs):
            if name == f"{NEW}.md":
                data += b" "
            write(fd, name, data, **kwargs)

        with patch.object(storage, "write", changed_bytes), self.assertRaisesRegex(ValueError, "installed artifact"):
            self.publish()
        self.assertEqual(pointer.read_bytes(), prior)
        with self.assertRaisesRegex(ValueError, "conflicting unindexed"):
            self.publish()
        self.assertEqual(pointer.read_bytes(), prior)

    def test_recovered_index_hashes_installed_files(self):
        with patch.object(storage.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            self.publish()
        self.publish()
        entry = p.decode((self.target / "index.json").read_bytes())["runs"][NEW]
        self.assertEqual(entry, {ext: sha256((self.target / f"{NEW}.{ext}").read_bytes()).hexdigest()
                                 for ext in ("md", "json")})

    def test_competing_writers(self):
        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(self.publish) for _ in range(2)]
        results = [f.exception() for f in futures]
        self.assertEqual(results.count(None), 1)
        self.assertIn("duplicate", str(next(e for e in results if e)))

    def test_no_scheduler_or_source_writes(self):
        paths = list((p.ROOT / ".agents/dispatcher/executions").glob("*"))
        paths += list((p.ROOT / f"world/{TARGET}/runs").glob("*/*"))
        before = {f: f.read_bytes() for f in paths if f.is_file()}
        self.publish()
        self.assertEqual(before, {f: f.read_bytes() for f in before})
        self.assertEqual({f.name for f in self.target.iterdir()}, {f"{NEW}.json", f"{NEW}.md", "index.json"})

    def test_symlink_destination(self):
        outside = self.root / "other"
        outside.mkdir()
        self.target.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(OSError):
            self.publish()
        self.assertEqual(list(outside.iterdir()), [])

    def test_collections_rejects_invented_decision(self):
        self.item.update(kind="supported-claim", assessment="supported", decisionRef="https://example.org/decision")
        p.check_run(self.run_data)
        with self.assertRaisesRegex(ValueError, "retained source"):
            collections([self.run_data])

    def test_reordered_json_fields(self):
        a = collections([self.run_data])
        self.item["source"] = dict(reversed(self.item["source"].items()))
        self.assertEqual(p.encode(a), p.encode(collections([self.run_data])))

    def test_shallow_source_provenance(self):
        clone = self.root / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth=1", p.ROOT.as_uri(), str(clone)], check=True)
        with patch.object(p, "ROOT", clone), self.assertRaisesRegex(ValueError, "complete Git history"):
            p.project(TARGET, NEW)

    def test_blank_gap(self):
        path = p.ROOT / f"world/{TARGET}/runs/{NEW}/manifest.json"
        manifest = p.decode(path.read_bytes())
        manifest["coverageGaps"][0]["description"] = " "
        with self.assertRaises(subprocess.CalledProcessError):
            p.cue_export("#Watch", {"manifest": manifest, "artifact": self.run_data["artifact"], "target": TARGET})

    def test_collections_comparison(self):
        a, b = p.project(TARGET, OLD), self.run_data
        pack = collections([b, a])
        self.assertEqual(pack, collections([a, b]))
        first, second = pack["sections"]["Runs"]
        record, = pack["sections"]["Records"]
        self.assertIn(second["id"], first["links"])
        self.assertIn(record["id"], second["links"])
        self.assertIn(["Gap", b["gaps"][0]], second["fields"])
        self.assertIn(["Source", self.item["source"]["uri"]], record["urls"])
        self.assertEqual(record["description"], self.item["summary"])
        with self.assertRaises(ValueError):
            collections([a, a])

    def test_published_wave1_watch_artifacts_verified(self):
        for target in (TARGET, "canada-clean-energy", "canada-climate-readiness"):
            with self.subTest(target=target):
                target_dir = p.STORE / target
                index = p.decode((target_dir / "index.json").read_bytes())
                self.assertIn(NEW, index["runs"])
                raw_json = (target_dir / f"{NEW}.json").read_bytes()
                raw_md = (target_dir / f"{NEW}.md").read_bytes()
                self.assertEqual(sha256(raw_json).hexdigest(), index["runs"][NEW]["json"])
                self.assertEqual(sha256(raw_md).hexdigest(), index["runs"][NEW]["md"])
                data = p.decode(raw_json)
                p.check_run(data)
                self.assertEqual(raw_json, p.encode(p.project(target, NEW)))
                self.assertGreater(len(data["results"]), 0)

    def test_published_results_desk_collections_offline(self):
        from monitoring.tests.check_results_desk import verify_published_collections
        verified = verify_published_collections()
        self.assertEqual(
            set(verified),
            {
                "engineering-signals",
                "industrial-signals",
                "industrial-constraints",
                "canada-clean-energy",
                "canada-climate-readiness",
            },
        )
        self.assertTrue(all(count > 0 for count in verified.values()))


if __name__ == "__main__":
    unittest.main()
