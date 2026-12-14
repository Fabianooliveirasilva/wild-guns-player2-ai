"""Predict where enemy attacks will arrive and roll out of the way.

The dodge (told by the player, measured in the game): with SHOOT held, a
direction plus one JUMP press makes a low roll to that side (~80 px, ~0.4 s,
invulnerable: Annie's category turns 0x1F). Without SHOOT held, JUMP is a
tall jump with no protection. Every threat is answered with the roll,
including knife bandits closing in.
"""

from __future__ import annotations

from controllers.input_mapping.snes import Action
from core.game_state.state import GameState, Position, Projectile

CHEST_HEIGHT = 40  # pixels above the base where bullets arrive
HEAD_HEIGHT = 60  # a falling enemy below this touches Annie
HIT_DX = 20  # a bullet arriving this close to Annie's column hits her
FALL_DX = 28  # a falling enemy is wider than a bullet
VELOCITY_WINDOW = 0.12  # seconds: falls accelerate, so use recent motion
DODGE_LEAD = 0.5  # seconds before arrival to start moving
MIN_VY = 15.0  # pixels/second; slower objects are not incoming bullets
MIN_TRACK = 0.05  # seconds of movement needed to estimate the velocity
MAX_STEP = 30  # pixels between frames; more means the slot was reused
HAZARD_DX = 40  # a floor explosive this close must be jumped over
HAZARD_DY = 12

# The roll: SHOOT first (so JUMP is not a plain jump), then the direction,
# then one JUMP press. (start, end) in seconds.
DIRECTION_FROM = 0.03
JUMP_PRESS = (0.06, 0.14)
ROLL_FOR = 0.55
BLOCKED_AFTER = 0.35  # seconds without moving once the roll has started: wall
WALL_DX = 30  # this close to a known wall there is no room to escape
KNIFE_DX = 40  # a body closing in this near is about to strike
KNIFE_MIN_SPEED = 20.0  # pixels/second towards her; leftovers stand still

PICKUP_DX = 10  # bomb this close is under her feet
PICKUP_TAPS = ((0.0, 0.05), (0.10, 0.15))  # SHOOT pressed during these
PICKUP_FOR = 0.25

BOMB_THREATS = 3  # bullets arriving together that justify a bomb
BOMB_PRESS = 0.1
BOMB_COOLDOWN = 8.0

BULLET, FLOOR, FALL, KNIFE = "bullet", "floor", "fall", "knife"
Threat = tuple[float, float, str]  # seconds to arrival, x, kind
Track = list[tuple[float, Position]]
OPPOSITE = {Action.LEFT: Action.RIGHT, Action.RIGHT: Action.LEFT}


