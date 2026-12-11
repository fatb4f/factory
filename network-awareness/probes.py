"""Load the CUE probe allowlist and run one bounded local read at a time."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess

PROJECT = Path(__file__).resolve().parent
INTERFACE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,14}", re.ASCII)
ADAPTER = re.compile(r"phy[0-9]+", re.ASCII)


class Unavailable(Exception):
    def __init__(self, status, reason):
        self.status = status
        self.reason = reason
        super().__init__(reason)


def cue(*args, data=None):
    binary = shutil.which("cue")
    if binary is None:
        raise SystemExit("CUE is required to load the probe manifest and validate the snapshot.")
    try:
        return subprocess.run(
            [binary, *args], cwd=PROJECT, input=data, capture_output=True,
            text=True, timeout=15, check=True, env={**os.environ, "CUE_REGISTRY": "none"},
        ).stdout
    except (subprocess.SubprocessError, OSError) as exc:
        # Diagnostics from CUE can quote input fields.
        raise SystemExit("CUE failed to load the manifest or validate the snapshot.") from exc


def load_manifest():
    return json.loads(cue("export", ".", "-e", "manifest"))


def validate_snapshot(snapshot_json):
    cue("vet", "-c", "-d", "#Baseline", ".", "json:", "-", data=snapshot_json)


class LocalProbes:
    def __init__(self, manifest, execute=subprocess.run, which=shutil.which):
        self.manifest = manifest
        self.execute = execute
        self.which = which

    @staticmethod
    def _argument(token, argument):
        if token == "@interface" and INTERFACE.fullmatch(argument or ""):
            return argument
        if token == "@adapter" and ADAPTER.fullmatch(argument or ""):
            return argument
        raise Unavailable("unsupported", "not-applicable")

    def _argv(self, template, argument):
        if argument is not None and not any(token.startswith("@") for token in template):
            raise Unavailable("unsupported", "not-applicable")
        return [self._argument(token, argument) if token.startswith("@") else token
                for token in template]

    def command(self, probe, argument=None):
        if probe not in self.manifest["commands"]:
            raise Unavailable("unsupported", "not-applicable")
        spec = self.manifest["commands"][probe]
        argv = self._argv(spec["argv"], argument)
        executable = self.which(argv[0])
        if executable is None:
            raise Unavailable("unsupported", "missing-tool")
        if "busName" in spec:
            try:
                names = {line.split()[0] for line in self.command("bus").splitlines() if line.split()}
            except Unavailable:
                raise Unavailable("unknown", "service-status-unavailable") from None
            if spec["busName"] not in names:
                raise Unavailable("unsupported", "not-running")
        try:
            result = self.execute(
                [executable, *argv[1:]], stdin=subprocess.DEVNULL, capture_output=True,
                text=True, errors="replace", timeout=spec["timeoutSeconds"], check=False,
                env={**os.environ, "LC_ALL": "C", "TERM": "dumb", "NO_COLOR": "1"},
            )
        except subprocess.TimeoutExpired:
            raise Unavailable("failed", "timeout") from None
        except PermissionError:
            raise Unavailable("failed", "permission-denied") from None
        except FileNotFoundError:
            raise Unavailable("unsupported", "missing-tool") from None
        except OSError:
            raise Unavailable("failed", "command-error") from None
        # systemd-detect-virt returns 1 to indicate bare metal.
        if probe == "environment" and result.returncode == 1 and result.stdout.strip() == "none":
            return "none"
        message = (result.stderr + "\n" + result.stdout).lower()
        if result.returncode:
            denied = any(phrase in message for phrase in (
                "permission denied", "operation not permitted", "access denied", "not authorized",
            ))
            raise Unavailable("failed", "permission-denied" if denied else "command-error")
        return result.stdout

    def read(self, probe, argument=None, link=False):
        template = self.manifest["files"][probe]
        if "@interface" in template:
            template = template.replace("@interface", self._argument("@interface", argument))
        elif argument is not None:
            raise Unavailable("unsupported", "not-applicable")
        path = Path(template)
        try:
            if link:
                return path.readlink().name
            return path.read_text(errors="replace").strip()
        except FileNotFoundError:
            raise Unavailable("unsupported", "unavailable") from None
        except PermissionError:
            raise Unavailable("failed", "permission-denied") from None
        except OSError:
            raise Unavailable("failed", "unreadable") from None

    def tool_present(self, name):
        if name not in self.manifest["tools"]:
            raise ValueError("tool is outside the manifest")
        return self.which(name) is not None or (
            name == "iwd" and os.access("/usr/lib/iwd/iwd", os.X_OK)
        )

    def resolver_owner(self):
        try:
            path = Path(self.manifest["files"]["resolvConf"]).resolve(strict=True)
        except FileNotFoundError:
            raise Unavailable("unsupported", "unavailable") from None
        except PermissionError:
            raise Unavailable("failed", "permission-denied") from None
        except (OSError, RuntimeError):
            raise Unavailable("failed", "unreadable") from None
        if path.parent == Path("/run/systemd/resolve"):
            return "systemd-resolved"
        if path.parent == Path("/run/NetworkManager"):
            return "NetworkManager"
        return "other"
