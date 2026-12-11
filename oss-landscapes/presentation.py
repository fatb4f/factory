"""Offline OSS review. All evidence paths resolve in the requested Git commit."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path, PurePosixPath
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "./oss-landscapes/contracts"
CORE = "./contracts/workers/upstream-monitor"
PUBLICATION = "oss-landscapes/upstream-monitor"
OUTCOMES = ("baseline", "changed", "unchanged", "coverage_gap")
LEGACY_FORECAST_GAP = "Legacy forecast lacks a typed topic or direction"
STAMP = "%Y%m%dT%H%M%SZ"


def command(cwd, *args, data=None):
    return subprocess.run(
        args,
        cwd=cwd,
        input=data,
        capture_output=True,
        check=True,
        timeout=120,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "CUE_REGISTRY": "none"},
    ).stdout


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def vet(root, package, definition, value):
    command(
        root,
        "cue",
        "vet",
        "-c",
        package,
        "json:",
        "-",
        "-d",
        definition,
        data=canonical(value).encode(),
    )


def material_projection(value, fields):
    """Apply the CUE field selection, treating nested lists as unordered sets."""
    if isinstance(value, list):
        items = [material_projection(item, fields) for item in value]
        return sorted({canonical(item): item for item in items}.values(), key=canonical)
    if fields is True:
        return value
    if fields is False:
        return None
    projected = {}
    for key, item in value.items():
        selection = fields.get(key, fields.get("*"))
        if selection is not None and item != []:
            projected[key] = material_projection(item, selection)
    return projected


def comparable_research(result):
    projects = list(result["snapshot"]["projects"])
    projects.extend(result.get("training", {}).get("projects", {}).values())
    return all(
        "topic" in forecast and "direction" in forecast
        for project in projects
        for forecast in project.get("forecasts", [])
    )


def run_id(value):
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", value):
        raise ValueError("invalid run ID")
    datetime.strptime(value, STAMP)
    return value


class Repository:
    def __init__(self, root, revision, temp):
        self.root = root
        self.revision = revision
        self.temp = temp
        origin = self.git("remote", "get-url", "origin").decode().strip()
        if not re.fullmatch(
            r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)fatb4f/factory(?:\.git)?/?",
            origin,
        ):
            raise ValueError("expected the Factory repository")
        self.check_revision(revision)

    def git(self, *args):
        return command(self.root, "git", "--no-replace-objects", *args)

    def check_revision(self, revision):
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("expected a full commit SHA")
        if (
            self.git("rev-parse", "--verify", revision + "^{commit}").decode().strip()
            != revision
        ):
            raise ValueError("invalid authority commit")
        self.git("merge-base", "--is-ancestor", revision, self.revision)

    def checkout(self, revision):
        self.check_revision(revision)
        checkout = self.temp / revision
        if not checkout.exists():
            command(
                self.root,
                "git",
                "clone",
                "-q",
                "--shared",
                "--no-checkout",
                str(self.root),
                str(checkout),
            )
            command(
                checkout,
                "git",
                "-c",
                "core.hooksPath=/dev/null",
                "checkout",
                "-q",
                "--detach",
                revision,
            )
        return checkout

    def blob(self, path, revision=None):
        if any(p in ("", ".", "..") for p in path.split("/")):
            raise ValueError("invalid evidence path")
        entry = self.git(
            "--literal-pathspecs",
            "ls-tree",
            "-z",
            revision or self.revision,
            "--",
            path,
        )
        header, _, name = entry.partition(b"\t")
        if name != path.encode() + b"\0" or not header.startswith(
            (b"100644 blob ", b"100755 blob ")
        ):
            raise ValueError("missing regular evidence blob")
        oid = header.split()[-1].decode()
        return self.git("cat-file", "blob", oid), oid

    def link(self, path):
        return f"https://github.com/fatb4f/factory/blob/{self.revision}/{quote(path, safe='/')}"

    def schedule(self, revision):
        return parse(
            command(
                self.checkout(revision), "cue", "export", ".", "-e", "landscapeSchedule"
            )
        )

    def bundle(self, stamp):
        directory = f"{PUBLICATION}/runs/{run_id(stamp)}"
        manifest_path = directory + "/manifest.json"
        manifest = parse(self.blob(manifest_path)[0])
        creations = (
            self.git(
                "log",
                "--format=%H",
                "--full-history",
                "--diff-filter=A",
                self.revision,
                "--",
                manifest_path,
            )
            .decode()
            .splitlines()
        )
        if len(creations) != 1 or self.git(
            "rev-parse", f"{creations[0]}:{directory}"
        ) != self.git("rev-parse", f"{self.revision}:{directory}"):
            raise ValueError("published bundle differs from its original seal")
        authority = manifest["authority_revision"]
        checkout = self.checkout(authority)
        vet(checkout, CORE, "#RunBundleManifestV3", manifest)
        if (
            manifest["profile_id"],
            manifest["run_id"],
            manifest["qualification_state"],
        ) != ("oss-landscapes", stamp, "executable_validated"):
            raise ValueError("bundle identity or qualification mismatch")
        expected = {
            "report": "report.md",
            "summary": "summary.md",
            "evidence": "evidence.json",
        }
        artifacts = manifest["artifacts"]
        if (
            len(artifacts) != len(expected)
            or {a["kind"]: a["filename"] for a in artifacts} != expected
        ):
            raise ValueError("incomplete artifact manifest")
        for artifact in artifacts:
            raw, oid = self.blob(directory + "/" + artifact["filename"])
            if oid != artifact["gitBlobSHA"]:
                raise ValueError("artifact seal mismatch")
            if artifact["kind"] == "evidence":
                evidence = parse(raw)
        vet(checkout, ".", "#LandscapeRun", evidence)
        if (
            evidence["authority_revision"],
            evidence["run_id"],
            evidence["terminal_state"],
        ) != (authority, stamp, manifest["terminal_state"]) or evidence[
            "schedule"
        ] != self.schedule(authority):
            raise ValueError("run does not match sealed identity or authority schedule")
        return evidence

    def history(self, expected):
        pointer_path = PUBLICATION + "/latest.json"
        runs_path = PUBLICATION + "/runs"
        if self.git("rev-parse", "--is-shallow-repository").strip() == b"true":
            roots = self.git("rev-list", "--max-parents=0", self.revision).splitlines()
            for root in roots:
                header = self.git("cat-file", "commit", root.decode()).split(
                    b"\n\n", 1
                )[0]
                if any(line.startswith(b"parent ") for line in header.splitlines()):
                    raise ValueError(
                        "incomplete publication history at shallow boundary"
                    )
        deleted = self.git(
            "log",
            "--full-history",
            "--diff-merges=separate",
            "--no-renames",
            "--diff-filter=D",
            "--format=%H",
            "-1",
            self.revision,
            "--",
            f":(glob){runs_path}/*/manifest.json",
        )
        if deleted.strip():
            raise ValueError("sealed bundle deleted from publication history")
        if not self.git("ls-tree", self.revision, "--", pointer_path):
            if self.git("ls-tree", self.revision, "--", runs_path):
                raise ValueError("run directory without latest pointer")
            return []
        pointer = parse(self.blob(pointer_path)[0])
        stamp = run_id(pointer["run_id"])
        directory = f"{runs_path}/{stamp}"
        directory_entries = self.git(
            "ls-tree", "--name-only", "-z", self.revision + ":" + runs_path
        )
        stamps = sorted(run_id(s.decode()) for s in directory_entries.split(b"\0") if s)
        if not stamps or stamps[-1] != stamp or stamp != expected:
            raise ValueError("stale latest pointer for requested run")
        vet(self.checkout(self.revision), CORE, "#LatestRunPointer", pointer)
        if (
            pointer["profile_id"],
            pointer["bundle_path"],
            pointer["manifest_path"],
        ) != ("oss-landscapes", directory, directory + "/manifest.json"):
            raise ValueError("pointer does not identify its bundle")
        definition = parse(
            command(ROOT, "cue", "export", PACKAGE, "-e", "materialComparison")
        )
        history = []
        good = {}
        for key in stamps:
            run = self.bundle(key)
            for scope, result in run["results"].items():
                if result["status"] == "coverage_gap":
                    continue
                sources = set(result["registration"]["sources"])
                material = (
                    material_projection(result, definition["fields"])
                    if comparable_research(result)
                    else None
                )
                previous = good.get(scope)
                baseline = previous and previous[1] == sources
                if baseline:
                    if (
                        result["status"] == "baseline"
                        or result.get("baselineRun") != previous[0]
                    ):
                        raise ValueError("invalid per-scope comparison lineage")
                    if material is None or previous[2] is None:
                        # Keep the sealed predecessor for lineage. Only the displayed
                        # comparison becomes a gap; a typed snapshot can anchor the next run.
                        run["results"][scope] = {
                            "registration": result["registration"],
                            "status": "coverage_gap",
                            "reason": LEGACY_FORECAST_GAP,
                        }
                    elif (material != previous[2]) != (result["status"] == "changed"):
                        raise ValueError(
                            "classification contradicts material observations"
                        )
                elif result["status"] != "baseline":
                    raise ValueError("missing initial baseline")
                good[scope] = (key, sources, material)
            history.append(run)
        if (
            pointer.get("authority_revision", history[-1]["authority_revision"])
            != history[-1]["authority_revision"]
        ):
            raise ValueError("pointer authority mismatch")
        if "publication_revision" in pointer:
            self.check_revision(pointer["publication_revision"])
            for file in ("manifest.json", "report.md", "summary.md", "evidence.json"):
                path = directory + "/" + file
                if (
                    self.blob(path, pointer["publication_revision"])[1]
                    != self.blob(path)[1]
                ):
                    raise ValueError("publication revision mismatch")
        return history


# Presentation is for public evidence. Omit likely credentials, private contact
# details and signed locators from literal cells as well as from HTML.
PRIVATE_TEXT = re.compile(
    r"(?i)(?:-----BEGIN [^\n]*PRIVATE KEY|\b(?:bearer|basic)\s+[A-Za-z0-9+/_.=-]+"
    r"|\b(?:api[_-]?key|password|token|secret)\s*[:=]\s*\S+"
    r"|\b(?:github_pat_|gh[pousr]_|sk-)[A-Za-z0-9_-]{12,}"
    r"|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}"
    r"|https?://[^\s]+[?@#])"
)


def public_value(value):
    if isinstance(value, str):
        return "[redacted]" if PRIVATE_TEXT.search(value) else value
    if isinstance(value, list):
        return [public_value(item) for item in value]
    if isinstance(value, dict):
        return {key: public_value(item) for key, item in value.items()}
    return value


def row(section, scope, kind, basis, value, source=None):
    value = public_value(value)
    result = {
        "section": section,
        "scope": scope,
        "kind": kind,
        "basis": basis,
        "value": value if isinstance(value, str) else canonical(value),
    }
    if source:
        result["source"] = source
    return result


def findings(review, source):
    snapshot = review["snapshot"]
    scope = snapshot["id"]
    rows = []

    def add(kind, basis, value):
        rows.append(row("findings", scope, kind, basis, value, source))

    for project in snapshot["projects"]:

        def claim(kind, basis, value, project_id=project["id"]):
            add(kind, basis, {"project": project_id, "detail": value})

        for item in project["developments"]:
            basis = "reported development" if item["evidence"] else "unknown"
            claim("development", basis, item)
        for forecast in project.get("forecasts", []):
            claim(
                "forecast",
                forecast["basis"] if forecast["evidence"] else "unknown",
                forecast,
            )
        ai = [item for item in project.get("ai", []) if item["evidence"]]
        for item in ai:
            claim("ai", "evidenced", item)
        if not ai:
            claim("ai", "unknown", "unknown")
        fit = project.get("compatibility", {})
        claim(
            "compatibility",
            fit["classification"] if fit.get("evidence") else "unknown",
            fit if fit.get("evidence") else "unknown",
        )
    for item in snapshot.get("convergence", []):
        add("convergence", "assessment" if item["evidence"] else "unknown", item)
    if "training" in review:
        training = review["training"]
        for project, assessment in training["projects"].items():
            # Keep authorization, private artifacts and lab reproduction details out of the brief.
            for field in (
                "findings",
                "forecasts",
                "ai",
                "momentum",
                "stage",
                "maturity",
                "domains",
                "benchmarks",
                "functionalQuality",
            ):
                add(
                    "training", field, {"project": project, "detail": assessment[field]}
                )
            for competency in assessment["competencies"]:
                add(
                    "training",
                    "competency",
                    {
                        "project": project,
                        "detail": {
                            k: competency[k]
                            for k in ("domain", "criterion", "status", "evidence")
                            if k in competency
                        },
                    },
                )
        for field in ("offers", "benchmarkGaps"):
            add("training", field, training[field])
    return rows


def standards(repo, run, source):
    checkout = repo.checkout(run["authority_revision"])
    adapter = "projects/cyber-incidents/upstream-monitor/weekly.py"
    path = f"{PUBLICATION}/runs/{run['run_id']}/evidence.json"
    candidate = repo.temp / "candidate.json"
    candidate.write_bytes(repo.blob(path)[0])
    try:
        aggregate = parse(
            command(checkout, sys.executable, "-I", str(ROOT / adapter), str(candidate))
        )
    except (subprocess.SubprocessError, OSError, ValueError):
        return row(
            "standards",
            "",
            "gap",
            "reporting gap",
            "Pinned standards and Cyber rollup unavailable",
            source,
        )
    if any(
        run["results"][scope].get("reason") == LEGACY_FORECAST_GAP
        for scope in aggregate["standards"]
    ):
        return row("standards", "", "gap", "reporting gap", LEGACY_FORECAST_GAP, source)
    return row("standards", "", "standards", "published aggregate", aggregate, source)


def project(repo, mode, expected=None, receipt=None):
    layout = parse(command(ROOT, "cue", "export", PACKAGE, "-e", "presentationLayout"))
    result = {
        "template": layout,
        "revision": repo.revision,
        "mode": mode,
        "rows": [],
        "questions": [],
    }
    rows = result["rows"]
    registry = repo.schedule(repo.revision)["landscapes"]
    if mode == "weekly":
        history = repo.history(run_id(expected))
        if not history:
            result["mode"] = "registry"
            rows.append(row("qualification", "", "gap", "missing run", expected))
        else:
            run = history[-1]
            path = f"{PUBLICATION}/runs/{run['run_id']}/evidence.json"
            source = repo.link(path)
            historical = run["schedule"]["landscapes"]
            counts = Counter(v["status"] for v in run["results"].values())
            result.update(
                run=run["run_id"], counts={key: counts[key] for key in OUTCOMES}
            )
            rows.append(
                row(
                    "coverage",
                    "",
                    "qualification",
                    "authority revision",
                    run["authority_revision"],
                    source,
                )
            )
            for scope in sorted(registry.keys() ^ historical.keys()):
                rows.append(
                    row(
                        "coverage",
                        scope,
                        "membership",
                        "new" if scope in registry else "retired",
                        scope,
                    )
                )
            for scope, record in run["results"].items():
                rows.append(
                    row(
                        "findings",
                        scope,
                        "outcome",
                        record["status"],
                        record.get("baselineRun", run["run_id"]),
                        source,
                    )
                )
                if record["status"] == "coverage_gap":
                    last = next(
                        (
                            prior["results"][scope]["snapshot"]["observedAt"]
                            for prior in reversed(history[:-1])
                            if "snapshot" in prior["results"].get(scope, {})
                        ),
                        None,
                    )
                    rows.append(
                        row(
                            "findings",
                            scope,
                            "gap",
                            "coverage_gap",
                            {"reason": record["reason"], "lastGood": last},
                            source,
                        )
                    )
                else:
                    rows.extend(findings(record, source))
                    for obs in record["observations"]:
                        rows.append(
                            row(
                                "findings",
                                scope,
                                "observation",
                                obs["channel"],
                                obs,
                                source,
                            )
                        )
            rows.append(standards(repo, run, source))
            rows.append(
                row(
                    "qualification",
                    "",
                    "qualification",
                    "verified bundle",
                    run["run_id"],
                    repo.link(str(PurePosixPath(path).with_name("manifest.json"))),
                )
            )
    elif mode == "manual":
        raw, _ = repo.blob(receipt)
        review = parse(raw)
        vet(repo.checkout(repo.revision), ".", "#LandscapeReview", review)
        rows.extend(findings(review, repo.link(receipt)))
        rows.append(
            row(
                "qualification",
                review["snapshot"]["id"],
                "qualification",
                "validated manual request",
                review["request"],
                repo.link(receipt),
            )
        )
    if result["mode"] == "registry":
        for scope, entry in registry.items():
            path = f"monitoring/oss-landscapes/{scope}/registration.json"
            if parse(repo.blob(path)[0]) != entry:
                raise ValueError("registry projection differs from registration")
            rows.append(
                row(
                    "coverage",
                    scope,
                    "registration",
                    "registered",
                    entry,
                    repo.link(path),
                )
            )
    order = layout["weekly"].index
    detail = {k: i for i, k in enumerate(layout["detail"])}
    rows.sort(
        key=lambda r: (
            order(r["section"]),
            r["scope"],
            detail.get(r["kind"], -1),
            canonical(r),
        )
    )
    for basis, prompt in (
        ("coverage_gap", "What evidence would resolve the coverage gap?"),
        ("changed", "Which reported change warrants follow-up?"),
        ("inferred", "Which assumption should be checked?"),
    ):
        candidates = {
            (r["scope"], r["source"])
            for r in rows
            if r["basis"] == basis and r["scope"]
        }
        for scope, source in sorted(candidates):
            if len(result["questions"]) < 5:
                result["questions"].append(
                    {"scope": scope, "text": prompt, "source": source}
                )
    vet(ROOT, PACKAGE, "#Presentation", result)
    return result


def render(model, detail=None):
    """Both layouts use the same escaped literal cells. Only verified paths become anchors."""
    chunks = [
        "<!doctype html><meta charset=utf-8><title>OSS landscape review</title>",
        "<h1>OSS landscape review</h1>",
        "<p>" + escape(model["revision"]) + "</p>",
    ]
    if "counts" in model:
        chunks.append(
            "<p>" + escape(model["run"] + " " + canonical(model["counts"])) + "</p>"
        )
    for section in model["template"]["weekly"]:
        chunks.append(
            "<h2>" + escape(section.title()) + "</h2><table><thead><tr>"
            "<th>Scope</th><th>Kind</th><th>Basis</th><th>Detail</th><th>Evidence</th>"
            "</tr></thead><tbody>"
        )
        for r in model["rows"]:
            if r["section"] != section or detail and r["scope"] not in ("", detail):
                continue
            cells = "".join(
                "<td>" + escape(r[key]) + "</td>"
                for key in ("scope", "kind", "basis", "value")
            )
            link = (
                '<a href="' + escape(r["source"], quote=True) + '">Evidence</a>'
                if "source" in r
                else ""
            )
            chunks.append("<tr>" + cells + "<td>" + link + "</td></tr>")
        chunks.append("</tbody></table>")
    chunks.append("<h2>Dot review</h2><ul>")
    for q in model["questions"]:
        if not detail or q["scope"] == detail:
            chunks.append(
                '<li><a href="'
                + escape(q["source"], quote=True)
                + '">'
                + escape(q["scope"])
                + "</a> "
                + escape(q["text"])
                + "</li>"
            )
    chunks.append("</ul><h2>Decision notes</h2>")
    return "\n".join(chunks)


def outline(model, detail=None):
    template = model["template"]
    sections = []
    for section in template["weekly"]:
        rows = [
            r
            for r in model["rows"]
            if r["section"] == section and (not detail or r["scope"] in ("", detail))
        ]
        content = {"rows": rows}
        if section == "coverage":
            content.update(
                {
                    k: model[k]
                    for k in ("revision", "mode", "run", "counts")
                    if k in model
                }
            )
        if section == "qualification":
            content["questions"] = [
                q for q in model["questions"] if not detail or q["scope"] == detail
            ]
        digest = hashlib.sha256(canonical(content).encode()).hexdigest()
        sections.append(
            {
                "id": section,
                "title": section.title(),
                "owner": "factory",
                "content": {**content, "digest": "sha256:" + digest},
            }
        )
    return {
        "version": template["version"],
        "detail": detail,
        "sections": sections + [template["decisionNotes"]],
    }


def review_plan(page, baseline, observed):
    """Local logical observations only. No target bindings or native block contents required."""
    sys.path.insert(0, str(ROOT / "spaces"))
    from adapters import compare_managed

    desired = {s["id"]: s for s in page["sections"] if s["owner"] == "factory"}
    digests = []
    for state in (baseline, observed):
        if (state["version"], state["detail"]) != (page["version"], page["detail"]):
            return {
                "status": "conflict",
                "conflicts": ["template migration"],
                "replacements": [],
            }
        mapped = {}
        for block in state["managed"]:
            key = block["id"]
            if (
                key in mapped
                or key not in desired
                or block["title"] != desired[key]["title"]
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", block["digest"])
            ):
                return {
                    "status": "conflict",
                    "conflicts": ["block mapping"],
                    "replacements": [],
                }
            mapped[key] = block["digest"]
        digests.append(mapped)
    conflicts, changes = compare_managed(*digests, desired)
    return {
        "status": "conflict" if conflicts else "proposed" if changes else "unchanged",
        "conflicts": sorted(conflicts),
        "replacements": changes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", help="reviewed full Factory commit SHA")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--weekly", metavar="EXPECTED_RUN")
    modes.add_argument("--manual", metavar="PINNED_RECEIPT_PATH")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--html", action="store_true")
    formats.add_argument("--outline", action="store_true")
    formats.add_argument(
        "--review", nargs=2, type=Path, metavar=("BASELINE", "OBSERVED")
    )
    parser.add_argument(
        "--detail", metavar="SCOPE", help="render the landscape detail HTML layout"
    )
    args = parser.parse_args()
    mode = "weekly" if args.weekly else "manual" if args.manual else "registry"
    try:
        with tempfile.TemporaryDirectory() as temp:
            repo = Repository(ROOT, args.revision, Path(temp))
            model = project(repo, mode, args.weekly, args.manual)
            if args.detail and not any(
                r["scope"] == args.detail for r in model["rows"]
            ):
                raise ValueError("unknown landscape detail ID")
            if args.review or args.outline:
                page = outline(model, args.detail)
                if args.review:
                    plan = review_plan(
                        page, *(parse(path.read_bytes()) for path in args.review)
                    )
                    print(canonical(plan))
                    return int(plan["status"] == "conflict")
                print(canonical(page))
            else:
                print(
                    render(model, args.detail)
                    if args.html or args.detail
                    else canonical(model)
                )
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Presentation unavailable: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
