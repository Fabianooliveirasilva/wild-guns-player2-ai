"""Runs Annie in a background thread, so a user interface never blocks her."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, replace

from agents.annie.combat import CombatAgent, tuning_from
from controllers.input_mapping.snes import to_buttons
from controllers.virtual_gamepad.remote_pad import RemotePad
from core.configuration.settings import Settings
from core.game_state.state import GameState
from integrations.retroarch.nci_client import NciClient
from perception.reader import StateReader

log = logging.getLogger(__name__)

FRAME = 1 / 60
STATUS_EVERY = 1.0  # seconds between emulator checks
IDLE_SLEEP = 0.25


@dataclass(frozen=True)
class Snapshot:
    """Everything the interface shows. Replaced as a whole, never mutated."""

    active: bool = False
    emulator: str = "Sem resposta do RetroArch"
    playing: bool = False
    state: GameState = GameState()
    target: str = "-"
    buttons: tuple[str, ...] = ()
    dodges: int = 0
    melees: int = 0
    lassos: int = 0
    pickups: int = 0
    error: str = ""


def describe_emulator(status: str | None) -> tuple[str, bool]:
    """(message for the user, whether Wild Guns is running)."""
    if not status:
        return "Sem resposta do RetroArch (aberto e com Network Commands?)", False
    if "Wild Guns" not in status:
        return "RetroArch aberto, mas o jogo não é o Wild Guns", False
    if "PAUSED" in status:
        return "Jogo pausado", False
    return "Wild Guns rodando", True


class AgentService:
    def __init__(
        self,
        settings: Settings,
        nci: NciClient | None = None,
        pad_factory=None,
    ) -> None:
        self._settings = settings
        self._nci = nci or NciClient(port=settings.nci_port, timeout=0.2)
        self._pad_factory = pad_factory or (
            lambda: RemotePad(base_port=settings.pad_base_port)
        )
        self._snapshot = Snapshot()
        self._want_active = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def snapshot(self) -> Snapshot:
        return self._snapshot

    def start(self) -> None:
        self._update(error="")
        self._want_active = True

    def stop(self) -> None:
        self._want_active = False

    def configure(self, settings: Settings) -> None:
        """Takes effect the next time the AI is started."""
        self._settings = settings

    def shutdown(self) -> None:
        self._want_active = False
        self._stop.set()
        self._thread.join(timeout=3)
        self._nci.close()

    def _update(self, **changes) -> None:
        self._snapshot = replace(self._snapshot, **changes)

    def _check_emulator(self) -> None:
        message, playing = describe_emulator(self._nci.status())
        self._update(emulator=message, playing=playing)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                if self._want_active:
                    self._play()
                else:
                    self._check_emulator()
                    self._stop.wait(IDLE_SLEEP)
            except Exception as error:  # keep the thread alive, tell the user
                log.exception("Agent failed")
                self._want_active = False
                self._update(active=False, buttons=(), error=f"Erro: {error}")

    def _play(self) -> None:
        settings = self._settings
        reader = StateReader(self._nci)
        agent = CombatAgent(tuning_from(settings.cooperation, settings.difficulty))
        next_check = 0.0
        with self._pad_factory() as pad:  # leaving releases every button
            self._update(active=True)
            try:
                while self._want_active and not self._stop.is_set():
                    now = time.monotonic()
                    if now >= next_check:
                        self._check_emulator()
                        next_check = now + STATUS_EVERY
                    if not self._snapshot.playing:
                        if pad.held:
                            pad.release_all()
                        self._update(state=GameState(), buttons=(), target="-")
                        self._stop.wait(IDLE_SLEEP)
                        next_check = 0.0
                        continue
                    state = reader.read()  # takes about one frame
                    sent = pad.set_buttons(to_buttons(agent.decide(state, now)))
                    self._update(
                        state=state,
                        target=self._describe_target(agent),
                        buttons=tuple(sorted(b.name for b in pad.held)),
                        dodges=agent.dodger.escapes,
                        melees=agent.melees,
                        lassos=agent.lassos,
                        pickups=agent.dodger.pickups,
                    )
                    if not state.is_valid:
                        self._stop.wait(IDLE_SLEEP)
                    elif sent > 1:  # let RetroArch consume the queue
                        time.sleep((sent - 1) * FRAME)
            finally:
                self._update(active=False, buttons=(), target="-")

    @staticmethod
    def _describe_target(agent: CombatAgent) -> str:
        target = agent.target
        if target is None:
            return "nenhum"
        kind = "chefe" if target.is_boss else "bala" if target.is_bullet else "inimigo"
        return f"{kind} em ({target.position.x}, {target.position.y})"
