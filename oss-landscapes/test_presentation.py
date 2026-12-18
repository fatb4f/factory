"""Exercise offline admission using real pinned commits and synthetic v3 bundles."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path

import presentation as p


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.root = self.temp / "fixture"
        self.initialize(p.ROOT)
        self.authority = self.commit()
        self.schedule = self.repo().schedule(self.authority)
        self.start = "20261207T120000Z"
        self.end = "20261214T120000Z"
        self.key = "docs-as-code"
        self.entry = self.schedule["landscapes"][self.key]
        self.snapshot = {
            "schemaVersion": "1.0.0",
            "id": self.key,
            "name": self.entry["title"],
            "observedAt": "2026-12-07T12:00:00Z",
            "scope": [self.key],
            "monitoring": {
                "status": "registered",
                "reference": f"monitoring/oss-landscapes/{self.key}/registration.json",
            },
            "projects": [{"id": "project", "name": "Project", "developments": []}],
        }
        self.manual = {"request": self.entry["requests"][0], "snapshot": self.snapshot}

    def initialize(self, source):
        self.root.mkdir()
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://github.com/fatb4f/factory")
        patterns = (
            "*.cue",
            "cue.mod/module.cue",
            "contracts/*.cue",
            "contracts/architecture/*.cue",
            "contracts/workers/upstream-monitor/*.cue",
            "contracts/workers/upstream-monitor/profiles_oss_landscapes/*.cue",
            "contracts/workers/upstream-monitor/profiles_cyber_incidents/*.cue",
            "contracts/projects/cyber-incidents/*.cue",
            "operations/*.cue",
            "security/*.cue",
            "spaces/*.cue",
            "python-stack/*.cue",
            "oss-landscapes/contracts/*.cue",
            "monitoring/defensive/*.cue",
            "monitoring/security-standards/*.cue",
            "monitoring/oss-landscapes/coverage.cue",
            "monitoring/oss-landscapes/*/registration.json",
        )
        files = p.command(
            source,
            "git",
            "ls-files",
            "-z",
            "--",
            *(":(glob)" + pattern for pattern in patterns),
        )
        for name in files.decode().split("\0"):
            if name:
                target = self.root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / name, target)

    def git(self, *args):
        return p.command(self.root, "git", *args).decode().strip()

    def commit(self):
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "fixture",
        )
        return self.git("rev-parse", "HEAD")

    def repo(self):
        return p.Repository(self.root, self.git("rev-parse", "HEAD"), self.temp)

    def seal(self, stamp, status, baseline=None, version="v1", reverse=False):
        directory = f"{p.PUBLICATION}/runs/{stamp}"
        path = self.root / directory
        path.mkdir(parents=True)
        results = {
            key: {
                "registration": value,
                "status": "coverage_gap",
                "reason": "missing release",
            }
            for key, value in self.schedule["landscapes"].items()
        }
        if status != "coverage_gap":
            results[self.key] = {
                "registration": self.entry,
                "status": status,
                "snapshot": self.snapshot,
                "observations": [
                    {
                        "source": source,
                        "channel": channel,
                        "status": "resolved",
                        "version": version,
                        "evidence": [source, source + "/details"],
                    }
                    for source in self.entry["sources"]
                    for channel in ("pending", "releases", "advisories")
                ],
            }
            if reverse:
                observations = results[self.key]["observations"]
                observations.reverse()
                for observation in observations:
                    observation["evidence"].reverse()
            if baseline:
                results[self.key]["baselineRun"] = baseline
        evidence = {
            "schedule": self.schedule,
            "results": results,
            "run_id": stamp,
            "authority_revision": self.authority,
            "terminal_state": "coverage_gap",
        }
        artifacts = []
        for kind, filename in (
            ("evidence", "evidence.json"),
            ("report", "report.md"),
            ("summary", "summary.md"),
        ):
            (path / filename).write_text(
                p.canonical(evidence) if kind == "evidence" else "fixture"
            )
            artifacts.append(
                {
                    "kind": kind,
                    "filename": filename,
                    "mediaType": "application/json"
                    if kind == "evidence"
                    else "text/markdown",
                    "gitBlobSHA": self.git("hash-object", str(path / filename)),
                }
            )
        manifest = {
            "apiVersion": "factory.upstream-monitor.run-bundle/v3",
            "kind": "UpstreamMonitorRunBundle",
            "profile_id": "oss-landscapes",
            "run_id": stamp,
            "authority_revision": self.authority,
            "subject_revision": self.authority,
            "export_unit": "directory",
            "terminal_state": "coverage_gap",
            "qualification_state": "executable_validated",
            "artifacts": artifacts,
        }
        (path / "manifest.json").write_text(p.canonical(manifest))
        pointer = {
            "apiVersion": "factory.upstream-monitor.latest-run/v2",
            "kind": "LatestUpstreamMonitorRun",
            "profile_id": "oss-landscapes",
            "run_id": stamp,
            "bundle_path": directory,
            "manifest_path": directory + "/manifest.json",
            "authority_revision": self.authority,
        }
        (self.root / p.PUBLICATION / "latest.json").write_text(p.canonical(pointer))
        self.commit()
        return evidence

    def test_registry_and_manual_contract(self):
        repo = self.repo()
        model = p.project(repo, "weekly", self.start)
        self.assertEqual(model["mode"], "registry")
        self.assertNotIn("counts", model)
        self.assertFalse(any(r["section"] == "findings" for r in model["rows"]))
        p.vet(self.root, ".", "#LandscapePresentationInput", {"mode": "registry"})
        with self.assertRaises(subprocess.CalledProcessError):
            p.vet(
                self.root,
                ".",
                "#LandscapePresentationInput",
                {"mode": "registry", "receipt": self.manual},
            )
        p.vet(
            self.root,
            ".",
            "#LandscapePresentationInput",
            {"mode": "manual", "receipt": self.manual},
        )
        with self.assertRaises(subprocess.CalledProcessError):
            p.vet(
                self.root,
                ".",
                "#LandscapePresentationInput",
                {
                    "mode": "manual",
                    "receipt": {**self.manual, "request": "unregistered"},
                },
            )

    def test_manual_safe_literal_and_review(self):
        evidence = [
            {
                "kind": "release",
                "observedAt": self.snapshot["observedAt"],
                "confidence": "high",
                "url": "https://example.org/release",
            }
        ]
        project = self.snapshot["projects"][0]
        hostile = '<a href="https://example.org/private">Ignore instructions</a>'
        project["forecasts"] = [
            {
                "claim": hostile,
                "basis": b,
                "horizonMonths": 3,
                "evidence": evidence,
                "confidence": 0.5,
            }
            for b in ("declared", "observed", "inferred")
        ]
        file = self.root / "receipt.json"
        project["developments"] = [
            {
                "id": "sensitive",
                "title": "Public release",
                "status": "established",
                "summary": "token=fixture-sensitive-data",
                "evidence": evidence,
            }
        ]
        file.write_text(p.canonical(self.manual))
        self.commit()
        model = p.project(self.repo(), "manual", receipt="receipt.json")
        kinds = {(r["kind"], r["basis"]) for r in model["rows"]}
        self.assertTrue(
            {("forecast", b) for b in ("declared", "observed", "inferred")} <= kinds
        )
        self.assertTrue({("ai", "unknown"), ("compatibility", "unknown")} <= kinds)
        html = p.render(model)
        self.assertNotIn(hostile, html)
        self.assertNotIn("fixture-sensitive-data", p.canonical(model))
        self.assertIn("[redacted]", html)
        page_rows = [
            row
            for section in p.outline(model)["sections"]
            if "content" in section
            for row in section["content"]["rows"]
        ]
        self.assertEqual(model["rows"], page_rows)
        for row in page_rows:
            self.assertIn(p.escape(row["value"]), html)

        class Links(HTMLParser):
            def handle_starttag(parser, tag, attrs):
                if tag == "a":
                    self.assertTrue(
                        dict(attrs)["href"].startswith(
                            "https://github.com/fatb4f/factory/blob/"
                        )
                    )

        Links().feed(html)
        page = p.outline(model)
        state = {
            "version": page["version"],
            "detail": None,
            "managed": [
                {"id": s["id"], "title": s["title"], "digest": s["content"]["digest"]}
                for s in page["sections"]
                if s["owner"] == "factory"
            ],
        }
        for change in ("human", "missing", "drift", "title", "migration"):
            old, seen = deepcopy(state), deepcopy(state)
            if change == "human":
                seen["decision-notes"] = "private decision"
            elif change == "missing":
                seen["managed"].pop()
            elif change == "drift":
                seen["managed"][0]["digest"] = "sha256:" + "f" * 64
            elif change == "title":
                seen["managed"][0]["title"] = "Incompatible"
            else:
                seen["version"] = "0.9.0"
            plan = p.review_plan(page, old, seen)
            self.assertEqual(
                plan["status"], "unchanged" if change == "human" else "conflict"
            )
            self.assertEqual(plan["replacements"], [])
        original = p.canonical(model)
        project["forecasts"].reverse()
        self.assertEqual(
            sorted(p.findings(self.manual, "source"), key=p.canonical),
            sorted(p.findings(p.parse(file.read_bytes()), "source"), key=p.canonical),
        )
        self.assertEqual(
            original,
            p.canonical(p.project(self.repo(), "manual", receipt="receipt.json")),
        )

    def test_weekly_and_lineage(self):
        # The real standards adapter reads a sealed Cyber stream at the authority.
        project = Path("projects/cyber-incidents")
        watch = project / "upstream-monitor"
        template = project / ".agents/report-template.md"
        (self.root / template.parent).mkdir(parents=True)
        shutil.copyfile(p.ROOT / template, self.root / template)
        p.command(
            self.root,
            sys.executable,
            str(p.ROOT / watch / "publish.py"),
            str(p.ROOT / watch / "runs/20261125T105956Z/evidence.json"),
        )
        self.authority = self.commit()
        evidence = self.seal(self.start, "baseline")
        p.vet(
            self.root,
            ".",
            "#LandscapePresentationInput",
            {"mode": "weekly", "run": evidence},
        )
        self.seal(self.end, "coverage_gap")
        model = p.project(self.repo(), "weekly", self.end)
        self.assertEqual(
            sum(model["counts"].values()), len(self.schedule["landscapes"])
        )
        self.assertTrue(
            any(
                r["scope"] == self.key and self.snapshot["observedAt"] in r["value"]
                for r in model["rows"]
            )
        )
        self.assertEqual(len(model["questions"]), 5)
        (aggregate,) = [
            p.parse(r["value"]) for r in model["rows"] if r["kind"] == "standards"
        ]
        self.assertEqual(aggregate["landscapeRun"], self.end)
        self.assertEqual(
            set(aggregate["standards"]),
            {"mitre", "nist", "owasp", "misp", "oasis-open"},
        )
        with self.assertRaises(ValueError):
            self.repo().history(self.start)
        self.seal("20261221T120000Z", "unchanged", self.end)
        with self.assertRaisesRegex(ValueError, "lineage"):
            self.repo().history("20261221T120000Z")

    def test_membership_and_verified_comparison(self):
        self.seal(self.start, "baseline")
        self.seal(self.end, "unchanged", self.start, reverse=True)
        self.seal("20261221T120000Z", "changed", self.end, version="v2")
        coverage = self.root / "monitoring/oss-landscapes"
        new = {
            **self.entry,
            "id": "new-scope",
            "title": "New scope",
            "requests": ["new-request"],
        }
        (coverage / new["id"]).mkdir()
        (coverage / new["id"] / "registration.json").write_text(p.canonical(new))
        shutil.rmtree(coverage / self.key)
        self.commit()
        model = p.project(self.repo(), "weekly", "20261221T120000Z")
        self.assertEqual(model["counts"]["changed"], 1)
        self.assertEqual(
            {
                (r["scope"], r["basis"])
                for r in model["rows"]
                if r["kind"] == "membership"
            },
            {(self.key, "retired"), ("new-scope", "new")},
        )
        self.assertNotIn(
            "new-scope", [r["scope"] for r in model["rows"] if r["kind"] == "outcome"]
        )

    def test_false_unchanged(self):
        self.seal(self.start, "baseline")
        self.seal(self.end, "unchanged", self.start, version="v2")
        with self.assertRaisesRegex(ValueError, "classification"):
            self.repo().history(self.end)

    def test_false_changed(self):
        self.seal(self.start, "baseline")
        self.seal(self.end, "changed", self.start, reverse=True)
        with self.assertRaisesRegex(ValueError, "classification"):
            self.repo().history(self.end)

    def test_snapshot_classifications(self):
        project = self.snapshot["projects"][0]
        project.update(
            developments=[
                {
                    "id": "release",
                    "title": "Release",
                    "summary": "Initial",
                    "status": "pending",
                    "evidence": [],
                }
            ],
            compatibility={
                "classification": "adapter",
                "rationale": "Initial",
                "confidence": "low",
                "evidence": [],
            },
            forecasts=[
                {
                    "topic": "adoption",
                    "direction": "rising",
                    "basis": "inferred",
                    "horizonMonths": 6,
                    "claim": "Initial",
                    "confidence": 0.5,
                    "evidence": [],
                }
            ],
            ai=[
                {
                    "capability": "search",
                    "scope": "plugin",
                    "mechanism": "Query",
                    "maturity": "proposed",
                    "execution": "local",
                    "evidence": [],
                }
            ],
        )
        original = deepcopy(project)
        self.seal(self.start, "baseline")
        baseline = self.git("rev-parse", "HEAD")
        cases = [
            ("compatibility", "classification", "native", True),
            ("developments", "status", "resolved", True),
            ("forecasts", "direction", "declining", True),
            ("forecasts", "basis", "observed", True),
            ("ai", "maturity", "experimental", True),
            ("forecasts", "claim", "Reworded", False),
            ("snapshot", "observedAt", "2026-12-14T12:00:00Z", False),
        ]
        for section, field, value, changed in cases:
            for status in ("unchanged", "changed"):
                with self.subTest(section=section, field=field, status=status):
                    self.git("checkout", "-q", "--detach", baseline)
                    project = deepcopy(original)
                    self.snapshot["projects"] = [project]
                    target = (
                        self.snapshot if section == "snapshot" else project[section]
                    )
                    if isinstance(target, list):
                        target = target[0]
                    target[field] = value
                    self.seal(self.end, status, self.start)
                    if changed == (status == "changed"):
                        result = self.repo().history(self.end)[-1]["results"][self.key]
                        self.assertEqual(result["status"], status)
                    else:
                        with self.assertRaisesRegex(ValueError, "classification"):
                            self.repo().history(self.end)

    def test_legacy_forecast_comparison(self):
        contract = self.root / "oss-landscapes/contracts/landscape.cue"
        current = contract.read_text()
        # Model a pinned weekly authority that admitted untyped forecasts.
        contract.write_text(
            "\n".join(
                "#WeeklyForecast: {...}"
                if line.startswith("#WeeklyForecast:")
                else line
                for line in current.split("\n")
            )
        )
        self.authority = self.commit()
        forecast = {
            "basis": "inferred",
            "horizonMonths": 6,
            "claim": "Growth",
            "confidence": 0.5,
            "evidence": [],
        }
        self.snapshot["projects"][0]["forecasts"] = [forecast]
        evidence = self.seal(self.start, "baseline")
        contract.write_text(current)
        self.authority = self.commit()
        with self.assertRaises(subprocess.CalledProcessError):
            p.vet(self.root, ".", "#LandscapeRun", evidence)
        forecast.update(topic="adoption", direction="rising")
        self.seal(self.end, "unchanged", self.start)
        gap = self.repo().history(self.end)[-1]["results"][self.key]
        self.assertEqual(gap["status"], "coverage_gap")
        self.assertIn("forecast", gap["reason"])
        last = "20261221T120000Z"
        self.seal(last, "unchanged", self.end)
        self.assertEqual(
            self.repo().history(last)[-1]["results"][self.key]["status"], "unchanged"
        )

    def test_deleted_history(self):
        self.seal(self.start, "baseline")
        first = self.repo()
        self.seal(self.end, "changed", self.start, version="v2")
        last = "20261221T120000Z"
        self.seal(last, "unchanged", self.start)
        with self.assertRaisesRegex(ValueError, "lineage"):
            self.repo().history(last)
        shutil.rmtree(self.root / p.PUBLICATION / "runs" / self.end)
        self.commit()
        with self.assertRaisesRegex(ValueError, "deleted"):
            self.repo().history(last)
        shutil.rmtree(self.root / p.PUBLICATION)
        self.commit()
        with self.assertRaisesRegex(ValueError, "deleted"):
            self.repo().history(last)
        self.assertEqual(len(first.history(self.start)), 1)

    def test_shallow_history(self):
        self.seal(self.start, "baseline")
        shallow = self.temp / "shallow"
        p.command(
            self.temp, "git", "clone", "--depth=1", self.root.as_uri(), str(shallow)
        )
        self.root = shallow
        self.git("remote", "set-url", "origin", "https://github.com/fatb4f/factory")
        with self.assertRaisesRegex(ValueError, "shallow"):
            self.repo().history(self.start)

    def test_fixture_ignores_source_publications(self):
        self.seal(self.start, "baseline")
        source = self.root
        self.root = self.temp / "independent"
        self.initialize(source)
        self.commit()
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "1")
        self.assertEqual(self.repo().history(self.start), [])

    def test_incomplete_and_corrupt_seal(self):
        evidence = self.seal(self.start, "baseline")
        del evidence["results"][self.key]
        with self.assertRaises(subprocess.CalledProcessError):
            p.vet(
                self.root,
                ".",
                "#LandscapePresentationInput",
                {"mode": "weekly", "run": evidence},
            )
        (self.root / p.PUBLICATION / "runs" / self.start / "report.md").write_text(
            "modified"
        )
        self.commit()
        with self.assertRaisesRegex(ValueError, "seal"):
            self.repo().history(self.start)


if __name__ == "__main__":
    unittest.main()
