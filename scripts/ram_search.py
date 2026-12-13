"""Find Annie's position and crosshair addresses by moving Player 2.

Run with a stage in progress. Writes the candidates and a screenshot request;
it only sends Player 2 input and reads RAM.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from controllers.input_mapping.snes import Button  # noqa: E402
from controllers.virtual_gamepad.remote_pad import RemotePad  # noqa: E402
from integrations.retroarch.nci_client import NciClient  # noqa: E402
from perception.ram_search import DOWN, SAME, UP, search  # noqa: E402

WRAM_SIZE = 0x20000
CHUNK = 0x1000


def snapshot(nci: NciClient) -> bytes:
    data = bytearray()
    for offset in range(0, WRAM_SIZE, CHUNK):
        chunk = nci.read_ram(offset, CHUNK)
        if chunk is None or len(chunk) != CHUNK:
            raise RuntimeError(f"RAM read failed at {offset:#x}")
        data += chunk
    return bytes(data)


def run(nci: NciClient, pad: RemotePad, steps: list[tuple], base: set[Button]) -> list[int]:
    """steps: (direction or None, seconds, expected relation)."""
    pad.set_buttons(base)
    time.sleep(0.6)
    snapshots = [snapshot(nci)]
    relations = []
    for button, seconds, relation in steps:
        pad.set_buttons(base | ({button} if button else set()))
        time.sleep(seconds)
        pad.set_buttons(base)
        time.sleep(0.6)
        snapshots.append(snapshot(nci))
        relations.append(relation)
    pad.set_buttons(set())
    return search(snapshots, relations)


def move_steps(positive: Button, negative: Button, seconds: float) -> list[tuple]:
    return [
        (None, 0.5, SAME),
        (positive, seconds, UP),
        (None, 0.5, SAME),
        (negative, seconds, DOWN),
        (positive, seconds, UP),
        (negative, seconds, DOWN),
    ]


def report(name: str, offsets: list[int]) -> None:
    shown = " ".join(f"{o:05x}" for o in offsets[:40])
    print(f"{name}: {len(offsets)} candidates: {shown}", flush=True)


def main() -> None:
    nci = NciClient(timeout=0.5)
    status = nci.status()
    if not status or "PLAYING" not in status:
        sys.exit(f"Game is not running (status: {status})")
    with RemotePad() as pad:
        # Put Annie away from the screen edges before measuring.
        for button, seconds in ((Button.LEFT, 2.5), (Button.RIGHT, 0.8)):
            pad.set_buttons({button})
            time.sleep(seconds)
        report("annie_x", run(nci, pad, move_steps(Button.RIGHT, Button.LEFT, 0.5), set()))
        aim = {Button.Y}
        report("crosshair_x", run(nci, pad, move_steps(Button.RIGHT, Button.LEFT, 0.3), aim))
        report("crosshair_y", run(nci, pad, move_steps(Button.DOWN, Button.UP, 0.3), aim))
    nci.close()


if __name__ == "__main__":
    main()
