"""Let Annie play and record the game memory of every frame, for analysis.

    python3 scripts/record.py OUTPUT_FILE [--seconds N]
"""

from __future__ import annotations

import argparse
import pickle
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agents.annie.combat import CombatAgent  # noqa: E402
from controllers.input_mapping.snes import to_buttons  # noqa: E402
from controllers.virtual_gamepad.remote_pad import RemotePad  # noqa: E402
from integrations.retroarch.nci_client import NciClient  # noqa: E402
from perception.reader import StateReader  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=60)
    args = parser.parse_args()

    nci = NciClient(timeout=0.2)
    reader, agent = StateReader(nci), CombatAgent()
    frames = []  # (time, RAM block, buttons held)
    start = time.monotonic()
    with RemotePad() as pad:
        try:
            while (now := time.monotonic()) - start < args.seconds:
                block = reader.read_block()
                if block is None:
                    continue
                buttons = to_buttons(agent.decide(reader.parse(block), now))
                sent = pad.set_buttons(buttons)
                frames.append((now - start, block, tuple(buttons)))
                if sent > 1:
                    time.sleep((sent - 1) / 60)
        except KeyboardInterrupt:
            pass
    nci.close()
    args.output.write_bytes(pickle.dumps(frames))
    print(f"{len(frames)} frames written to {args.output}; "
          f"{agent.dodger.escapes} dodges, {agent.dodger.pickups} bomb pickups, "
          f"{agent.melees} gun-butt bursts, {agent.lassos} lassos")


if __name__ == "__main__":
    main()
