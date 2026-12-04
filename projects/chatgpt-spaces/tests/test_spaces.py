import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DOMAIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DOMAIN))

from adapters import MAX_BLOB_BYTES, SpacesPlanAdapter, digest, project
from generated.models import CapabilityProbe, Handoff, PageState, Plan, Projection
from spaces import cue, discover, load


class SpacesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.checkout = self.root / "clone"
        self.checkout.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Factory Test")
        self.git("config", "user.email", "factory@example.invalid")
        self.git("remote", "add", "origin", "https://github.com/example/factory.git")
        (self.checkout / "readme.md").write_text(
            "hello\n" + "```\n<script>untrusted</script>\n", encoding="utf-8"
        )
        (self.checkout / "second.md").write_text("second\n", encoding="utf-8")
        (self.checkout / "link.md").symlink_to(self.root / "secret.txt")
        (self.root / "secret.txt").write_text("outside the checkout", encoding="utf-8")
        (self.checkout / "oversize.md").write_bytes(b"x" * (MAX_BLOB_BYTES + 1))
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.commit = self.git("rev-parse", "HEAD")
        self.spec = json.loads((DOMAIN / "fixtures" / "projection.json").read_text())
        self.spec["source"] = {"repository": "example/factory", "commit": self.commit}
        self.spec["template"]["sections"][0]["path"] = "readme.md"
        self.spec["template"]["sections"].append(
            {
                "id": "second",
                "title": "Second source",
                "owner": "factory",
                "path": "second.md",
            }
        )
        self.spec["target"] = {
            "spaceId": "page_space_fixture",
            "pageId": "page_" + "a" * 32,
        }
        self.spec["policy"]["admitCopyToTarget"] = True

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", str(self.checkout), *args], text=True
        ).strip()

    def read(self, value, model):
        path = self.root / "document.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return load(path, model)

    def spec_model(self):
        return self.read(self.spec, Projection)

    def state_value(self, managed, revision):
        return {
            "apiVersion": "factory.chatgpt-spaces.page-state/v1",
            "target": self.spec["target"],
            "revision": revision,
            "managed": [{"id": key, "digest": value} for key, value in managed.items()],
        }

    def decisions(self, baseline, observed):
        spec = self.spec_model()
        return SpacesPlanAdapter.plan(
            spec,
            project(spec, self.checkout),
            self.read(self.state_value(baseline, "old"), PageState),
            self.read(self.state_value(observed, "seen"), PageState),
        )

    def test_pinned_input_ignores_working_tree_and_fences_markup(self):
        (self.checkout / "readme.md").write_text("uncommitted")
        spec = self.spec_model()
        handoff = project(spec, self.checkout)
        self.assertEqual(handoff, project(spec, self.checkout))
        section, human, _ = handoff["sections"]
        self.assertIn("````text\nhello\n```\n<script>", section["content"]["markdown"])
        self.assertNotIn("uncommitted", handoff["previewMarkdown"])
        self.assertEqual(section["content"]["source"]["github"]["commit"], self.commit)
        self.assertEqual(
            section["content"]["source"]["blob"],
            self.git("rev-parse", "HEAD:readme.md"),
        )
        self.assertEqual(
            human, {"id": "review", "title": "Human review", "owner": "human"}
        )
        self.read(handoff, Handoff)

    def test_noop_and_proposed_replacement(self):
        desired = {
            s["id"]: s["content"]["digest"]
            for s in project(self.spec_model(), self.checkout)["sections"]
            if s["owner"] == "factory"
        }
        self.assertEqual(self.decisions(desired, desired)["status"], "unchanged")
        old = {**desired, "readme": digest("old")}
        plan = self.decisions(old, old)
        self.assertEqual(plan["status"], "proposed")
        self.assertEqual(plan["observedRevision"], "seen")
        self.assertEqual([r["section"]["id"] for r in plan["replacements"]], ["readme"])
        self.assertEqual(plan["replacements"][0]["expectedDigest"], old["readme"])
        self.read(plan, Plan)

    def test_drift_blocks_entire_batch(self):
        old = {"readme": digest("old"), "second": digest("old second")}
        changed = {**old, "readme": digest("manual edit")}
        plan = self.decisions(old, changed)
        self.assertEqual(
            (plan["status"], plan["conflicts"], plan["replacements"]),
            ("conflict", ["readme"], []),
        )
        self.read(plan, Plan)

    def test_missing_or_extra_managed_ids_block(self):
        old = {"readme": digest("old"), "second": digest("old second")}
        for observed in [
            {"second": old["second"]},
            {**old, "review": digest("manual")},
        ]:
            with self.subTest(observed=observed):
                self.assertEqual(self.decisions(old, observed)["status"], "conflict")

    def test_no_plan_without_target_admission_or_matching_observation(self):
        old = self.state_value(
            {"readme": digest("old"), "second": digest("old second")}, "old"
        )
        baseline = self.read(old, PageState)
        foreign = copy.deepcopy(old)
        foreign["target"]["pageId"] = "page_" + "b" * 32
        for value, admitted in [(foreign, True), (old, False)]:
            self.spec["policy"]["admitCopyToTarget"] = admitted
            spec = self.spec_model()
            with self.assertRaises(ValueError):
                SpacesPlanAdapter.plan(
                    spec,
                    project(spec, self.checkout),
                    baseline,
                    self.read(value, PageState),
                )

    def test_contract_rejects_owner_path_or_mode_drift(self):
        for case in [
            "traversal",
            "human-path",
            "duplicate-id",
            "write-mode",
            "symbolic-ref",
            "owner-missing",
        ]:
            original = copy.deepcopy(self.spec)
            with self.subTest(case=case), self.assertRaisesRegex(
                ValueError, "CUE vet failed"
            ):
                if case == "traversal":
                    self.spec["template"]["sections"][0]["path"] = "../secret.txt"
                elif case == "human-path":
                    self.spec["template"]["sections"][1]["path"] = "readme.md"
                elif case == "duplicate-id":
                    self.spec["template"]["sections"][1]["id"] = "readme"
                elif case == "write-mode":
                    self.spec["policy"]["mode"] = "apply"
                elif case == "owner-missing":
                    del self.spec["template"]["sections"][1]["owner"]
                else:
                    self.spec["source"]["commit"] = "main"
                self.spec_model()
            self.spec = original

    def test_git_rejects_symlinks_oversize_missing_and_non_utf8_blobs(self):
        (self.checkout / "binary.md").write_bytes(b"\xff\xfe")
        self.git("add", "binary.md")
        self.git("commit", "-qm", "binary")
        self.spec["source"]["commit"] = self.git("rev-parse", "HEAD")
        for name in ["link.md", "oversize.md", "missing.md", "binary.md"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.spec["template"]["sections"][0]["path"] = name
                project(self.spec_model(), self.checkout)

    def test_unknown_revision_and_wrong_repository_fail_closed(self):
        self.spec["source"]["repository"] = "other/factory"
        with self.assertRaisesRegex(ValueError, "origin does not match"):
            project(self.spec_model(), self.checkout)
        self.spec["source"] = {"repository": "example/factory", "commit": "0" * 40}
        with self.assertRaisesRegex(ValueError, "rev-parse"):
            project(self.spec_model(), self.checkout)

    def test_duplicate_json_keys_and_managed_ids_fail_closed(self):
        path = self.root / "duplicate.json"
        path.write_text('{"source": {}, "source": {}}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            load(path, Projection)
        old = self.state_value({"readme": digest("old")}, "old")
        old["managed"].append(old["managed"][0])
        spec = self.spec_model()
        state = self.read(old, PageState)
        with self.assertRaisesRegex(ValueError, "duplicate managed"):
            SpacesPlanAdapter.plan(spec, project(spec, self.checkout), state, state)

    def test_discovery_keeps_probe_and_qualifications_separate(self):
        probe = load(DOMAIN / "fixtures" / "probe.json", CapabilityProbe)
        output = discover(probe)
        self.assertEqual(output["readProbe"]["readPageMetadata"], "ok")
        self.assertEqual(output["writeQualification"], "not-run")
        self.assertIsNone(discover(None)["readProbe"])
        records = {cap["id"]: cap["evidence"] for cap in output["capabilities"]}
        self.assertEqual(records["external-python-writes"], "unverified")
        self.assertEqual(records["native-template-mutation"], "surface-exposed")

    def test_unrelated_commit_changes_provenance_without_proposing_update(self):
        before = project(self.spec_model(), self.checkout)
        managed = {
            section["id"]: section["content"]["digest"]
            for section in before["sections"]
            if section["owner"] == "factory"
        }
        self.git("commit", "--allow-empty", "-qm", "unrelated change")
        self.spec["source"]["commit"] = self.git("rev-parse", "HEAD")
        after = project(self.spec_model(), self.checkout)
        self.assertNotEqual(
            before["sections"][0]["content"]["source"]["url"],
            after["sections"][0]["content"]["source"]["url"],
        )
        self.assertEqual(self.decisions(managed, managed)["status"], "unchanged")

    def test_cli_conflict_returns_plan_but_uses_nonzero_exit(self):
        spec, previous, observed = (
            self.root / name for name in ("spec.json", "old.json", "seen.json")
        )
        old = {"readme": digest("old"), "second": digest("old second")}
        spec.write_text(json.dumps(self.spec), encoding="utf-8")
        previous.write_text(
            json.dumps(self.state_value(old, "previous")), encoding="utf-8"
        )
        changed = {**old, "readme": digest("a manual edit")}
        observed.write_text(
            json.dumps(self.state_value(changed, "next")), encoding="utf-8"
        )
        result = subprocess.run(
            [
                sys.executable,
                str(DOMAIN / "spaces.py"),
                "reconcile",
                str(spec),
                "--checkout",
                str(self.checkout),
                "--baseline",
                str(previous),
                "--observed",
                str(observed),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["replacements"], [])

    def test_registry_discovers_project_without_enabling_any_task(self):
        registry = json.loads(cue("export", "./registry.cue"))
        self.assertEqual(
            registry["units"]["projects.chatgpt-spaces"]["agents"],
            "projects/chatgpt-spaces/.agents",
        )
        self.assertFalse(
            any(
                task["unit"] == "projects.chatgpt-spaces"
                for task in registry["tasks"].values()
            )
        )


if __name__ == "__main__":
    unittest.main()
