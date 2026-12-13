"""Player 2 virtual gamepad through RetroArch's Network RetroPad (UDP).

Protocol verified in RetroArch v1.22.2 source (input/input_driver.c/.h):
- Each user listens on UDP port network_remote_base_port + user index (0-based).
- Packet = struct remote_message {int port, device, index, id; uint16_t state},
  20 bytes with padding; one packet changes one button.
- RetroArch reads at most ONE packet per user per frame, so only state
  changes are sent (sending repeats would queue up and add latency).
- A packet of wrong size makes RetroArch clear all of that user's buttons
  in a single frame; release_all() uses this for an immediate stop.
"""

from __future__ import annotations

import logging
import socket
import struct

from controllers.input_mapping.snes import Button

log = logging.getLogger(__name__)

PACKET = struct.Struct("<iiiiH2x")
DEVICE_JOYPAD = 1
CLEAR_ALL_PACKET = b"\x00"
PLAYER_2_INDEX = 1


def encode(button: Button, pressed: bool) -> bytes:
    return PACKET.pack(0, DEVICE_JOYPAD, 0, int(button), 1 if pressed else 0)


class RemotePad:
    def __init__(
        self,
        host: str = "127.0.0.1",
        base_port: int = 55400,
        user_index: int = PLAYER_2_INDEX,
        sock: socket.socket | None = None,
    ) -> None:
        if user_index == 0:
            raise ValueError("The AI must never control Player 1")
        self._address = (host, base_port + user_index)
        self._sock = sock or socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._held: set[Button] = set()

    @property
    def held(self) -> frozenset[Button]:
        return frozenset(self._held)

    def set_buttons(self, buttons: set[Button]) -> int:
        """Make exactly `buttons` held, sending only the differences.

        Releases go first (directions before Y, so the character does not walk
        while still aiming); presses go in id order (Y before directions).
        """
        sent = len(self._held ^ buttons)
        for button in sorted(self._held - buttons, reverse=True):
            self._send(encode(button, False))
        for button in sorted(buttons - self._held):
            self._send(encode(button, True))
        self._held = set(buttons)
        return sent

    def release_all(self) -> None:
        self._held.clear()
        self._send(CLEAR_ALL_PACKET)

    def close(self) -> None:
        try:
            self.release_all()
        finally:
            self._sock.close()

    def __enter__(self) -> RemotePad:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _send(self, packet: bytes) -> None:
        try:
            self._sock.sendto(packet, self._address)
        except OSError as error:
            log.error("Failed to send to %s: %s", self._address, error)
