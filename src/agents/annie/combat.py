"""Annie's rules: pick a target that helps Clint, shoot it, stay near him.

While SHOOT is held the D-pad moves only the crosshair; when it is released
the D-pad also walks Annie, so the agent alternates between both modes.
Escaping bullets (dodge.py) comes before everything else.
"""

from __future__ import annotations

from agents.annie.dodge import Dodger
from controllers.input_mapping.snes import Action
from core.game_state.state import Enemy, GameState, Position

AIM_DEADZONE = 6  # pixels
MAX_TARGET_DX = 256  # one screen; the camera position is unknown
# Releasing and re-pressing SHOOT quickly throws the lasso, so keep it held
# for a moment after the last target disappears.
SHOOT_HOLD = 0.4  # seconds
# Most objects store their base (feet), some their centre, so aim at the body
# first and try other heights while the score does not rise. -72 reaches the
# chest of the tall robots.
AIM_HEIGHTS = (-20, -36, -72, 0)
BOSS_AIM_HEIGHTS = (0, -20, 20)  # bosses store their centre
TRY_HEIGHT_FOR = 0.6  # seconds
GIVE_UP_AFTER = 2.6  # seconds on target with no points: probably not an enemy
IGNORE_FOR = 4.0
# Enemies right beside Annie (the knife bandits) are hit with the gun butt:
# 2-3 quick SHOOT taps (told by the player). Endless taps would be read as
# something else, so taps come in bursts.
# Knife bandits come up in front and are stored ~80 px above her base, so
# "beside" means close in x anywhere along her body height. Taps also shoot,
# so a wrong match costs little.
MELEE_DX = 20
MELEE_ABOVE = 90  # pixels above Annie's base
MELEE_BELOW = 12
MELEE_TAP = 0.05  # seconds pressed, then the same released
MELEE_TAPS = 3
MELEE_PAUSE = 0.3  # seconds between bursts

# Cooperation (pixels). Target costs are added to the crosshair distance.
THREAT_DX = 40  # an enemy this close to Clint's column threatens him
THREAT_BONUS = 120
CLAIMED_DX, CLAIMED_ABOVE, CLAIMED_BELOW = 24, 80, 16  # Clint's crosshair on it
CLAIMED_PENALTY = 120
MIN_SPACING = 56  # between Annie and Clint
MAX_SPACING = 140
REPOSITION_EVERY = 3.0  # seconds between steps taken during combat
REPOSITION_FOR = 0.35
STUCK_AFTER = 0.5  # seconds walking without moving: screen edge


