from __future__ import annotations
import json
import sys
from urllib.request import Request, build_opener
from .transport import Conflict, McpCall, NoRedirect, Object, Unavailable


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


def get(repo_name: str, call: McpCall | None, tool: str, number: int) -> Object:
    if call is None:
        raise Unavailable("MCP host or credential unavailable")
    owner, repo = repo_name.split("/")
    key = "issue_number" if tool == "issue_read" else "pullNumber"
    try:
        result = unpack(call(tool, {"owner": owner, "repo": repo, "method": "get", key: number}))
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
    if url != f"https://github.com/{repo_name}/{expected}/{number}" or obj.get("number") != number:
        raise Conflict("MCP object identity mismatch")
    return dict(obj, html_url=url)
