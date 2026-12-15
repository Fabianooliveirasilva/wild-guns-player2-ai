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
    # A money bag: shoot it to collect the points.
    is_item: bool = False
    # Sub-bosses: lasso, keep shooting, lasso again.
    is_subboss: bool = False
    reach: int = 0  # horizontal distance Annie must keep from it
    is_head: bool = False  # boss weak point (head, cannon): aim exactly here
    urgent: bool = False  # destroy before it throws the paralysing ropes
    heights: tuple[int, ...] = ()  # where to aim, relative to position
    lasso_height: int | None = None
    no_lasso: bool = False
    lasso_only: bool = False  # tie it up, then go back to the main target
    sweep: tuple[int, ...] = ()  # x offsets to aim at in turn
    bomb_pair: bool = False  # two of these on screen are worth a bomb
    corner: bool = False  # fight it from the corner of the screen
    arena: bool = False  # its stage does not scroll: x is the screen x


@dataclass(frozen=True)
class Projectile:
    """Bullet candidate; only those that move towards a player are dangerous."""

    slot: int
    position: Position
    can_strike: bool = True  # worth a gun butt when beside Annie
    # (sideways, upwards) gun butt reach, when it differs from the usual one.
    reach: tuple[int, int] | None = None


@dataclass(frozen=True)
class Gun:
    """The boss machine gun; it fires shortly after its timer reaches zero."""

    x: int
    timer: int


@dataclass(frozen=True)
class GameState:
    clint: PlayerState = PlayerState()
    annie: PlayerState = PlayerState()
    enemies: tuple[Enemy, ...] = ()
    projectiles: tuple[Projectile, ...] = ()
    # Fast shots (machine gun), which may come from the side.
    fast_shots: tuple[Projectile, ...] = ()
    items: tuple[Projectile, ...] = ()  # money bags and flying weapons
    gun: Gun | None = None
    annie_tied: bool = False  # caught by a rope or net
    picking_up: bool = False  # taking a stick of dynamite
    throwing: bool = False
    flames: tuple[Position, ...] = ()  # segments of a sweeping flame
    bombs: tuple[Projectile, ...] = ()  # hovering or falling
    dynamite: tuple[Projectile, ...] = ()  # can be thrown back once on the floor
    hazards: tuple[Projectile, ...] = ()  # ropes and shots flying at the players
    claws: tuple[Projectile, ...] = ()  # the last boss's, which slam down
    bonus: bool = False  # shooting gallery: nothing can hurt the players
    home: int | None = None  # x where Annie should stand in this fight
    flyer: Position | None = None  # a boss that swoops down with a knife
    spray: bool = False  # the fan of shots that leaves only the middle free
    vulcan: bool = False  # Annie has the V gun and cannot be hurt
    # Every non-effect object, including inactive ones (enemies falling from
    # the top of the screen have an inactive animation counter).
    bodies: tuple[Projectile, ...] = ()

    @property
    def is_valid(self) -> bool:
        return self.annie.body is not None and self.annie.crosshair is not None