class CombatAgent:
    def __init__(self) -> None:
        self.target: Enemy | None = None
        self.dodger = Dodger()
        self._melee_start = float("-inf")
        self._score = 0
        self._height = 0  # index in the aim heights; kept while it earns points
        self._on_target_since: float | None = None
        self._ignored: dict[int, float] = {}
        self._last_target_time = float("-inf")
        self._last_step = float("-inf")  # start of the last combat step
        self._walk_side = 0
        self._walk_x: int | None = None
        self._walk_since = 0.0

    def decide(self, state: GameState, now: float) -> set[Action]:
        if not state.is_valid:
            self.target = None
            return set()
        escape = self.dodger.decide(state, now)
        if escape is not None:
            return escape
        melee = self._enemy_beside(state)
        if melee:
            if now - self._melee_start > 2 * MELEE_TAP * MELEE_TAPS + MELEE_PAUSE:
                self._melee_start = now
            phase = int((now - self._melee_start) / MELEE_TAP)
            if not (phase < 2 * MELEE_TAPS and phase % 2 == 0):
                return set()  # released between taps (directions would walk)
        self.target = self._select_target(state, now)
        walk = self._walk_direction(state, now)
        if self.target:
            self._last_target_time = now
            if walk and not melee and self._stepping(now):
                return {walk}
            point = self._aim_point(self.target, now)
            return {Action.SHOOT} | aim(state.annie.crosshair, point)
        if melee:
            return {Action.SHOOT}
        if now - self._last_target_time < SHOOT_HOLD:
            return {Action.SHOOT}
        return {walk} if walk else set()

    def _enemy_beside(self, state: GameState) -> bool:
        annie = state.annie.body
        return any(
            not enemy.is_boss
            and abs(enemy.position.x - annie.x) <= MELEE_DX
            and -MELEE_BELOW <= annie.y - enemy.position.y <= MELEE_ABOVE
            for enemy in state.enemies
        )

    def _select_target(self, state: GameState, now: float) -> Enemy | None:
        on_screen = {
            enemy.slot: enemy
            for enemy in state.enemies
            if abs(enemy.position.x - state.annie.body.x) < MAX_TARGET_DX
        }
        # Given-up targets are only a last resort: a boss can be invulnerable
        # for a while, and standing idle is worse than trying again.
        candidates = {
            slot: enemy
            for slot, enemy in on_screen.items()
            if self._ignored.get(slot, 0) <= now
        } or on_screen
        previous = self.target
        current = candidates.get(previous.slot) if previous else None
        bosses = {slot: e for slot, e in candidates.items() if e.is_boss}
        if bosses:  # minions and orbs keep coming; the boss ends the fight
            candidates = bosses
            current = current if current and current.is_boss else None
        elif current and not threatens(current, state.clint.body):
            if any(threatens(e, state.clint.body) for e in candidates.values()):
                current = None  # go help Clint
        if current is None:
            self._on_target_since = None
            self._height = 0
            self._score = state.annie.score or 0
            return min(
                candidates.values(), key=lambda e: cost(e, state), default=None
            )
        # Keep the same target, but give up if shooting it earns nothing.
        # The timer starts when the crosshair first reaches it.
        score = state.annie.score or 0
        if score > self._score:
            if self._on_target_since is not None:  # remember what worked
                tried = int((now - self._on_target_since) / TRY_HEIGHT_FOR)
                self._height += tried
            self._on_target_since = None
        elif self._on_target_since is None:
            if not aim(state.annie.crosshair, self._aim_point(current, now)):
                self._on_target_since = now
        elif now - self._on_target_since > GIVE_UP_AFTER:
            self._ignored[current.slot] = now + IGNORE_FOR
            self.target = None
            self._on_target_since = None
            return self._select_target(state, now)
        self._score = score
        return current

    def _aim_point(self, target: Enemy, now: float) -> Position:
        tried = 0
        if self._on_target_since is not None:
            tried = int((now - self._on_target_since) / TRY_HEIGHT_FOR)
        heights = BOSS_AIM_HEIGHTS if target.is_boss else AIM_HEIGHTS
        offset = heights[(self._height + tried) % len(heights)]
        return Position(target.position.x, max(target.position.y + offset, 0))

    def _walk_direction(self, state: GameState, now: float) -> Action | None:
        """Where to step to keep a comfortable distance from Clint, if needed."""
        annie, clint = state.annie.body, state.clint.body
        if clint is None or MIN_SPACING <= abs(annie.x - clint.x) <= MAX_SPACING:
            self._walk_side = 0
            return None
        if abs(annie.x - clint.x) > MAX_SPACING:  # follow him
            self._walk_side = 0
            return Action.RIGHT if clint.x > annie.x else Action.LEFT
        # Too close: step away, turning around at the screen edge.
        if not self._walk_side:
            self._walk_side = 1 if annie.x >= clint.x else -1
            self._walk_x, self._walk_since = annie.x, now
        elif annie.x != self._walk_x:
            self._walk_x, self._walk_since = annie.x, now
        elif now - self._walk_since > STUCK_AFTER:
            self._walk_side = -self._walk_side
            self._walk_since = now
        return Action.RIGHT if self._walk_side > 0 else Action.LEFT

    def _stepping(self, now: float) -> bool:
        """During combat, walk only in short, spaced steps."""
        if now - self._last_step >= REPOSITION_EVERY:
            self._last_step = now
        return now - self._last_step < REPOSITION_FOR


def threatens(enemy: Enemy, clint: Position | None) -> bool:
    return clint is not None and abs(enemy.position.x - clint.x) < THREAT_DX


def claimed(enemy: Enemy, crosshair: Position | None) -> bool:
    """Whether Clint's crosshair is already on this enemy."""
    if crosshair is None:
        return False
    above = enemy.position.y - crosshair.y
    return (
        abs(enemy.position.x - crosshair.x) <= CLAIMED_DX
        and -CLAIMED_BELOW <= above <= CLAIMED_ABOVE
    )


def cost(enemy: Enemy, state: GameState) -> int:
    value = distance(state.annie.crosshair, enemy.position)
    if threatens(enemy, state.clint.body):
        value -= THREAT_BONUS
    if claimed(enemy, state.clint.crosshair):
        value += CLAIMED_PENALTY
    return value


def aim(crosshair: Position, target: Position) -> set[Action]:
    """Directions that bring the crosshair closer; empty when on target."""
    actions = set()
    if abs(target.x - crosshair.x) > AIM_DEADZONE:
        actions.add(Action.RIGHT if target.x > crosshair.x else Action.LEFT)
    if abs(target.y - crosshair.y) > AIM_DEADZONE:
        actions.add(Action.DOWN if target.y > crosshair.y else Action.UP)
    return actions


def distance(a: Position, b: Position) -> int:
    return abs(a.x - b.x) + abs(a.y - b.y)
