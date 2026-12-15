"""Predict where enemy attacks will arrive and roll out of the way.

The dodge (told by the player, measured in the game): with SHOOT held, a
direction plus one JUMP press makes a low roll to that side (~80 px, ~0.4 s,
invulnerable: Annie's category turns 0x1F). Without SHOOT held, JUMP is a
tall jump with no protection. The roll is used only to escape something.
"""

from __future__ import annotations

from controllers.input_mapping.snes import Action
from core.game_state.state import GameState, Gun, Position, Projectile

CHEST_HEIGHT = 40  # pixels above the base where bullets arrive
HEAD_HEIGHT = 60  # a falling enemy below this touches Annie
# Slower bodies are walking or jumping knife bandits: hit them, do not roll.
MIN_FALL_VY = 150.0  # pixels/second
HIT_DX = 20  # a bullet arriving this close to Annie's column hits her
FALL_DX = 28  # a falling enemy is wider than a bullet
VELOCITY_WINDOW = 0.12  # seconds: falls accelerate, so use recent motion
DODGE_LEAD = 0.5  # seconds before arrival to start moving
MIN_VY = 15.0  # pixels/second; slower objects are not incoming bullets
MIN_TRACK = 0.05  # seconds of movement needed to estimate the velocity
MAX_STEP = 30  # pixels between frames; more means the slot was reused

# The roll: SHOOT first (so JUMP is not a plain jump), then the direction,
# then one JUMP press. (start, end) in seconds.
DIRECTION_FROM = 0.03
JUMP_PRESS = (0.06, 0.14)
ROLL_FOR = 0.55
BLOCKED_AFTER = 0.35  # seconds without moving once the roll has started: wall
WALL_DX = 30  # this close to a known wall there is no room to escape

# The boss machine gun fires 0.4-1.1 s after its timer reaches zero: jump
# twice (without SHOOT, so it is a tall jump) out of its front.
GUN_DX = 56  # pixels from its centre that count as "in front"
GUN_PRESSES = ((0.05, 0.13), (0.35, 0.43))  # seconds: JUMP, then JUMP in the air
GUN_JUMP_FOR = 1.0
GUN_JUMP_REST = 0.2  # on the ground before jumping again
GUN_MOVING = 0.5  # seconds since the boss last moved to call it moving

# Under a falling bomb in a corner, a double jump towards the open side works
# better than a roll (told by the player).
CORNER_DX = 56
ARENA_WIDTH = 256  # the boss arenas do not scroll
# Lobbed bombs explode where they come down: leave before they get there.
BOMB_DX = 40  # pixels from Annie's column
HAZARD_DX = 30  # ropes and aimed shots are wider than a bullet
HAZARD_STEP = 60  # pixels between reads: they fly faster than bullets
# The flying boss's knife pass: it comes down to the players and crosses the
# screen; double jump against its movement (told by the player).
SWOOP_LOW = 50  # pixels above Annie's base: it has come down
SWOOP_DX = 200  # he starts from the far side: jump as soon as he sets off
SWOOP_MIN_MOVE = 10  # pixels travelled in the window
# Measured in three passes: he lands on a far side, waits 1.0 s, then runs at
# ~360 px/s. A double jump needs ~0.45 s to be clear of him.
SWOOP_FLOOR = 15  # pixels above Annie's base: standing on the floor
SWOOP_FAR = 40
SWOOP_WAIT = 1.0
SWOOP_SPEED = 360.0
SWOOP_RISE = 0.45
SPRAY_DX = 24  # this close to the corner she is clear of the spray
SPRAY_HOLD = 0.4  # seconds: the shots blink between bursts
# The claws bob up to ~50 px while idle and home in on a player as they drop.
CLAW_STARTS = 125  # pixels above her base: below this it is really coming down
CLAW_MAX_DRIFT = 90  # pixels it can still travel sideways
# A dive takes only ~0.35 s from the top, far faster than the idle bob
# (~90 px/s), so its speed gives it away while it is still high.
CLAW_DIVE_SPEED = 150.0  # pixels/second downwards
CLAW_WINDOW = 0.1  # seconds
BOMB_LOW = 150  # pixels above her base; the drone's shots drop in 0.2 s
ROLL_DISTANCE = 80  # pixels covered by a side roll
# The white orbs stay on the floor and still hurt (recorded).
RESTING = 20  # pixels above her base: it is lying on the floor
RESTING_DX = 30
EDGE = 24  # pixels from the screen edge that a roll cannot go past
CLEAR_ENOUGH = 60  # beyond this, more room makes no difference
BOMB_FALL_HOLD = 0.3  # seconds a fall is remembered between memory updates

