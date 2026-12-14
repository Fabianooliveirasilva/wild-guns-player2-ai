"""Desktop window to start, stop and watch Annie.

    python3 apps/desktop/main.py
"""

from __future__ import annotations

import logging
import signal
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from core.configuration import settings as settings_store  # noqa: E402
from services.agent_service import AgentService, Snapshot  # noqa: E402

REFRESH_MS = 100
LABELS = {
    "cooperation": {"baixa": "Baixa", "normal": "Normal", "alta": "Alta"},
    "difficulty": {"facil": "Fácil", "normal": "Normal", "maxima": "Máxima"},
}


class Dashboard:
    def __init__(self, root: tk.Tk, service: AgentService, settings, problems) -> None:
        self.root, self.service, self.settings = root, service, settings
        root.title("Wild Guns — Annie (Player 2)")
        root.resizable(False, False)
        frame = ttk.Frame(root, padding=12)
        frame.grid()

        self.button = ttk.Button(frame, text="Iniciar a Annie", command=self.toggle)
        self.button.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        self.values: dict[str, tk.StringVar] = {}
        rows = (
            ("emulator", "Emulador"),
            ("agent", "IA"),
            ("target", "Alvo"),
            ("buttons", "Comandos (P2)"),
            ("annie", "Annie"),
            ("counters", "Ações"),
        )
        for row, (key, title) in enumerate(rows, start=1):
            ttk.Label(frame, text=title + ":").grid(row=row, column=0, sticky="nw")
            self.values[key] = tk.StringVar(value="-")
            ttk.Label(frame, textvariable=self.values[key], width=46).grid(
                row=row, column=1, sticky="w", padx=(8, 0)
            )

        row = len(rows) + 1
        self.cooperation = self._choice(frame, row, "Cooperação", "cooperation")
        self.difficulty = self._choice(frame, row + 1, "Dificuldade", "difficulty")
        ttk.Label(frame, text="(as mudanças valem no próximo Iniciar)").grid(
            row=row + 2, column=0, columnspan=2, sticky="w"
        )
        self.error = tk.StringVar(value="; ".join(problems))
        ttk.Label(frame, textvariable=self.error, foreground="red", wraplength=420).grid(
            row=row + 3, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    def _choice(self, frame, row: int, title: str, name: str) -> ttk.Combobox:
        ttk.Label(frame, text=title + ":").grid(row=row, column=0, sticky="w", pady=2)
        labels = LABELS[name]
        box = ttk.Combobox(frame, values=list(labels.values()), state="readonly")
        box.set(labels[getattr(self.settings, name)])
        box.grid(row=row, column=1, sticky="w", padx=(8, 0))
        box.bind("<<ComboboxSelected>>", lambda _event: self.save())
        return box

    def save(self) -> None:
        for name, box in (
            ("cooperation", self.cooperation),
            ("difficulty", self.difficulty),
        ):
            key = next(k for k, v in LABELS[name].items() if v == box.get())
            setattr(self.settings, name, key)
        try:
            settings_store.save(self.settings)
        except OSError as error:
            self.error.set(f"Não foi possível salvar as configurações: {error}")
        self.service.configure(self.settings)

    def toggle(self) -> None:
        if self.service.snapshot().active:
            self.service.stop()
        else:
            self.service.start()

    def refresh(self) -> None:
        self.show(self.service.snapshot())
        self.root.after(REFRESH_MS, self.refresh)

    def show(self, snap: Snapshot) -> None:
        self.button.config(text="Parar a Annie" if snap.active else "Iniciar a Annie")
        if snap.active and not snap.playing:
            agent = "ativa, aguardando o jogo"
        else:
            agent = "ativa" if snap.active else "desligada"
        annie = snap.state.annie
        if snap.active and snap.state.is_valid:
            info = f"vidas {annie.lives}  bombas {annie.bombs}  pontos {annie.score}"
        else:
            info = "-"
        values = {
            "emulator": snap.emulator,
            "agent": agent,
            "target": snap.target if snap.active else "-",
            "buttons": " + ".join(snap.buttons) or "nenhum",
            "annie": info,
            "counters": f"{snap.dodges} esquivas, {snap.melees} coronhadas, "
            f"{snap.lassos} laços, {snap.pickups} bombas pegas",
        }
        for key, value in values.items():
            self.values[key].set(value)
        if snap.error:
            self.error.set(snap.error)

    def close(self) -> None:
        self.service.shutdown()  # releases every Player 2 button
        self.root.destroy()


def main() -> None:
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        filename=ROOT / "logs" / "annie.log",
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings, problems = settings_store.load()
    root = tk.Tk()
    dashboard = Dashboard(root, AgentService(settings), settings, problems)
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: root.after(0, dashboard.close))
    root.mainloop()


if __name__ == "__main__":
    main()
