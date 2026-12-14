"""Structured view of a match. None means unknown: never guess a value."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    """World coordinates in pixels (screen = world - camera scroll)."""

    x: int
    y: int


@dataclass(frozen=True)
class PlayerState:
    body: Position | None = None
    crosshair: Position | None = None
    lives: int | None = None
    bombs: int | None = None
    score: int | None = None


@dataclass(frozen=True)
class Enemy:
    slot: int
    position: Position
    # Big targets (boss dome, large drone): position is their centre.
    is_boss: bool = False
    # An enemy bullet; slow ones can be shot down (fills the special gauge).
    is_bullet: bool = False
    # The walking turret robot: worth a lasso as soon as it is seen.
    is_robot: bool = False


@dataclass(frozen=True)
class Projectile:
    """Bullet candidate; only those that move towards a player are dangerous."""

    slot: int
    position: Position


@dataclass(frozen=True)
class GameState:
    clint: PlayerState = PlayerState()
    annie: PlayerState = PlayerState()
    enemies: tuple[Enemy, ...] = ()
    projectiles: tuple[Projectile, ...] = ()
    # Fast shots (machine gun), which may come from the side.
    fast_shots: tuple[Projectile, ...] = ()
    # Every non-effect object, including inactive ones (enemies falling from
    # the top of the screen have an inactive animation counter).
    bodies: tuple[Projectile, ...] = ()

    @property
    def is_valid(self) -> bool:
        return self.annie.body is not None and self.annie.crosshair is not None