class Dodger:
    def __init__(self) -> None:
        self._tracks: dict[int, Track] = {}
        self._start = float("-inf")
        self._duration = 0.0
        self._direction = Action.LEFT
        self._moved_x: int | None = None
        self._moved_at = 0.0
        self._walls: dict[Action, int] = {}  # learned limits of the stage
        self._bomb_start = float("-inf")
        self.escapes = 0
        self.pickups = 0
        self.incoming: list[Projectile] = []  # bullets coming down this frame
        self._picking = False

    def decide(self, state: GameState, now: float) -> set[Action] | None:
        """Buttons to hold while escaping, or None when there is no danger."""
        threats = self.threats(state, now)
        if now - self._bomb_start < BOMB_PRESS:
            return {Action.BOMB}
        annie = state.annie.body
        self._forget_passed_walls(annie.x)
        elapsed = now - self._start
        if elapsed < self._duration:
            if self._picking:
                return self._pickup_buttons(elapsed)
            if self._blocked(annie.x, now, elapsed):
                self._walls[self._direction] = annie.x
                self._duration = 0.0  # roll the other way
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
        threat = min(threats)
        _, x, kind = threat
        away = Action.LEFT if x >= annie.x else Action.RIGHT
        if kind == FLOOR and self._near_wall(away, annie.x):
            if abs(x - annie.x) > PICKUP_DX:
                return set()  # cornered: stand still until it reaches her feet
            self._start, self._duration, self._picking = now, PICKUP_FOR, True
            self.pickups += 1
            return self._pickup_buttons(0.0)
        self._begin(threat, annie, now)
        return self._buttons(0.0)

    def _pickup_buttons(self, elapsed: float) -> set[Action]:
        pressed = any(start <= elapsed < end for start, end in PICKUP_TAPS)
        return {Action.SHOOT} if pressed else set()

    def _begin(self, threat: Threat, annie: Position, now: float) -> None:
        _, x, _ = threat
        away = Action.LEFT if x >= annie.x else Action.RIGHT
        # Against a wall, roll through the threat: she is invulnerable.
        self._direction = OPPOSITE[away] if self._near_wall(away, annie.x) else away
        self._duration = ROLL_FOR
        self._start = self._moved_at = now
        self._moved_x = annie.x
        self._picking = False
        self.escapes += 1

    def _buttons(self, elapsed: float) -> set[Action]:
        buttons = {Action.SHOOT}
        if elapsed >= DIRECTION_FROM:
            buttons.add(self._direction)
        if JUMP_PRESS[0] <= elapsed < JUMP_PRESS[1]:
            buttons.add(Action.JUMP)
        return buttons

    def _blocked(self, x: int, now: float, elapsed: float) -> bool:
        if x != self._moved_x:
            self._moved_x, self._moved_at = x, now
            return False
        return elapsed > BLOCKED_AFTER and self._moved_at == self._start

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
        self.incoming = []
        for bullet in state.projectiles:
            tracks[bullet.slot] = self._track(bullet, now)
            if descending(tracks[bullet.slot]):
                self.incoming.append(bullet)
            arrival = predict(tracks[bullet.slot], annie, now, CHEST_HEIGHT)
            if arrival:
                found.append((*arrival, BULLET))
        for body in state.bodies:  # enemies falling or jumping onto her
            tracks[body.slot] = self._track(body, now)
            arrival = predict(tracks[body.slot], annie, now, HEAD_HEIGHT, FALL_DX)
            if (  # jumping at her from mid height (walkers are for the gun butt)
                arrival is None
                and body.position.y > annie.y - HEAD_HEIGHT
                and descending(tracks[body.slot])
            ):
                arrival = reaches_body(tracks[body.slot], annie, FALL_DX)
            if arrival:
                found.append((*arrival, FALL))
            elif closing_in(tracks[body.slot], annie):
                found.append((0.0, body.position.x, KNIFE))
        self._tracks = tracks
        for hazard in state.hazards:
            if (
                abs(hazard.x - annie.x) <= HAZARD_DX
                and abs(hazard.y - annie.y) <= HAZARD_DY
            ):
                found.append((0.0, hazard.x, FLOOR))
        return found

    def _track(self, thing: Projectile, now: float) -> Track:
        """Recent (time, position) samples of one object."""
        previous = self._tracks.get(thing.slot, [])
        position = thing.position
        if previous:
            last = previous[-1][1]
            if abs(position.x - last.x) + abs(position.y - last.y) > MAX_STEP:
                previous = []  # the slot now holds another object
        samples = [s for s in previous if now - s[0] <= VELOCITY_WINDOW]
        if previous and not samples:
            samples = [previous[-1]]
        return samples + [(now, position)]


def closing_in(track: Track, annie: Position) -> bool:
    """A body near her height that is moving towards her: a knife attack."""
    (first_time, first), (last_time, last) = track[0], track[-1]
    age = last_time - first_time
    gap = annie.x - last.x
    if age < MIN_TRACK or abs(gap) > KNIFE_DX or not -12 <= annie.y - last.y <= 90:
        return False
    speed = (last.x - first.x) / age
    return abs(speed) >= KNIFE_MIN_SPEED and speed * gap > 0


def descending(track: Track) -> bool:
    (first_time, first), (last_time, last) = track[0], track[-1]
    age = last_time - first_time
    return age >= MIN_TRACK and (last.y - first.y) / age >= MIN_VY


BODY_HEIGHT = 90  # pixels above her base that her body covers
MIN_SPEED = 30.0  # pixels/second; slower things are not attacking


def reaches_body(
    track: Track, annie: Position, reach: int
) -> tuple[float, float] | None:
    """When something moving in a straight line enters Annie's body box."""
    (first_time, first), (last_time, last) = track[0], track[-1]
    age = last_time - first_time
    if age < MIN_TRACK:
        return None
    vx, vy = (last.x - first.x) / age, (last.y - first.y) / age
    if abs(vx) + abs(vy) < MIN_SPEED:
        return None
    steps = int(DODGE_LEAD * 60)
    for step in range(steps + 1):
        t = step / 60
        x, y = last.x + vx * t, last.y + vy * t
        if abs(x - annie.x) <= reach and annie.y - BODY_HEIGHT <= y <= annie.y + 10:
            return t, x
    return None


def predict(
    track: Track, annie: Position, now: float, height: int, reach: int = HIT_DX
) -> tuple[float, float] | None:
    """When and where something moving down crosses `height` above Annie."""
    (first_time, first), (_, last) = track[0], track[-1]
    age = now - first_time
    if age < MIN_TRACK:
        return None
    vx, vy = (last.x - first.x) / age, (last.y - first.y) / age
    if vy < MIN_VY:
        return None
    seconds = (annie.y - height - last.y) / vy
    if not 0 <= seconds <= DODGE_LEAD:
        return None
    x = last.x + vx * seconds
    return (seconds, x) if abs(x - annie.x) <= reach else None
