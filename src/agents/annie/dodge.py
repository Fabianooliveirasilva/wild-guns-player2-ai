"""Predict where enemy attacks will arrive and get out of the way.

Measured in the game: bullets fly in a straight line and reach the player's
plane about CHEST_HEIGHT above her base; Annie walks ~112 px/s; a jump rises
69 px and lasts ~0.75 s, moving faster sideways than walking. So bullets are
escaped by walking (no time exposed in the air) and floor explosives by
jumping over them.
"""

from __future__ import annotations

from controllers.input_mapping.snes import Action
from core.game_state.state import GameState, Position, Projectile

CHEST_HEIGHT = 40  # pixels above the base where bullets arrive
HIT_DX = 20  # a bullet arriving this close to Annie's column hits her
DODGE_LEAD = 0.5  # seconds before arrival to start moving
MIN_VY = 15.0  # pixels/second; slower objects are not incoming bullets
MIN_TRACK = 0.08  # seconds of movement needed to estimate the velocity
MAX_STEP = 30  # pixels between frames; more means the slot was reused
HAZARD_DX = 40  # a floor explosive this close must be jumped over
HAZARD_DY = 12

WALK_FOR = 0.3  # seconds of each escape walk (~33 px)
JUMP_PRESS = 0.1
JUMP_FOR = 0.6  # seconds holding the direction while in the air
BLOCKED_AFTER = 0.15  # seconds walking without moving: there is a wall
WALL_DX = 30  # this close to a known wall there is no room to escape

BOMB_THREATS = 3  # bullets arriving together that justify a bomb
BOMB_PRESS = 0.1
BOMB_COOLDOWN = 8.0

Threat = tuple[float, float, bool]  # seconds to arrival, x, is on the floor
OPPOSITE = {Action.LEFT: Action.RIGHT, Action.RIGHT: Action.LEFT}


class Dodger:
    def __init__(self) -> None:
        # slot -> (first time, first position, last position)
        self._tracks: dict[int, tuple[float, Position, Position]] = {}
        self._start = float("-inf")
        self._duration = 0.0
        self._jumping = False
        self._direction = Action.LEFT
        self._moved_x: int | None = None
        self._moved_at = 0.0
        self._walls: dict[Action, int] = {}  # learned limits of the stage
        self._bomb_start = float("-inf")
        self.escapes = 0

    def decide(self, state: GameState, now: float) -> set[Action] | None:
        """Buttons to hold while escaping, or None when there is no danger."""
        threats = self.threats(state, now)
        if now - self._bomb_start < BOMB_PRESS:
            return {Action.BOMB}
        annie = state.annie.body
        self._forget_passed_walls(annie.x)
        elapsed = now - self._start
        if elapsed < self._duration:
            if not self._jumping and self._blocked(annie.x, now):
                self._walls[self._direction] = annie.x
                self._duration = 0.0  # pick another way out
            else:
                return self._buttons(elapsed)
        if not threats:
            return None
        if (
            len(threats) >= BOMB_THREATS
            and (state.annie.bombs or 0) > 0
            and now - self._bomb_start > BOMB_COOLDOWN
        ):
            self._bomb_start = now
            return {Action.BOMB}
        self._begin(min(threats), annie, now)
        return self._buttons(0.0)

    def _begin(self, threat: Threat, annie: Position, now: float) -> None:
        _, x, on_floor = threat
        away = Action.LEFT if x >= annie.x else Action.RIGHT
        cornered = self._near_wall(away, annie.x)
        # Jump over floor explosives; over a bullet only when cornered.
        self._jumping = on_floor or cornered
        self._direction = OPPOSITE[away] if cornered else away
        self._duration = JUMP_FOR if self._jumping else WALK_FOR
        self._start = self._moved_at = now
        self._moved_x = annie.x
        self.escapes += 1

    def _buttons(self, elapsed: float) -> set[Action]:
        if self._jumping and elapsed < JUMP_PRESS:
            return {self._direction, Action.JUMP}
        return {self._direction}

    def _blocked(self, x: int, now: float) -> bool:
        if x != self._moved_x:
            self._moved_x, self._moved_at = x, now
            return False
        return now - self._moved_at > BLOCKED_AFTER

    def _near_wall(self, direction: Action, x: int) -> bool:
        wall = self._walls.get(direction)
        return wall is not None and abs(x - wall) <= WALL_DX

    def _forget_passed_walls(self, x: int) -> None:
        """Walking past a remembered wall proves it is not there (new stage)."""
        if x < self._walls.get(Action.LEFT, x):
            del self._walls[Action.LEFT]
        if x > self._walls.get(Action.RIGHT, x):
            del self._walls[Action.RIGHT]

    def threats(self, state: GameState, now: float) -> list[Threat]:
        """Whatever is about to hit Annie."""
        annie = state.annie.body
        if annie is None:
            self._tracks.clear()
            return []
        found = []
        tracks = {}
        for bullet in state.projectiles:
            tracks[bullet.slot] = self._track(bullet, now)
            arrival = predict(tracks[bullet.slot], annie, now)
            if arrival:
                found.append((*arrival, False))
        self._tracks = tracks
        for hazard in state.hazards:
            if (
                abs(hazard.x - annie.x) <= HAZARD_DX
                and abs(hazard.y - annie.y) <= HAZARD_DY
            ):
                found.append((0.0, hazard.x, True))
        return found

    def _track(
        self, bullet: Projectile, now: float
    ) -> tuple[float, Position, Position]:
        previous = self._tracks.get(bullet.slot)
        position = bullet.position
        if previous:
            first_time, first, last = previous
            if abs(position.x - last.x) + abs(position.y - last.y) <= MAX_STEP:
                return first_time, first, position
        return now, position, position


def predict(
    track: tuple[float, Position, Position], annie: Position, now: float
) -> tuple[float, float] | None:
    first_time, first, last = track
    age = now - first_time
    if age < MIN_TRACK:
        return None
    vx, vy = (last.x - first.x) / age, (last.y - first.y) / age
    if vy < MIN_VY:
        return None
    seconds = (annie.y - CHEST_HEIGHT - last.y) / vy
    if not 0 <= seconds <= DODGE_LEAD:
        return None
    x = last.x + vx * seconds
    return (seconds, x) if abs(x - annie.x) <= HIT_DX else None
