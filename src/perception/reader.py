"""Turn Wild Guns RAM into a GameState (addresses: profiles/wild_guns)."""

from __future__ import annotations

import json
from pathlib import Path

from core.game_state.state import (
    Enemy,
    GameState,
    PlayerState,
    Position,
    Projectile,
)
from integrations.retroarch.nci_client import NciClient

DEFAULT_PROFILE = (
    Path(__file__).resolve().parents[2] / "profiles" / "wild_guns" / "memory_map.json"
)

# Values outside these ranges mean the block is not a stage in progress.
MAX_X = 2047
MAX_Y = 2047  # some stages scroll vertically (seen: 512 + screen y)
MAX_COUNT = 99
INACTIVE_COUNTER = (0, 0xFFFF)  # animation counter of free or dead objects


class StateReader:
    def __init__(self, nci: NciClient, profile: Path = DEFAULT_PROFILE) -> None:
        self._nci = nci
        data = json.loads(profile.read_text(encoding="utf-8"))
        self._start = int(data["block_start"], 16)
        self._length = int(data["block_length"], 16)
        self._x_table = int(data["x_table"], 16)
        self._y_table = int(data["y_table"], 16)
        self._slot_size = data["slot_size"]
        self._slots = data["slots"]
        self._projectile = int(data["projectile_category"], 16)
        fast = data["fast_projectile"]
        self._fast_shot = (int(fast["category"], 16), int(fast["type"], 16))
        robot = data["robot"]
        self._robot = (int(robot["category"], 16), int(robot["type"], 16))
        self._animation_table = int(data["animation_table"], 16)
        first, last = data["object_slots"]
        self._object_slots = range(first, last + 1)
        self._category_table = int(data["category_table"], 16)
        self._effect_bit = int(data["effect_category_bit"], 16)
        # Categories that are real targets even with an inactive counter
        # (a boss dome was seen as 0x34 with 0xFFFF).
        self._no_animation = {int(v, 16) for v in data["no_animation_categories"]}
        self._bombs = {k: int(v, 16) for k, v in data["bombs"].items()}
        self._score = {k: int(v, 16) for k, v in data["score"].items()}
        self._lives = {k: int(v, 16) for k, v in data["lives"].items()}

    def read(self) -> GameState:
        block = self.read_block()
        return GameState() if block is None else self.parse(block)

    def read_block(self) -> bytes | None:
        """One RAM read (about one frame), so all values are consistent."""
        block = self._nci.read_ram(self._start, self._length)
        if block is None or len(block) != self._length:
            return None
        return block

    def parse(self, block: bytes) -> GameState:
        return GameState(
            clint=self._player(block, "clint"),
            annie=self._player(block, "annie"),
            enemies=self._enemies(block),
            projectiles=self._projectiles(block),
            bodies=self._bodies(block),
            fast_shots=self._fast_shots(block),
        )

    def _enemies(self, block: bytes) -> tuple[Enemy, ...]:
        enemies = []
        for slot in self._object_slots:
            category = block[self._category_table + slot * self._slot_size - self._start]
            if category & self._effect_bit:  # bullets, explosions, warnings
                continue
            offset = self._animation_table + slot * self._slot_size - self._start
            counter = int.from_bytes(block[offset : offset + 2], "little")
            position = self._position(block, slot)
            active = counter not in INACTIVE_COUNTER or category in self._no_animation
            if active and position is not None:
                kind = block[self._category_table - 2 + slot * self._slot_size - self._start]
                enemies.append(
                    Enemy(
                        slot,
                        position,
                        category in self._no_animation,
                        is_robot=(category, kind) == self._robot,
                    )
                )
        return tuple(enemies)

    def _projectiles(self, block: bytes) -> tuple[Projectile, ...]:
        return tuple(
            Projectile(slot, position)
            for slot, position in self._objects(block, self._projectile)
        )

    def _bodies(self, block: bytes) -> tuple[Projectile, ...]:
        found = []
        for slot in self._object_slots:
            offset = self._category_table + slot * self._slot_size - self._start
            category = block[offset]
            if category & self._effect_bit or category in self._no_animation:
                continue
            position = self._position(block, slot)
            if position is not None:
                found.append(Projectile(slot, position))
        return tuple(found)

    def _fast_shots(self, block: bytes) -> tuple[Projectile, ...]:
        category, kind = self._fast_shot
        found = []
        for slot, position in self._objects(block, category):
            # The type byte is the first byte of the object's entry.
            entry = self._category_table - 2 + slot * self._slot_size - self._start
            if block[entry] == kind:
                found.append(Projectile(slot, position))
        return tuple(found)

    def _objects(self, block: bytes, category: int):
        """(slot, position) of every object of one category."""
        for slot in self._object_slots:
            offset = self._category_table + slot * self._slot_size - self._start
            if block[offset] == category:
                position = self._position(block, slot)
                if position is not None:
                    yield slot, position

    def _player(self, block: bytes, name: str) -> PlayerState:
        return PlayerState(
            body=self._position(block, self._slots[name]),
            crosshair=self._position(block, self._slots[f"{name}_crosshair"]),
            lives=self._count(block, self._lives[name]),
            bombs=self._count(block, self._bombs[name]),
            score=self._read_score(block, self._score[name]),
        )

    def _position(self, block: bytes, slot: int) -> Position | None:
        x = self._coordinate(block, self._x_table, slot)
        y = self._coordinate(block, self._y_table, slot)
        if (x == 0 and y == 0) or x > MAX_X or y > MAX_Y:
            return None
        return Position(x, y)

    def _coordinate(self, block: bytes, table: int, slot: int) -> int:
        # Each slot is [fraction, pixel low, pixel high, unused].
        offset = table + slot * self._slot_size + 1 - self._start
        return int.from_bytes(block[offset : offset + 2], "little")

    def _read_score(self, block: bytes, address: int) -> int:
        # 24-bit value holding the score divided by 10.
        offset = address - self._start
        return int.from_bytes(block[offset : offset + 3], "little") * 10

    def _count(self, block: bytes, address: int) -> int | None:
        value = block[address - self._start]
        return value if value <= MAX_COUNT else None
