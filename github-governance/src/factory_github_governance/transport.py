from __future__ import annotations
import json
import os
from http.client import HTTPException
from typing import Any, Callable
from urllib.error import HTTPError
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


def github_http(path: str, data: Object | None) -> Object:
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
    except (OSError, HTTPException, ValueError) as exc:
        raise Unavailable("HTTP response unavailable") from exc
