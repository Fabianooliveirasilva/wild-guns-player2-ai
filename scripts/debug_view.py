"""Draw the positions read from RAM, to compare with the game screen.

Read-only: it never sends input. Coordinates are world coordinates, so in
scrolling stages everything is shifted by the camera position.
"""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from integrations.retroarch.nci_client import NciClient  # noqa: E402
from perception.reader import StateReader  # noqa: E402

SCALE = 2
WIDTH, HEIGHT = 512, 224  # two screens wide, to fit scrolled positions
COLORS = {"clint": "orange", "annie": "hot pink"}


def main() -> None:
    reader = StateReader(NciClient(timeout=0.1))
    root = tk.Tk()
    root.title("Wild Guns - RAM view")
    canvas = tk.Canvas(root, width=WIDTH * SCALE, height=HEIGHT * SCALE, bg="black")
    canvas.pack()

    def draw() -> None:
        state = reader.read()
        canvas.delete("all")
        if not state.is_valid:
            canvas.create_text(20, 20, text="UNKNOWN STATE", fill="red", anchor="nw")
        for name, player in (("clint", state.clint), ("annie", state.annie)):
            color = COLORS[name]
            if player.body:
                x, y = player.body.x * SCALE, player.body.y * SCALE
                canvas.create_rectangle(x - 16, y - 80, x + 16, y, outline=color, width=2)
                label = f"{name} {player.body.x},{player.body.y} v{player.lives} b{player.bombs}"
                canvas.create_text(x, y + 10, text=label, fill=color)
            if player.crosshair:
                x, y = player.crosshair.x * SCALE, player.crosshair.y * SCALE
                canvas.create_oval(x - 16, y - 16, x + 16, y + 16, outline=color, width=2)
        for enemy in state.enemies:
            x, y = enemy.position.x * SCALE, enemy.position.y * SCALE
            canvas.create_rectangle(x - 10, y - 10, x + 10, y + 10, outline="green")
            canvas.create_text(x, y - 18, text=f"{enemy.slot}:{enemy.hp}", fill="green")
        root.after(50, draw)

    draw()
    root.mainloop()


if __name__ == "__main__":
    main()
