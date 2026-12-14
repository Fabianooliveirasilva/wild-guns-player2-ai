"""Let Annie play and record the game memory of every frame, for analysis.

    python3 scripts/record.py [OUTPUT_FILE] [--seconds N]

Frames are written as they happen (gzip stream of pickled records):
    ("frame", game_seconds, ram_block, buttons_held)
    ("pause", game_seconds, pause_number)   # followed by one "frame"
Pausing RetroArch (P) marks a moment to talk about: Annie lets go of the
buttons, a screenshot is taken and the pause is numbered. Read a session back
with load().
"""

from __future__ import annotations

import argparse
import gzip
import pickle
import signal
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agents.annie.combat import CombatAgent  # noqa: E402
from controllers.input_mapping.snes import to_buttons  # noqa: E402
from controllers.virtual_gamepad.remote_pad import RemotePad  # noqa: E402
from integrations.retroarch.nci_client import NciClient  # noqa: E402
from perception.reader import StateReader  # noqa: E402

STILL_READS = 8  # identical memory reads before asking whether it is paused
FLUSH_EVERY = 60  # frames; at most this much is lost if the process is killed


def load(path: Path):
    """Yield the records of a session, even one that was cut short."""
    with gzip.open(path, "rb") as file:
        while True:
            try:
                yield pickle.load(file)
            except (EOFError, pickle.UnpicklingError):
                return


def interrupt(*_: object) -> None:
    raise KeyboardInterrupt


def record(nci, reader, agent, pad, file, seconds: float) -> tuple[int, int]:
    frames = pauses = still = 0
    paused_for, previous = 0.0, None
    # Buttons pressed while paused are lost, so start only once it is running.
    while "PAUSED" in (nci.status() or ""):
        time.sleep(0.2)
    start = time.monotonic()
    while (now := time.monotonic() - start - paused_for) < seconds:
        block = reader.read_block()
        if block is None:
            continue
        still = still + 1 if block == previous else 0
        previous = block
        if still >= STILL_READS:
            still = 0
            if "PAUSED" in (nci.status() or ""):
                pauses += 1
                pad.release_all()
                nci.command("SCREENSHOT")
                pickle.dump(("pause", now, pauses), file)
                pickle.dump(("frame", now, block, ()), file)
                file.flush()
                print(f"PAUSE {pauses} at {now:.1f}s (frame {frames})", flush=True)
                began = time.monotonic()
                while "PLAYING" not in (nci.status() or ""):
                    time.sleep(0.2)
                paused_for += time.monotonic() - began
                print(f"Resumed after pause {pauses}", flush=True)
                continue
        buttons = to_buttons(agent.decide(reader.parse(block), now))
        sent = pad.set_buttons(buttons)
        pickle.dump(("frame", now, block, tuple(buttons)), file)
        frames += 1
        if frames % FLUSH_EVERY == 0:
            file.flush()
        if sent > 1:
            time.sleep((sent - 1) / 60)
    return frames, pauses


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "output",
        type=Path,
        nargs="?",
        default=ROOT / "logs" / "sessions" / time.strftime("%Y%m%d-%H%M%S.pkl.gz"),
    )
    parser.add_argument("--seconds", type=float, default=float("inf"))
    args = parser.parse_args()

    nci = NciClient(timeout=0.2)
    if "Wild Guns" not in (nci.status() or ""):
        print("Waiting for Wild Guns to be loaded...", flush=True)
        while "Wild Guns" not in (nci.status() or ""):
            time.sleep(1)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, interrupt)
    agent = CombatAgent()
    print(f"Recording to {args.output}", flush=True)
    with RemotePad() as pad, gzip.open(args.output, "wb", compresslevel=1) as file:
        try:
            record(nci, StateReader(nci), agent, pad, file, args.seconds)
        except KeyboardInterrupt:
            pass
    nci.close()
    print(
        f"Stopped. {agent.dodger.escapes} dodges, "
        f"{agent.melees} gun-butt bursts, {agent.lassos} lassos"
    )


if __name__ == "__main__":
    main()
