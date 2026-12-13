"""Exercise the staged output and the distinction between schema and intent."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "compute" / "activate_desktop.py"
COMMAND = [
    "uv", "run", "--locked", "--offline", "--no-python-downloads", "--no-config",
    "--python", sys.executable, str(SCRIPT),
]


def export(expression):
    return json.loads(subprocess.check_output(
        ["cue", "export", "./compute", "-e", expression], cwd=ROOT,
    ))


def validate(document, schema="#DesktopSettings"):
    return subprocess.run(
        ["cue", "vet", "-c", "./compute", "json:", "-", "-d", schema],
        input=json.dumps(document), text=True, capture_output=True, cwd=ROOT,
    )


def test_locked_activation_is_reproducible_and_isolated(tmp_path):
    home = tmp_path / "client"
    home.mkdir()
    (home / "config.toml").write_bytes(b"# keep\n")
    environment = dict(os.environ, CODEX_HOME=str(home), TMPDIR=str(tmp_path))

    def activate():
        output = subprocess.check_output(COMMAND, cwd=tmp_path, env=environment, text=True)
        directory = Path(output.strip())
        assert directory.parent == tmp_path and directory != home
        return directory, {p.name: p.read_bytes() for p in directory.iterdir()}

    first, files = activate()
    second, repeated = activate()
    assert first != second and files == repeated
    assert {p.name: p.read_bytes() for p in home.iterdir()} == {"config.toml": b"# keep\n"}

    settings = json.loads(files.pop("desktop-settings.json"))
    assert settings == export("desktopSettings")
    assert settings["compute"] == {
        "disposition": export("admission.disposition"),
        "domainWork": export("domain.domainWork"),
    }
    assert settings["mode"] == "preview-only"
    assert set(files) == {
        "chatgpt-account.md", "chatgpt-project.md", "codex-personal.md",
        "codex-repository.md", "review-rules.md", "review-plugin.md",
        "codex-user.toml", "codex-project.toml",
    }
    for group in ("instructions", "configuration", "reviews"):
        for target in settings[group].values():
            if "preview" in target:
                preview = target["preview"]
                text = files.pop(preview["file"]).decode()
                if preview["format"] == "toml":
                    assert tomllib.loads(text) == preview["value"]
                else:
                    assert text == preview["value"] + "\n"
    assert not files

    # CUE can fill in constants missing from a document. Compare full outputs
    # to catch omissions as well as changes to the rendered files.
    def compare():
        return subprocess.run(
            ["git", "diff", "--no-index", "--exit-code", "--", str(first), str(second)],
            cwd=tmp_path, capture_output=True,
        )

    assert compare().returncode == 0
    del settings["worktrees"]
    (second / "desktop-settings.json").write_text(json.dumps(settings), encoding="utf-8")
    (second / "review-plugin.md").unlink()
    drift = compare()
    assert drift.returncode == 1
    assert b"worktrees" in drift.stdout and b"review-plugin.md" in drift.stdout


def test_output_drift_can_be_well_typed():
    settings = export("desktopSettings")
    settings["instructions"]["codex"]["preview"]["value"] = "Stale guidance"
    assert validate(settings).returncode == 0
    mismatch = validate(settings, "desktopSettings")
    assert mismatch.returncode != 0 and "instructions.codex.preview.value" in mismatch.stderr


@pytest.mark.parametrize("path,value", [
    ("mode", "apply"),
    ("compute.domainWork", "runtime"),
    ("instructions.chatgpt.storage", "selected-machine"),
    ("instructions.codex.preview.file", "../AGENTS.md"),
    ("instructions.project.preview.value", "  "),
    ("configuration.user.preview.value.worktree_root", "somewhere"),
    ("configuration.project.preview.value.project_doc_max_bytes", -1),
    ("worktrees.preferences.path", "config.toml"),
    ("reviews.plugin.storage", "account"),
    ("reviews.automatic.preview", {"file": "automatic.toml"}),
    ("reviews.localModel.file", "codex-project.toml"),
    ("reviews.repository.path", "$CODEX_HOME/AGENTS.md"),
])
def test_reject_invalid_projection(path, value):
    settings = export("desktopSettings")
    parent = settings
    *parts, field = path.split(".")
    for part in parts:
        parent = parent[part]
    parent[field] = value
    result = validate(settings)
    assert result.returncode != 0 and path in result.stderr, result.stderr


def test_activation_refuses_a_destination(tmp_path):
    destination = tmp_path / "config.toml"
    destination.write_bytes(b"# keep\n")
    result = subprocess.run([*COMMAND, str(destination)], cwd=tmp_path, capture_output=True)
    assert result.returncode != 0 and b"takes no arguments" in result.stderr
    assert destination.read_bytes() == b"# keep\n"
