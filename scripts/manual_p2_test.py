"""Phase 1 manual check: emulator link, memory read latency and Player 2 input.

Usage (Wild Guns running in 2-player mode, Annie on Player 2):
    python3 scripts/manual_p2_test.py
Ctrl+C stops immediately and releases every Player 2 button.
This is a test tool, not the AI.
"""

from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from controllers.input_mapping.snes import Action, to_buttons  # noqa: E402
from controllers.virtual_gamepad.remote_pad import RemotePad  # noqa: E402
from integrations.retroarch.nci_client import NciClient  # noqa: E402

WRAM_START = 0x7E0000
SEQUENCE = [
    ("walk right", {Action.RIGHT}, 1.0),
    ("walk left", {Action.LEFT}, 1.0),
    ("shoot", {Action.SHOOT}, 1.0),
    ("shoot + crosshair right", {Action.SHOOT, Action.RIGHT}, 1.0),
    ("shoot + crosshair up", {Action.SHOOT, Action.UP}, 1.0),
    ("jump", {Action.JUMP}, 0.3),
    ("idle", set(), 0.5),
]


def check_memory(nci: NciClient) -> None:
    print("Status:", nci.status())
    data = nci.read_memory(WRAM_START, 16)
    print("WRAM[0:16]:", data.hex(" ") if data else "READ FAILED")
    if not data:
        return
    samples = []
    for _ in range(100):
        start = time.perf_counter()
        nci.read_memory(WRAM_START, 256)
        samples.append((time.perf_counter() - start) * 1000)
    print(
        f"READ_CORE_MEMORY 256 bytes: median {statistics.median(samples):.2f} ms, "
        f"max {max(samples):.2f} ms (100 samples)"
    )


def run_sequence(pad: RemotePad) -> None:
    for name, actions, seconds in SEQUENCE:
        print(f"P2 -> {name} ({seconds}s)")
        pad.set_buttons(to_buttons(actions))
        time.sleep(seconds)
    pad.release_all()


def main() -> None:
    nci = NciClient()
    check_memory(nci)
    nci.close()
    input("Press Enter to send the Player 2 sequence (Ctrl+C stops)...")
    with RemotePad() as pad:
        try:
            run_sequence(pad)
        except KeyboardInterrupt:
            print("\nStopped: Player 2 buttons released.")


if __name__ == "__main__":
    main()
