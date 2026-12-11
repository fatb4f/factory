"""Read-only GitHub transports. Provider choices come from the trusted CUE policy."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

Object = dict[str, Any]
McpCall = Callable[[str, Object], Object]


class Unavailable(Exception):
    """A surface could not supply the requested observation."""


class Conflict(Exception):
    """A returned object contradicts the requested identity or policy."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def direct(path: str, data: Object | None) -> Object:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "factory-governance"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    request = Request(
        f"https://api.github.com/{path}",
        headers=headers,
        data=json.dumps(data).encode() if data is not None else None,
    )
    try:
        with build_opener(NoRedirect).open(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        raise Unavailable(f"HTTP {exc.code}") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise Unavailable("HTTP response unavailable") from exc


def cli(args: list[str], payload: Object | None = None) -> Object:
    # Never place credentials or issue/PR text on the command line.
    try:
        result = subprocess.run(
            ["gh", *args],
            input=json.dumps(payload) if payload else "",
            text=True,
            capture_output=True,
            timeout=25,
            env=dict(os.environ, GH_PROMPT_DISABLED="1", GH_HOST="github.com"),
        )
        if result.returncode:
            raise Unavailable(f"gh exited {result.returncode}")
        return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise Unavailable("gh unavailable or returned incomplete JSON") from exc


def host_call(tool: str, arguments: Object) -> Object:
    """A host dispatches this named tool, returning the MCP result on stdin."""
    print(json.dumps({"tool": tool, "arguments": arguments}), file=sys.stderr, flush=True)
    line = sys.stdin.readline()
    if not line:
        raise Unavailable("MCP host disconnected")
    return json.loads(line)


def rpc_result(response, request_id: int) -> Object:
    # Streamable HTTP permits JSON or a stream of SSE messages. Stop at the
    # response to this request, even if the server leaves the stream open.
    if response.headers.get_content_type() == "text/event-stream":
        parts: list[str] = []
        size = 0
        while True:
            line = response.readline(1024 * 1024)
            size += len(line)
            if size > 4 * 1024 * 1024 or not line:
                raise Unavailable("Incomplete MCP event stream")
            line = line.decode("utf-8").rstrip("\r\n")
            if line.startswith("data:"):
                parts.append(line[5:].lstrip(" "))
            elif not line and parts:
                message = json.loads("\n".join(parts))
                parts.clear()
                if message.get("id") == request_id:
                    break
    else:
        data = response.read(4 * 1024 * 1024 + 1)
        if len(data) > 4 * 1024 * 1024:
            raise Unavailable("MCP response exceeds read limit")
        message = json.loads(data)
    if (
        message.get("jsonrpc") != "2.0"
        or message.get("id") != request_id
        or "error" in message
        or not isinstance(message.get("result"), dict)
    ):
        raise Unavailable("MCP response incomplete or rejected")
    return message["result"]


class RemoteMcp:
    """Read-only Streamable HTTP client for the official GitHub MCP endpoint."""

    endpoint = "https://api.githubcopilot.com/mcp/"
    supported = ("2025-11-25", "2025-06-18", "2025-03-26")

    def __init__(self, token: str):
        self.headers = {
            "Authorization": "Bearer " + token,
            "X-MCP-Readonly": "true",
            "X-MCP-Toolsets": "issues,pull_requests",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        self.sequence = 0
        self.ready = False

    def post(self, method: str, params: Object, notify: bool = False) -> Object:
        msg = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            self.sequence += 1
            msg["id"] = self.sequence
        req = Request(self.endpoint, headers=self.headers, data=json.dumps(msg).encode())
        with build_opener(NoRedirect).open(req, timeout=15) as response:
            if method == "initialize" and response.headers.get("Mcp-Session-Id"):
                self.headers["Mcp-Session-Id"] = response.headers["Mcp-Session-Id"]
            if notify:
                if response.status != 202:
                    raise Unavailable("MCP initialization notification rejected")
                return {}
            return rpc_result(response, self.sequence)

    def __call__(self, tool: str, arguments: Object) -> Object:
        if not self.ready:
            hello = self.post(
                "initialize",
                {
                    "protocolVersion": self.supported[0],
                    "capabilities": {},
                    "clientInfo": {"name": "factory-governance", "version": "1"},
                },
            )
            if hello.get("protocolVersion") not in self.supported or "tools" not in hello.get(
                "capabilities", {}
            ):
                raise Unavailable("MCP tools or protocol version unavailable")
            self.headers["MCP-Protocol-Version"] = hello["protocolVersion"]
            self.post("notifications/initialized", {}, notify=True)
            self.ready = True
        return self.post("tools/call", {"name": tool, "arguments": arguments})


def unpack(result: Object) -> Object:
    if result.get("isError"):
        raise Unavailable("MCP tool returned an error")
    if isinstance(result.get("structuredContent"), dict):
        return result["structuredContent"]
    for block in result.get("content", []):
        if block.get("type") == "text":
            return json.loads(block["text"])
    raise Unavailable("Missing MCP tool output")


class EvidenceSurfaces:
    def __init__(self, repo: str, routing: Object, mcp: McpCall | None = None):
        self.repo = repo
        self.routing = routing
        token = os.environ.get("FACTORY_GITHUB_MCP_TOKEN")
        self.mcp = mcp or (RemoteMcp(token) if token else None)
        self.receipts: list[Object] = []
        self.scope = "handoff"

    def git_head(self, number: int, head: str) -> None:
        ref = f"refs/pull/{number}/head"
        receipt = {
            "scope": "handoff",
            "operation": ref,
            "surface": "git-ls-remote",
            "result": "unavailable",
        }
        self.receipts.append(receipt)
        try:
            result = subprocess.run(
                ["git", "ls-remote", "--exit-code", f"https://github.com/{self.repo}.git", ref],
                capture_output=True,
                text=True,
                timeout=15,
                stdin=subprocess.DEVNULL,
                env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
            )
        except (OSError, subprocess.TimeoutExpired):
            return
        if result.returncode or not re.fullmatch(
            r"[0-9a-f]{40}\s+" + re.escape(ref), result.stdout.strip()
        ):
            return
        if result.stdout.split()[0] != head:
            receipt["result"] = "conflict"
            raise Conflict("Git pull ref disagrees with the supplied PR head")
        receipt["result"] = "observed"

    def mcp_get(self, tool: str, number: int) -> Object:
        if self.mcp is None:
            raise Unavailable("MCP host or credential unavailable")
        owner, repo = self.repo.split("/")
        key = "issue_number" if tool == "issue_read" else "pullNumber"
        try:
            result = unpack(self.mcp(tool, {"owner": owner, "repo": repo, "method": "get", key: number}))
        except (Unavailable, Conflict):
            raise
        except Exception as exc:
            # SDK transport groups may include credentials or untrusted response text.
            raise Unavailable(f"MCP call unavailable ({type(exc).__name__})") from exc
        obj = result.get("issue" if tool == "issue_read" else "pull_request", result)
        expected = "issues" if tool == "issue_read" else "pull"
        url = obj.get("html_url", obj.get("url"))
        if not url:
            raise Unavailable("MCP projection omitted object identity")
        if url != f"https://github.com/{self.repo}/{expected}/{number}" or obj.get("number") != number:
            raise Conflict("MCP object identity mismatch")
        return dict(obj, html_url=url)

    def read(self, path: str, data: Object | None) -> Object:
        suffix = path.removeprefix(f"repos/{self.repo}/")
        match = re.fullmatch(r"(issues|pulls)/(\d+)", suffix)
        operation = "graphql" if path == "graphql" else "rest"
        if match:
            operation = "issue" if match[1] == "issues" else "pr"
        label = suffix
        if data and path == "graphql":
            query = re.match(r"query (\w+)\(", data.get("query", ""))
            if query:
                label = f"graphql/{query[1]}"
        for surface in self.routing[operation]:
            receipt = {
                "scope": self.scope,
                "operation": label,
                "surface": surface,
                "result": "unavailable",
            }
            self.receipts.append(receipt)
            try:
                if surface == "github-mcp":
                    tool = "issue_read" if operation == "issue" else "pull_request_read"
                    obj = self.mcp_get(tool, int(match[2]))
                elif surface == "gh-pr-view":
                    view = cli(
                        [
                            "pr",
                            "view",
                            match[2],
                            "--repo",
                            f"github.com/{self.repo}",
                            "--json",
                            "number,url,headRefOid,baseRefOid,baseRefName,body,state,isDraft",
                        ]
                    )
                    obj = {
                        "number": view["number"],
                        "html_url": view["url"],
                        "head": {"sha": view["headRefOid"]},
                        "base": {"ref": view["baseRefName"], "sha": view["baseRefOid"]},
                        "body": view["body"],
                        "state": view["state"].lower(),
                        "draft": view["isDraft"],
                    }
                elif surface.startswith("gh-api-"):
                    args = ["api", "--hostname", "github.com", path]
                    obj = cli(args + (["--input", "-"] if data else ["--method", "GET"]), data)
                elif surface in ("github-rest", "github-graphql"):
                    obj = direct(path, data)
                else:
                    raise ValueError("Unknown evidence surface")
                if not isinstance(obj, dict) or (
                    operation == "graphql"
                    and (
                        obj.get("errors") or not isinstance((obj.get("data") or {}).get("repository"), dict)
                    )
                ):
                    raise Unavailable("Partial API response")
                if match:
                    expected = "issues" if operation == "issue" else "pull"
                    if not obj.get("html_url"):
                        raise Unavailable("Projection omitted identity")
                    if obj.get("html_url") != f"https://github.com/{self.repo}/{expected}/{match[2]}":
                        raise Conflict("Returned object identity mismatch")
                    if operation == "pr":
                        if (
                            not isinstance(obj["draft"], bool)
                            or not isinstance(obj["base"]["ref"], str)
                            or not all(
                                re.fullmatch("[0-9a-f]{40}", obj[k]["sha"]) for k in ("head", "base")
                            )
                        ):
                            raise Unavailable("Incomplete PR revision or readiness")
                        # Canonicalize fields across REST, MCP and gh before revision comparisons.
                        obj = {
                            "head": {"sha": obj["head"]["sha"]},
                            "base": {"ref": obj["base"]["ref"], "sha": obj["base"]["sha"]},
                            "body": obj["body"],
                            "draft": obj["draft"],
                            "state": obj["state"].lower(),
                        }
                    else:
                        if not isinstance(obj["body"], str) or not isinstance(obj["state"], str):
                            raise Unavailable("Incomplete issue projection")
                        obj["state"] = obj["state"].lower()
                receipt["result"] = "observed"
                return obj
            except Conflict:
                receipt["result"] = "conflict"
                raise
            except (Unavailable, TypeError, AttributeError, KeyError, ValueError) as exc:
                receipt["detail"] = str(exc) if isinstance(exc, Unavailable) else "Incomplete projection"
        raise Unavailable(f"No configured surface returned complete {operation} evidence")