# A sweeping flame: the Y+B side roll against its movement (told by the player).
# A tall jump is too slow: the flame crosses at ~700 px/s.
FLAME_REACH_UP = 75  # pixels above Annie's base where it still burns her
# A flame resting on a spot trembles by up to ~20 px: it only counts as
# sweeping if it really travelled during the window.
FLAME_WINDOW = 0.2  # seconds
FLAME_MIN_SPAN = 0.05
FLAME_MOVED = 25  # pixels
# Roll when the nearest burning part still coming is this close.
FLAME_GAP = 160

BOMB_THREATS = 3  # bullets arriving together that justify a bomb
BOMB_PRESS = 0.1
BOMB_COOLDOWN = 8.0

# Machine gun: single fast shots are a noisy signal, so only a burst counts
# (measured: 42% of burst alarms preceded a hit, against 26% for one shot).
BURST_SHOTS = 3
BULLET, FALL = "bullet", "fall"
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
        self._jump_start = float("-inf")
        self._gun_timer = 0
        self._sprayed_at = float("-inf")
        self._swoop: list[tuple[float, int]] = []
        self._landed_at: tuple[float, int] | None = None  # (time, x) of the flyer
        self._flame: list[tuple[float, float]] = []  # recent (time, centre x)
        self.flame_still = False  # a flame is resting on the floor
        self.bombs_falling = False
        self._bomb_y: dict[int, int] = {}
        self._claws: dict[int, list[tuple[float, Position]]] = {}
        self._fell_at = float("-inf")
        self._gun_x: int | None = None
        self._gun_heading = 0
        self._gun_moved_at = float("-inf")
        self.escapes = 0
        self.jumping = False  # a double jump is in progress
        self.incoming: list[Projectile] = []  # bullets coming down this frame

    def decide(self, state: GameState, now: float) -> set[Action] | None:
        """Buttons to hold while escaping, or None when there is no danger."""
        threats = self.threats(state, now)
        if now - self._bomb_start < BOMB_PRESS:
            return {Action.BOMB}
        annie = state.annie.body
        self._forget_passed_walls(annie.x)
        self._watch_flame(state, now)
        self._watch_bombs(state, now)
        self._watch_claws(state, now)
        self._watch_spray(state, now)
        self._watch_swoop(state, now)
        jump = self._gun_jump(state, now)
        if jump is not None:
            self.jumping = True
            return jump
        self.jumping = False
        elapsed = now - self._start
        if elapsed < self._duration:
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
        open_side = self.open_side(state)
        if threat[2] == FALL and open_side:
            self._start_jump(open_side, annie.x, now)
            self.jumping = True
            return self._jump_buttons(annie.x, now)
        self._begin(threat, annie, now)
        return self._buttons(0.0)

    def _gun_jump(self, state: GameState, now: float) -> set[Action] | None:
        annie, gun = state.annie.body, state.gun
        spinning_up = gun is not None and gun.timer == 0 and self._gun_timer > 0
        self._gun_timer = gun.timer if gun else 0
        self._follow(gun, now)
        firing = gun is not None and bool(state.fast_shots)
        rested = now - self._jump_start >= GUN_JUMP_FOR + GUN_JUMP_REST
        if (spinning_up or firing) and rested and abs(annie.x - gun.x) <= GUN_DX:
            away = Action.RIGHT if annie.x >= gun.x else Action.LEFT
            if now - self._gun_moved_at < GUN_MOVING:  # opposite to the boss
                away = Action.LEFT if self._gun_heading > 0 else Action.RIGHT
            if self._near_wall(away, annie.x):
                away = OPPOSITE[away]
            self._start_jump(away, annie.x, now)
        return self._jump_buttons(annie.x, now)

    def _watch_flame(self, state: GameState, now: float) -> None:
        """Roll when a sweeping flame is about to reach Annie."""
        annie = state.annie.body
        self.flame_still = False
        low = [p for p in state.flames if annie.y - p.y <= FLAME_REACH_UP]
        if not low:
            self._flame = []
            return
        centre = sum(p.x for p in low) / len(low)
        recent = [s for s in self._flame if now - s[0] <= FLAME_WINDOW]
        self._flame = recent + [(now, centre)]
        then, previous = self._flame[0]
        if now - then < FLAME_MIN_SPAN:
            return
        moved = centre - previous
        if abs(moved) < FLAME_MOVED:
            self.flame_still = True
            return
        heading = 1 if moved > 0 else -1
        # Only parts still coming towards her count.
        coming = any(0 < (annie.x - p.x) * heading <= FLAME_GAP for p in low)
        if coming and now - self._start >= ROLL_FOR:
            away = Action.LEFT if heading > 0 else Action.RIGHT
            self._direction = OPPOSITE[away] if self._near_wall(away, annie.x) else away
            self._duration = ROLL_FOR
            self._start = self._moved_at = now
            self._moved_x = annie.x
            self.escapes += 1

    def _start_jump(self, direction: Action | None, x: int, now: float) -> None:
        self._direction = direction
        self._jump_start = self._moved_at = now
        self._moved_x = x
        self._duration = 0.0  # drop any roll in progress
        self.escapes += 1

    def _jump_buttons(self, x: int, now: float) -> set[Action] | None:
        elapsed = now - self._jump_start
        if elapsed >= GUN_JUMP_FOR:
            return None
        pressed = any(start <= elapsed < end for start, end in GUN_PRESSES)
        if self._direction is None:  # straight up
            return {Action.JUMP} if pressed else set()
        if x != self._moved_x:
            self._moved_x, self._moved_at = x, now
        elif now - self._moved_at > BLOCKED_AFTER:  # screen edge: go back
            self._walls[self._direction] = x
            self._direction = OPPOSITE[self._direction]
            self._moved_at = now
        return {self._direction, Action.JUMP} if pressed else {self._direction}

    def _watch_bombs(self, state: GameState, now: float) -> None:
        annie = state.annie.body
        heights = {b.slot: b.position.y for b in state.bombs}
        falling = [
            b for b in state.bombs if b.position.y > self._bomb_y.get(b.slot, 9999)
        ]
        if falling:
            self._fell_at = now
        self._bomb_y = heights
        lying = [
            b
            for b in state.bombs
            if 0 <= annie.y - b.position.y <= RESTING
            and abs(b.position.x - annie.x) <= RESTING_DX
        ]
        for bomb in falling + lying:
            x, height = bomb.position.x, annie.y - bomb.position.y
            if abs(x - annie.x) <= BOMB_DX and height <= BOMB_LOW:
                self._escape_bomb(state, x, now)
                break
        self.bombs_falling = now - self._fell_at < BOMB_FALL_HOLD

    def _watch_spray(self, state: GameState, now: float) -> None:
        """The spray spares only the corners: roll there if caught away."""
        if state.spray:
            self._sprayed_at = now
        if state.home is None or now - self._sprayed_at >= SPRAY_HOLD:
            return
        x = state.annie.body.x
        if abs(x - state.home) > SPRAY_DX and now - self._start >= ROLL_FOR:
            self._roll(Action.RIGHT if state.home > x else Action.LEFT, x, now)

    def _roll(self, direction: Action, x: int, now: float) -> None:
        self._direction = direction
        self._duration = ROLL_FOR
        self._start = self._moved_at = now
        self._moved_x = x
        self.escapes += 1

    def _watch_swoop(self, state: GameState, now: float) -> None:
        annie, flyer = state.annie.body, state.flyer
        if flyer is None or annie.y - flyer.y > SWOOP_LOW:
            self._swoop = []
            self._landed_at = None
            return
        self._time_swoop(annie, flyer, now)
        recent = [s for s in self._swoop if now - s[0] <= FLAME_WINDOW]
        self._swoop = recent + [(now, flyer.x)]
        moved = flyer.x - self._swoop[0][1]
        heading = 1 if moved > 0 else -1
        coming = 0 < (annie.x - flyer.x) * heading <= SWOOP_DX
        rested = now - self._jump_start >= GUN_JUMP_FOR + GUN_JUMP_REST
        if abs(moved) >= SWOOP_MIN_MOVE and coming and rested:
            away = Action.LEFT if heading > 0 else Action.RIGHT
            self._start_jump(away, annie.x, now)

    def _time_swoop(self, annie: Position, flyer: Position, now: float) -> None:
        """Jump on the clock: by the time he is seen moving it is late."""
        gap = annie.x - flyer.x
        if annie.y - flyer.y > SWOOP_FLOOR or abs(gap) < SWOOP_FAR:
            self._landed_at = None
            return
        if self._landed_at is None or abs(flyer.x - self._landed_at[1]) > 6:
            self._landed_at = (now, flyer.x)
            return
        due = SWOOP_WAIT + abs(gap) / SWOOP_SPEED - SWOOP_RISE
        rested = now - self._jump_start >= GUN_JUMP_FOR + GUN_JUMP_REST
        if now - self._landed_at[0] >= due and rested:
            self._start_jump(Action.LEFT if gap > 0 else Action.RIGHT, annie.x, now)

    def _watch_claws(self, state: GameState, now: float) -> None:
        """Roll away from where a diving claw is going to hit."""
        annie = state.annie.body
        tracks = {}
        for claw in state.claws:
            recent = [
                s for s in self._claws.get(claw.slot, []) if now - s[0] <= CLAW_WINDOW
            ]
            tracks[claw.slot] = recent + [(now, claw.position)]
        self._claws = tracks
        for track in tracks.values():
            (then, was), (_, here) = track[0], track[-1]
            fallen = here.y - was.y
            if fallen <= 0:
                continue
            diving = now - then >= 0.05 and fallen / (now - then) >= CLAW_DIVE_SPEED
            if not diving and annie.y - here.y > CLAW_STARTS:
                continue
            drift = (here.x - was.x) * (annie.y - here.y) / fallen
            landing = here.x + max(-CLAW_MAX_DRIFT, min(drift, CLAW_MAX_DRIFT))
            if abs(landing - annie.x) <= BOMB_DX and now - self._start >= ROLL_FOR:
                away = Action.LEFT if landing >= annie.x else Action.RIGHT
                if state.home is not None:  # no room behind her: roll through
                    edge = ARENA_WIDTH if away == Action.RIGHT else 0
                    if abs(edge - annie.x) < ROLL_DISTANCE / 2:
                        away = OPPOSITE[away]
                    self._roll(away, annie.x, now)
                else:
                    self._begin((0.0, landing, BULLET), annie, now)
                return

    def _escape_bomb(self, state: GameState, x: int, now: float) -> None:
        """Roll to the roomier side; a double jump from the gun boss's corners."""
        rolling = now - self._start < ROLL_FOR
        if rolling or now - self._jump_start < GUN_JUMP_FOR + GUN_JUMP_REST:
            return
        annie = state.annie.body
        open_side = self.open_side(state)
        if open_side and state.gun is not None:
            self._start_jump(open_side, annie.x, now)
            return
        self._direction = self._roomier_side(state, x)
        self._duration = ROLL_FOR
        self._start = self._moved_at = now
        self._moved_x = annie.x
        self.escapes += 1

    def _roomier_side(self, state: GameState, threat_x: int) -> Action:
        """Where a roll ends farthest from everything coming down."""
        annie = state.annie.body
        arena = state.gun is not None or any(e.arena for e in state.enemies)

        def room(direction: Action) -> int:
            side = 1 if direction == Action.RIGHT else -1
            spot = annie.x + side * ROLL_DISTANCE
            if arena:
                spot = max(EDGE, min(spot, ARENA_WIDTH - EDGE))
            elif self._near_wall(direction, annie.x):
                spot = annie.x
            gaps = [abs(b.position.x - spot) for b in state.bombs]
            return min([CLEAR_ENOUGH, *gaps])

        away = Action.LEFT if threat_x >= annie.x else Action.RIGHT
        return max((away, OPPOSITE[away]), key=room)  # a tie keeps "away"

    def open_side(self, state: GameState) -> Action | None:
        """Where to jump to leave a corner; None when not in one."""
        x = state.annie.body.x
        if flying_threat(state):  # its corner is the safe place
            return None
        arena = state.gun is not None or any(e.arena for e in state.enemies)
        if (arena and x <= CORNER_DX) or self._near_wall(Action.LEFT, x):
            return Action.RIGHT
        if (arena and x >= ARENA_WIDTH - CORNER_DX) or self._near_wall(Action.RIGHT, x):
            return Action.LEFT
        return None

    def _follow(self, gun: Gun | None, now: float) -> None:
        """Remember which way the boss is moving."""
        if gun is None:
            self._gun_x = None
            return
        if self._gun_x is not None and gun.x != self._gun_x:
            self._gun_heading = 1 if gun.x > self._gun_x else -1
            self._gun_moved_at = now
        self._gun_x = gun.x

    def _begin(self, threat: Threat, annie: Position, now: float) -> None:
        _, x, _ = threat
        away = Action.LEFT if x >= annie.x else Action.RIGHT
        # Against a wall, roll through the threat: she is invulnerable.
        self._direction = OPPOSITE[away] if self._near_wall(away, annie.x) else away
        self._duration = ROLL_FOR
        self._start = self._moved_at = now
        self._moved_x = annie.x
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
        thrown_back = {d.slot for d in state.dynamite}  # she goes to get these
        for body in state.bodies:  # enemies falling onto her
            if body.slot in thrown_back:
                continue
            tracks[body.slot] = self._track(body, now)
            arrival = predict(
                tracks[body.slot], annie, now, HEAD_HEIGHT, FALL_DX, MIN_FALL_VY
            )
            if arrival:
                found.append((*arrival, FALL))

        aimed = []
        for thing in state.hazards:
            tracks[thing.slot] = self._track(thing, now, HAZARD_STEP)
            arrival = reaches_body(tracks[thing.slot], annie, HAZARD_DX)
            if arrival:
                aimed.append((*arrival, BULLET))
        if aimed:
            found.append(min(aimed))  # one roll, not a bomb, for a volley
        burst = []
        for shot in state.fast_shots:
            tracks[shot.slot] = self._track(shot, now)
            arrival = reaches_body(tracks[shot.slot], annie, HIT_DX)
            if arrival:
                burst.append((*arrival, BULLET))
        if len(burst) >= BURST_SHOTS:
            found.append(min(burst))  # one escape, not a bomb, for the burst
        self._tracks = tracks
        return found

    def _track(
        self, thing: Projectile, now: float, max_step: int = MAX_STEP
    ) -> Track:
        """Recent (time, position) samples of one object."""
        previous = self._tracks.get(thing.slot, [])
        position = thing.position
        if previous:
            last = previous[-1][1]
            if abs(position.x - last.x) + abs(position.y - last.y) > max_step:
                previous = []  # the slot now holds another object
        samples = [s for s in previous if now - s[0] <= VELOCITY_WINDOW]
        if previous and not samples:
            samples = [previous[-1]]
        return samples + [(now, position)]


def flying_threat(state: GameState) -> bool:
    """A shooter overhead: stay at the ends of the screen (told by the player)."""
    return any(e.urgent and e.reach for e in state.enemies)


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
    track: Track,
    annie: Position,
    now: float,
    height: int,
    reach: int = HIT_DX,
    min_vy: float = MIN_VY,
) -> tuple[float, float] | None:
    """When and where something moving down crosses `height` above Annie."""
    (first_time, first), (_, last) = track[0], track[-1]
    age = now - first_time
    if age < MIN_TRACK:
        return None
    vx, vy = (last.x - first.x) / age, (last.y - first.y) / age
    if vy < min_vy:
        return None
    seconds = (annie.y - height - last.y) / vy
    if not 0 <= seconds <= DODGE_LEAD:
        return None
    x = last.x + vx * seconds
    return (seconds, x) if abs(x - annie.x) <= reach else None
