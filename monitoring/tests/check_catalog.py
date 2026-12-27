#!/usr/bin/env python3
"""Exercise catalog authority, coverage and lifecycle boundaries with CUE."""

import copy
from hashlib import sha256
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts/architecture/monitoring-catalog.cue"
REFERENCE = "https://github.com/fatb4f/factory/issues/316"
ACTIVE_WORLD_LEAVES = (
    "engineering-signals",
    "industrial-signals",
    "industrial-constraints",
    "canada-clean-energy",
    "canada-climate-readiness",
)
BLOB_RE = re.compile(r"^https://github\.com/fatb4f/factory/blob/([0-9a-f]{40})/(.+)$")


def vet(data):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "catalog.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return subprocess.run(
            ["cue", "vet", "-c", str(path), str(CONTRACT), "-d", "#MonitoringCatalog"],
            cwd=ROOT, capture_output=True, text=True,
        )


def disposition():
    return {
        "id": "synthetic-review",
        "source": "financial-signals",
        "target": "industrial-signals",
        "action": "archive",
        "state": "proposed",
        "basis": "verified-supersession",
        "evidence": [REFERENCE],
        "coverage": {
            "status": "complete", "method": "exhaustive",
            "paginationExhausted": True, "unresolved": 0,
        },
        "preservation": {"status": "verified", "evidence": [REFERENCE]},
        "authorization": REFERENCE,
    }


def main():
    # Use current authority, never treat an already-generated file as input truth.
    catalog = json.loads(subprocess.check_output(
        ["cue", "export", ".", "-e", "monitoringCatalog", "--out", "json"], cwd=ROOT,
    ))
    good = vet(catalog)
    assert good.returncode == 0, good.stderr

    # Verify observed execution evidence resolves to real committed artifacts
    # and active Wave-1 world leaves have verified non-empty published runs.
    leaves_by_id = {leaf["id"]: leaf for leaf in catalog["leaves"]}
    for leaf_id in ACTIVE_WORLD_LEAVES:
        execution = leaves_by_id[leaf_id]["execution"]
        assert execution["status"] == "observed", f"{leaf_id} should be observed"
        for url in execution["evidence"]:
            match = BLOB_RE.fullmatch(url)
            assert match, f"unexpected observed evidence URL for {leaf_id}: {url}"
            commit, rel_path = match.groups()
            blob_check = subprocess.run(
                ["git", "cat-file", "-e", f"{commit}:{rel_path}"],
                cwd=ROOT, capture_output=True,
            )
            assert blob_check.returncode == 0, f"missing git evidence object {commit}:{rel_path}"
        index_path = ROOT / "monitoring/results" / leaf_id / "index.json"
        assert index_path.is_file(), f"missing published results index for {leaf_id}"
        index = json.loads(index_path.read_text(encoding="utf-8"))
        assert index["latest"] and index["runs"], f"empty execution history for {leaf_id}"
        for run_id, digests in index["runs"].items():
            for ext in ("json", "md"):
                artifact = index_path.parent / f"{run_id}.{ext}"
                assert artifact.is_file(), f"missing published artifact {artifact}"
                assert sha256(artifact.read_bytes()).hexdigest() == digests[ext]
    # This only validates a synthetic declaration; it never performs an action.
    with_review = copy.deepcopy(catalog)
    with_review["dispositions"] = [disposition()]
    good_review = vet(with_review)
    assert good_review.returncode == 0, good_review.stderr

    # Select a live binding even when the catalog contains research-only leaves.
    index = next(i for i, leaf in enumerate(catalog["leaves"]) if leaf["id"] == "engineering-signals")
    task_id, = catalog["leaves"][index]["taskRefs"]
    cases = []

    def case(name, mutate):
        altered = copy.deepcopy(catalog)
        mutate(altered)
        cases.append((name, altered))

    case("wrong monitoring parent", lambda x: x["branch"].update(parent="elsewhere"))
    case("leaf identity collision", lambda x: x["leaves"][2].update(id=x["leaves"][1]["id"]))
    case("missing OSS leaf", lambda x: x["leaves"].pop(0))
    case("missing navigation destination", lambda x: x["leaves"][0].update(content=[]))
    case("dangling task", lambda x: x["leaves"][index].update(taskRefs=["projects.unknown.monitor"]))
    case("unmapped registered task", lambda x: x["leaves"].pop(index))
    case("wrong authority for task", lambda x: x["leaves"][index].update(authorities=["contracts/unit.cue"]))
    case("wrong procedure for task", lambda x: x["leaves"][index].update(procedures=["projects/cyber-incidents/.agents/AGENTS.md"]))
    case("registry identity collision", lambda x: x["registeredTasks"][task_id].update(id="projects.unknown.monitor"))
    case("mapped and excluded task", lambda x: x["excludedTasks"].append({
        "task": task_id, "reason": "synthetic collision",
    }))
    case("false complete bounded search", lambda x: x["coverage"]["repositoryTasks"].update(method="bounded-search"))
    case("false complete unresolved inventory", lambda x: x["coverage"]["repositoryTasks"].update(unresolved=1))
    case("false complete pagination", lambda x: x["coverage"]["repositoryTasks"].update(paginationExhausted=False))
    case("unsupported coverage extension", lambda x: x["coverage"]["repositoryTasks"].update(claimedComplete=True))
    case("unsupported execution extension", lambda x: x["leaves"][0]["execution"].update(inferredRunning=True))
    case("unregistered leaf claims task", lambda x: x["leaves"][0].update(registration="research-only"))
    case("observed run without evidence", lambda x: x["leaves"][0].update(execution={
        "status": "observed", "observedAt": "2026-12-04T00:00:00Z",
    }))

    def unsafe_delete(x):
        item = disposition()
        item.update(action="delete")
        item.pop("authorization")
        item.pop("preservation")
        x["dispositions"] = [item]

    def incomplete_archive(x):
        item = disposition()
        item["coverage"].update(status="partial", reason="Missing pages")
        x["dispositions"] = [item]

    def incomplete_catalog(x):
        x["coverage"]["repositoryTasks"].update(status="partial", reason="Unknown tasks")
        x["dispositions"] = [disposition()]

    def title_obsolescence(x):
        item = disposition()
        item["basis"] = "matching-title"
        x["dispositions"] = [item]

    def applied_without_receipt(x):
        item = disposition()
        item["state"] = "applied"
        x["dispositions"] = [item]

    def dangling_target(x):
        item = disposition()
        item["target"] = "unknown"
        x["dispositions"] = [item]

    case("unsupported destructive disposition", unsafe_delete)
    case("archive from incomplete source inventory", incomplete_archive)
    case("archive from incomplete catalog", incomplete_catalog)
    case("title-only obsolescence", title_obsolescence)
    case("applied without receipt", applied_without_receipt)
    case("dangling consolidation target", dangling_target)

    for name, altered in cases:
        rejected = vet(altered)
        assert rejected.returncode != 0, f"accepted invalid catalog: {name}"
    print(f"Catalog: 2 valid inputs accepted; {len(cases)} adversarial inputs rejected.")


if __name__ == "__main__":
    main()

