from . import transport
from .transport import Object


def read(path: str) -> Object:
    return transport.github_http(path, None)
