"""Let Annie play (Player 2). Ctrl+C stops and releases every button.

    python3 scripts/run_annie.py [--seconds N]
"""

from __future__ import annotations

import argparse
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agents.annie.combat import CombatAgent  # noqa: E402
from controllers.input_mapping.snes import Action, to_buttons  # noqa: E402
from controllers.virtual_gamepad.remote_pad import RemotePad  # noqa: E402
from integrations.retroarch.nci_client import NciClient  # noqa: E402
from perception.reader import StateReader  # noqa: E402

FRAME = 1 / 60


def interrupt(*_: object) -> None:
    raise KeyboardInterrupt


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=float("inf"))
    seconds = parser.parse_args().seconds

    nci = NciClient(timeout=0.2)
    status = nci.status()
    if not status or "Wild Guns" not in status:
        sys.exit(f"Wild Guns is not running (status: {status})")

    signal.signal(signal.SIGTERM, interrupt)
    reader, agent = StateReader(nci), CombatAgent()
    frames = shooting = 0
    first_score = last_score = None
    targets: set[tuple[int, int]] = set()
    start = time.monotonic()
    print("Annie is playing. Ctrl+C stops.", flush=True)
    with RemotePad() as pad:
        try:
            while (now := time.monotonic()) - start < seconds:
                state = reader.read()  # takes about a frame
                if state.annie.score is not None and state.is_valid:
                    last_score = state.annie.score
                    first_score = last_score if first_score is None else first_score
                actions = agent.decide(state, now)
                sent = pad.set_buttons(to_buttons(actions))
                if sent > 1:  # let RetroArch consume the queue
                    time.sleep((sent - 1) * FRAME)
                frames += 1
                shooting += Action.SHOOT in actions
                if agent.target:
                    targets.add((agent.target.slot, int(now)))
        except KeyboardInterrupt:
            pass
    nci.close()
    elapsed = time.monotonic() - start
    print(
        f"Stopped. {elapsed:.1f}s, {frames / elapsed:.0f} decisions/s, "
        f"shooting {100 * shooting / max(frames, 1):.0f}% of the time, "
        f"{len({slot for slot, _ in targets})} object slots targeted, "
        f"Annie score +{(last_score or 0) - (first_score or 0)}, "
        f"{agent.dodger.escapes} dodges, {agent.dodger.pickups} bomb pickups."
    )


if __name__ == "__main__":
    main()
