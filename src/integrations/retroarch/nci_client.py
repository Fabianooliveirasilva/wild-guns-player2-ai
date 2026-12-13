"""Client for RetroArch's Network Control Interface (UDP, default port 55355).

Docs: https://docs.libretro.com/development/retroarch/network-control-interface/
"""

from __future__ import annotations

import logging
import socket

log = logging.getLogger(__name__)


class NciClient:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 55355,
        timeout: float = 0.05,
        sock: socket.socket | None = None,
    ) -> None:
        self._address = (host, port)
        self._timeout = timeout
        self._sock = sock or socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.settimeout(timeout)

    def command(self, text: str) -> str | None:
        """Send a command and return its reply, or None if there was none."""
        self._drain()
        try:
            self._sock.sendto(text.encode("ascii"), self._address)
            data, _ = self._sock.recvfrom(65535)
        except OSError as error:  # timeout, or connection reset on Windows
            log.debug("No reply to %r: %s", text, error)
            return None
        return data.decode("ascii", errors="replace").strip()

    def status(self) -> str | None:
        return self.command("GET_STATUS")

    def read_memory(self, address: int, length: int) -> bytes | None:
        reply = self.command(f"READ_CORE_MEMORY {address:x} {length}")
        return parse_read_memory(reply, address)

    def close(self) -> None:
        self._sock.close()

    def _drain(self) -> None:
        """Discard late replies from earlier timed-out commands."""
        self._sock.setblocking(False)
        try:
            while True:
                self._sock.recvfrom(65535)
        except OSError:
            pass
        finally:
            self._sock.settimeout(self._timeout)


def parse_read_memory(reply: str | None, address: int) -> bytes | None:
    """Parse 'READ_CORE_MEMORY <addr> <hex bytes...>' or its '-1 <error>' form."""
    if reply is None:
        return None
    parts = reply.split()
    if len(parts) < 3 or parts[0] != "READ_CORE_MEMORY":
        log.warning("Unexpected reply: %r", reply)
        return None
    if int(parts[1], 16) != address:
        log.warning("Reply for another address: %r", reply)
        return None
    if parts[2] == "-1":
        log.warning("Memory read failed: %s", " ".join(parts[3:]))
        return None
    return bytes(int(value, 16) for value in parts[2:])
