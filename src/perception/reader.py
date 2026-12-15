"""Turn Wild Guns RAM into a GameState (addresses: profiles/wild_guns)."""

from __future__ import annotations

import json
from pathlib import Path

from core.game_state.state import (
    Enemy,
    GameState,
    Gun,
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
        self._item_kinds = {
            (int(item["type"], 16), int(category, 16))
            for item in data["items"]
            for category in item["categories"]
        }
        gun = data["gun_boss"]
        self._boss_body = int(gun["body_type"], 16)
        self._boss_head = int(gun["head_type"], 16)
        self._gun_timer = int(gun["timer_table"], 16)
        fast = data["fast_projectile"]
        self._fast_shot = (int(fast["category"], 16), int(fast["type"], 16))
        robot = data["robot"]
        self._robot = (int(robot["category"], 16), int(robot["type"], 16))
        self._knife = int(data["knife_category"], 16)
        self._hand = {k: int(v, 16) for k, v in data["stick_in_hand"].items()}
        # Only the knife bandit is stored high above where it can be hit.
        self._melee_reach = tuple(data["melee_reach"])
        self._aim_heights = {
            int(kind, 16): tuple(heights)
            for kind, heights in data["aim_heights"].items()
        }
        cart = data["cart"]
        self._cart = int(cart["type"], 16)
        self._claw = int(data["claw_type"], 16)
        self._dynamite = int(data["dynamite_type"], 16)
        self._hazards = {int(v, 16) for v in data["hazard_types"]}
        self._cart_reach = (cart["reach_x"], cart["reach_up"])
        self._flame = int(data["flame_type"], 16)
        # type -> destroy it before anything else, bags included
        self._weak_points = {int(p["type"], 16): p for p in data["weak_points"]}
        self._vulcan = {k: int(v, 16) for k, v in data["vulcan"].items()}
        self._bomb_types = {int(v, 16) for v in data["bomb_types"]}
        bonus = data["bonus_stage"]
        self._bonus_annie = int(bonus["annie_type"], 16)
        self._bonus_ignored = {int(v, 16) for v in bonus["ignored_types"]}
        self._bonus_bag = int(bonus["bag_type"], 16)
        self._bonus_categories = {int(v, 16) for v in bonus["categories"]}
        self._tied = {k: int(v, 16) for k, v in data["tied"].items()}
        self._sub_bosses = {
            (int(category, 16), int(boss["type"], 16)): boss
            for boss in data["sub_bosses"]
            for category in boss["categories"]
        }
        self._robots = {self._robot} | set(self._sub_bosses)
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

    def _flyer(self, block: bytes) -> Position | None:
        for kind, point in self._weak_points.items():
            if point.get("swoops"):
                for _, position in self._of_type(block, kind):
                    return position
        return None

    def _fight(self, block: bytes) -> dict:
        """Where to stand and whether the spray is on, for bosses that have one."""
        for kind, point in self._weak_points.items():
            if "home" in point and any(True for _ in self._of_type(block, kind)):
                spray = self._of_type(block, int(point["spray_type"], 16))
                annie = self._position(block, self._slots["annie"])
                x = annie.x if annie else 0
                home = min(point["home"], key=lambda corner: abs(corner - x))
                return {"home": home, "spray": any(True for _ in spray)}
        return {}

    def _annie_state(self, block: bytes) -> int:
        return block[self._hand["address"] - self._start]

    def parse(self, block: bytes) -> GameState:
        annie = self._category_table - 2 + self._slots["annie"] * self._slot_size
        if block[annie - self._start] == self._bonus_annie:
            return self._parse_bonus(block)
        fight = self._fight(block)
        return GameState(
            clint=self._player(block, "clint"),
            annie=self._player(block, "annie"),
            enemies=self._enemies(block),
            # The spray is jumped over in the middle, not rolled from.
            projectiles=() if fight.get("spray") else self._projectiles(block),
            **fight,
            bodies=self._bodies(block),
            fast_shots=self._fast_shots(block),
            items=self._items(block),
            gun=self._gun(block),
            flyer=self._flyer(block),
            vulcan=block[self._vulcan["address"] - self._start] == self._vulcan["value"],
            flames=tuple(position for _, position in self._flames(block)),
            # The last boss's spray has its own answer.
            hazards=() if fight.get("spray") else tuple(
                Projectile(slot, position)
                for kind in sorted(self._hazards)
                for slot, position in self._of_type(block, kind)
            ),
            dynamite=tuple(
                Projectile(slot, position)
                for slot, position in self._of_type(block, self._dynamite)
            ),
            claws=tuple(
                Projectile(slot, position)
                for slot, position in self._of_type(block, self._claw)
            ),
            bombs=tuple(
                Projectile(slot, position)
                for kind in self._bomb_types
                for slot, position in self._of_type(block, kind)
            ),
            picking_up=self._annie_state(block) == self._hand["picking_up"],
            throwing=self._annie_state(block) == self._hand["throwing"],
            annie_tied=block[self._tied["address"] - self._start] == self._tied["value"],
        )

    def _parse_bonus(self, block: bytes) -> GameState:
        """The bonus stage marks objects differently: go by their type."""
        enemies, items = [], []
        for slot in self._object_slots:
            kind = block[self._category_table - 2 + slot * self._slot_size - self._start]
            category = block[self._category_table + slot * self._slot_size - self._start]
            position = self._position(block, slot)
            # Rocks fall with an inactive counter, so it is not checked here.
            if position is None or category not in self._bonus_categories:
                continue
            if kind == self._bonus_bag:
                items.append(Projectile(slot, position))
            elif kind not in self._bonus_ignored:
                enemies.append(Enemy(slot, position))
        return GameState(
            clint=self._player(block, "clint"),
            annie=self._player(block, "annie"),
            enemies=tuple(enemies),
            items=tuple(items),
            bonus=True,
        )

    def _enemies(self, block: bytes) -> tuple[Enemy, ...]:
        items = {item.slot for item in self._items(block)}
        items |= {slot for slot, _ in self._flames(block)}  # nor are flames
        enemies = []
        head, body = self._gun_boss(block)
        if head:
            enemies.append(Enemy(head[0], head[1], is_boss=True, is_head=True))
        for slot in self._object_slots:
            if slot in items or (head and slot in (head[0], body[0])):
                continue
            category = block[self._category_table + slot * self._slot_size - self._start]
            kind = block[self._category_table - 2 + slot * self._slot_size - self._start]
            anywhere = (category, kind) in self._sub_bosses or self._weak_points.get(
                kind, {}
            ).get("any_category", False)
            if category & self._effect_bit and not anywhere:  # bullets, explosions
                continue
            offset = self._animation_table + slot * self._slot_size - self._start
            counter = int.from_bytes(block[offset : offset + 2], "little")
            position = self._position(block, slot)
            boss = self._sub_bosses.get((category, kind))
            active = (
                counter not in INACTIVE_COUNTER
                or category in self._no_animation
                or (boss or {}).get("ignore_counter", False)
                or self._weak_points.get(kind, {}).get("ignore_counter", False)
            )
            if active and position is not None:
                point = self._weak_points.get(kind, {})
                extra = {"heights": self._aim_heights[kind]} if (
                    boss is None and kind in self._aim_heights
                ) else {
                    "urgent": point.get("urgent", False),
                    "arena": point.get("arena", False),
                    "lasso_height": point.get("lasso_height"),
                    "heights": tuple(point.get("heights", ())),
                } if boss is None else {
                    "is_subboss": True,
                    "urgent": boss.get("urgent", False),
                    "reach": boss.get("reach", 0),
                    "heights": tuple(boss["heights"]),
                    "lasso_height": boss.get("lasso_height"),
                    "no_lasso": not boss.get("lasso", True),
                    "lasso_only": boss.get("lasso_only", False),
                    "sweep": tuple(boss.get("sweep", ())),
                    "bomb_pair": boss.get("bomb_pair", False),
                    "corner": boss.get("corner", False),
                }
                enemies.append(
                    Enemy(
                        slot,
                        position,
                        category in self._no_animation or kind in self._weak_points,
                        is_head=kind in self._weak_points,
                        is_robot=(category, kind) in self._robots
                        and not extra.get("no_lasso"),
                        **extra,
                    )
                )
        return tuple(enemies)

    def _projectiles(self, block: bytes) -> tuple[Projectile, ...]:
        items = {item.slot for item in self._items(block)}
        return tuple(
            Projectile(slot, position)
            for slot, position in self._objects(block, self._projectile)
            if slot not in items
        )

    def _items(self, block: bytes) -> tuple[Projectile, ...]:
        found = []
        for slot in self._object_slots:
            base = self._category_table + slot * self._slot_size - self._start
            if (block[base - 2], block[base]) not in self._item_kinds:
                continue
            offset = self._animation_table + slot * self._slot_size - self._start
            # Inactive: the points left behind after collecting it.
            if int.from_bytes(block[offset : offset + 2], "little") in INACTIVE_COUNTER:
                continue
            position = self._position(block, slot)
            if position is not None:
                found.append(Projectile(slot, position))
        return tuple(found)

    def _bodies(self, block: bytes) -> tuple[Projectile, ...]:
        items = {item.slot for item in self._items(block)}
        items |= {slot for slot, _ in self._flames(block)}
        found = []
        for slot in self._object_slots:
            offset = self._category_table + slot * self._slot_size - self._start
            category = block[offset]
            # A boss that comes up to the players is hit with the gun butt.
            strike = self._sub_bosses.get((category, block[offset - 2]), {}).get("strike")
            if strike and (position := self._position(block, slot)):
                found.append(Projectile(slot, position, True, tuple(strike)))
                continue
            if category & self._effect_bit or category in self._no_animation:
                continue
            if slot in items:
                continue
            position = self._position(block, slot)
            if position is not None:
                kind = block[offset - 2]
                anim = self._animation_table + slot * self._slot_size - self._start
                counter = int.from_bytes(block[anim : anim + 2], "little")
                alive = counter not in INACTIVE_COUNTER or category == self._knife
                robot = (category, kind) in self._robots
                reach = None if category == self._knife else self._melee_reach
                if kind == self._cart:
                    reach = self._cart_reach
                found.append(Projectile(slot, position, alive and not robot, reach))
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

    def _flames(self, block: bytes):
        return self._of_type(block, self._flame)

    def _of_type(self, block: bytes, kind: int):
        """(slot, position) of every object of one type."""
        for slot in self._object_slots:
            if block[self._category_table - 2 + slot * self._slot_size - self._start] == kind:
                position = self._position(block, slot)
                if position is not None:
                    yield slot, position

    def _gun_boss(self, block: bytes):
        """((slot, position) of the head, same of the body), or (None, None)."""
        parts = {}
        for slot in self._object_slots:
            kind = block[self._category_table - 2 + slot * self._slot_size - self._start]
            if kind in (self._boss_head, self._boss_body):
                position = self._position(block, slot)
                if position is not None:
                    parts[kind] = (slot, position)
        head, body = parts.get(self._boss_head), parts.get(self._boss_body)
        # While it enters, the head is still below the floor.
        if not head or not body or head[1].y >= body[1].y:
            return None, None
        return head, body

    def _gun(self, block: bytes) -> Gun | None:
        _, body = self._gun_boss(block)
        if body is None:
            return None
        offset = self._gun_timer + body[0] * self._slot_size - self._start
        return Gun(body[1].x, int.from_bytes(block[offset : offset + 2], "little"))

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
