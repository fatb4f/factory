"""R0 adapters. Git reads a local checkout and Spaces produces a review-only plan."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path

from generated.models import FactorySection, GitHubSource, PageState, Projection

MAX_BLOB_BYTES = 64 * 1024
MAX_TOTAL_BYTES = 256 * 1024


def digest(markdown: str) -> str:
    return "sha256:" + hashlib.sha256(markdown.encode("utf-8")).hexdigest()


class LocalGitHubSource:
    # Match identity only. Never fetch, expand raw links, or open working-tree paths.
    ORIGIN = re.compile(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([A-Za-z0-9-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?",
        re.IGNORECASE,
    )

    def __init__(self, checkout: Path, source: GitHubSource):
        self.checkout = checkout.resolve(strict=True)
        self.source = source
        origins = (
            self._git("config", "--local", "--get-all", "remote.origin.url")
            .decode()
            .splitlines()
        )
        match = self.ORIGIN.fullmatch(origins[0]) if len(origins) == 1 else None
        if not match or match[1].casefold() != source.repository.casefold():
            raise ValueError(
                "checkout origin does not match the declared GitHub repository"
            )
        revision = (
            self._git("rev-parse", "--verify", source.commit + "^{commit}")
            .decode()
            .strip()
        )
        if revision != source.commit:
            raise ValueError("source is not the exact pinned commit")

    def _git(self, *args: str) -> bytes:
        result = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(self.checkout), *args],
            env={
                **os.environ,
                "GIT_NO_LAZY_FETCH": "1",
                "GIT_LITERAL_PATHSPECS": "1",
                "GIT_TERMINAL_PROMPT": "0",
            },
            capture_output=True,
            timeout=30,
            check=False,
        )
        if result.returncode:
            raise ValueError(f"Git {args[0]} failed against the local checkout")
        return result.stdout

    def read(self, path: str, remaining: int) -> tuple[str, str, int]:
        if any(part in {"", ".", ".."} for part in path.split("/")):
            raise ValueError("invalid source path")
        entry = self._git(
            "ls-tree", "--full-tree", "-z", self.source.commit, "--", path
        )
        header, sep, name = entry.partition(b"\t")
        fields = header.split()
        if (
            not sep
            or name != path.encode("utf-8") + b"\x00"
            or len(fields) != 3
            or fields[0] not in {b"100644", b"100755"}
            or fields[1] != b"blob"
        ):
            raise ValueError(f"source must be a single regular Git blob: {path}")
        oid = fields[2].decode("ascii")
        size = int(self._git("cat-file", "-s", oid))
        if size > min(MAX_BLOB_BYTES, remaining):
            raise ValueError("source byte limit exceeded")
        raw = self._git("cat-file", "blob", oid)
        content = raw.decode("utf-8")
        if any(ord(char) < 32 and char not in "\t\r\n" for char in content):
            raise ValueError(f"source must be plain UTF-8 text: {path}")
        return content, oid, len(raw)


def literal_markdown(content: str) -> str:
    """Keep repository text inside a Markdown fence even if it contains fences."""
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", content)), default=0))
    return f"{fence}text\n{content.rstrip(chr(10))}\n{fence}"


def project(spec: Projection, checkout: Path) -> dict:
    ids = [section.id for section in spec.template.sections]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate template section ID")
    if spec.source.repository.split("/")[1] in {".", ".."}:
        raise ValueError("invalid GitHub repository")
    reader = LocalGitHubSource(checkout, spec.source)
    sections = []
    headers = [f"# {spec.template.title}"]
    remaining = MAX_TOTAL_BYTES
    for section in spec.template.sections:
        headers.append(f"## {section.title}")
        result = {"id": section.id, "title": section.title, "owner": section.owner}
        if isinstance(section, FactorySection):
            content, oid, size = reader.read(section.path, remaining)
            remaining -= size
            markdown = literal_markdown(content)
            headers.append(markdown)
            result["content"] = {
                "markdown": markdown,
                "digest": digest(markdown),
                "source": {
                    "github": spec.source.model_dump(),
                    "path": section.path,
                    "blob": oid,
                    "url": f"https://github.com/{spec.source.repository}/blob/{spec.source.commit}/{section.path}",
                },
            }
        sections.append(result)
    return {
        "apiVersion": "factory.chatgpt-spaces.handoff/v1",
        "template": {"id": spec.template.id, "version": spec.template.version},
        "sections": sections,
        "previewMarkdown": "\n\n".join(headers) + "\n",
    }


def _managed(state: PageState) -> dict[str, str]:
    managed = {entry.id: entry.digest for entry in state.managed}
    if len(managed) != len(state.managed):
        raise ValueError("duplicate managed state ID")
    return managed


def compare_managed(previous, current, desired):
    """Compare mapped logical sections. Any conflict suppresses the replacement batch."""
    conflicts = (set(previous) ^ set(desired)) | (set(current) ^ set(desired))
    changes = []
    for section_id, section in desired.items():
        wanted = section["content"]["digest"]
        if section_id in conflicts or current[section_id] == wanted:
            continue
        if current[section_id] != previous[section_id]:
            conflicts.add(section_id)
        else:
            changes.append(
                {"section": section, "expectedDigest": current[section_id]}
            )
    return conflicts, [] if conflicts else changes


class SpacesPlanAdapter:
    """Compare desired content, a last-confirmed baseline, and a fresh observation."""

    @staticmethod
    def plan(
        spec: Projection, handoff: dict, baseline: PageState, observed: PageState
    ) -> dict:
        if spec.target is None or not spec.policy.admit_copy_to_target:
            raise ValueError(
                "reconciliation needs an explicit target and copy admission"
            )
        if spec.target != baseline.target or spec.target != observed.target:
            raise ValueError(
                "baseline and observation must identify the same declared target"
            )
        previous, current = _managed(baseline), _managed(observed)
        desired = {s["id"]: s for s in handoff["sections"] if s["owner"] == "factory"}
        conflicts, changes = compare_managed(previous, current, desired)
        return {
            "apiVersion": "factory.chatgpt-spaces.plan/v1",
            "target": spec.target.model_dump(by_alias=True),
            "observedRevision": observed.revision,
            "status": (
                "conflict" if conflicts else ("proposed" if changes else "unchanged")
            ),
            "conflicts": sorted(conflicts),
            "replacements": [] if conflicts else changes,
        }
