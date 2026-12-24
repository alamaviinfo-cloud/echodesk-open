"""A minimal clamd client (INSTREAM over a UNIX or TCP socket). ClamAV (GPL-2.0) runs on its own
and is only ever talked to over this socket, never linked.

Protocol: `zINSTREAM\\0`, then chunks of `<uint32 big-endian length><bytes>`, then four zero bytes; the reply
ends with NUL: `stream: OK`, `stream: <signature> FOUND`, or `INSTREAM size limit exceeded. ERROR` (clamd's
`StreamMaxLength`). Any error, timeout or unreachable daemon is `Unavailable`: the caller fails closed.
"""

import socket
import struct
from dataclasses import dataclass
from typing import BinaryIO
from urllib.parse import urlparse

CHUNK_BYTES = 64 * 1024
DEFAULT_PORT = 3310


class Unavailable(Exception):
    """clamd could not give a verdict (down, timed out, size limit, protocol error)."""


@dataclass(frozen=True)
class Verdict:
    infected: bool
    signature: str = ""


def _connect(url: str, timeout: float) -> socket.socket:
    parsed = urlparse(url)
    try:
        if parsed.scheme == "unix":
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            sock.connect(parsed.path)
        elif parsed.scheme == "tcp":
            sock = socket.create_connection((parsed.hostname, parsed.port or DEFAULT_PORT), timeout=timeout)
            sock.settimeout(timeout)
        else:
            raise Unavailable(f"unsupported clamd url scheme {parsed.scheme!r}")
    except OSError as exc:
        raise Unavailable("connect") from exc
    return sock


def _reply(sock: socket.socket) -> str:
    data = b""
    while not data.endswith(b"\0"):
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data.rstrip(b"\0").decode("utf-8", "replace").strip()


def parse(reply: str) -> Verdict:
    if reply.endswith("ERROR") or not reply:
        raise Unavailable(reply or "empty reply")
    if reply.endswith("FOUND"):
        signature = reply.removesuffix("FOUND").strip()
        return Verdict(infected=True, signature=signature.split(":", 1)[-1].strip())
    if reply.endswith("OK"):
        return Verdict(infected=False)
    raise Unavailable(reply)


def instream(url: str, source: BinaryIO, *, timeout: float) -> Verdict:
    sock = _connect(url, timeout)
    try:
        sock.sendall(b"zINSTREAM\0")
        while chunk := source.read(CHUNK_BYTES):
            try:
                sock.sendall(struct.pack(">I", len(chunk)) + chunk)
            except OSError:
                # clamd closes the stream once StreamMaxLength is passed; its reply says so.
                break
        else:
            sock.sendall(struct.pack(">I", 0))
        return parse(_reply(sock))
    except OSError as exc:
        raise Unavailable(type(exc).__name__) from exc
    finally:
        sock.close()
