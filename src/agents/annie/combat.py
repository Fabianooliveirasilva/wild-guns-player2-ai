"""Annie's combat rules: pick a target, move the crosshair to it, shoot.

While SHOOT is held the D-pad moves only the crosshair; when it is released
the D-pad also walks Annie, so the agent alternates between both modes.
Jumping and dodging need threat detection and are left for Phase 5.
"""

from __future__ import annotations

from controllers.input_mapping.snes import Action
from core.game_state.state import Enemy, GameState, Position

AIM_DEADZONE = 6  # pixels
MAX_TARGET_DX = 256  # one screen; the camera position is unknown
# Releasing and re-pressing SHOOT quickly throws the lasso, so keep it held
# for a moment after the last target disappears.
SHOOT_HOLD = 0.4  # seconds
# Most objects store their base (feet), some their centre, so aim at the body
# first and try other heights while the score does not rise.
AIM_HEIGHTS = (-20, -36, 0)
BOSS_AIM_HEIGHTS = (0, -20, 20)  # bosses store their centre
TRY_HEIGHT_FOR = 0.6  # seconds
GIVE_UP_AFTER = 2.0  # seconds on target with no points: probably not an enemy
IGNORE_FOR = 4.0
MIN_SPACING = 56  # pixels between Annie and Clint
STUCK_AFTER = 0.5  # seconds walking without moving: screen edge


class CombatAgent:
    def __init__(self) -> None:
        self.target: Enemy | None = None
        self._score = 0
        self._height = 0  # index in AIM_HEIGHTS; kept while it earns points
        self._on_target_since: float | None = None
        self._ignored: dict[int, float] = {}
        self._last_target_time = float("-inf")
        self._walk_side = 0
        self._walk_x: int | None = None
        self._walk_since = 0.0

    def decide(self, state: GameState, now: float) -> set[Action]:
        if not state.is_valid:
            self.target = None
            return set()
        self.target = self._select_target(state, now)
        if self.target:
            self._last_target_time = now
            self._walk_side = 0
            point = self._aim_point(self.target, now)
            return {Action.SHOOT} | aim(state.annie.crosshair, point)
        if now - self._last_target_time < SHOOT_HOLD:
            return {Action.SHOOT}
        return self._keep_spacing(state, now)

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
        if current is None:
            self._on_target_since = None
            self._height = 0
            self._score = state.annie.score or 0
            crosshair = state.annie.crosshair
            return min(
                candidates.values(),
                key=lambda e: distance(crosshair, e.position),
                default=None,
            )
        # Keep the same target, but give up if shooting it earns nothing.
        # The timer starts when the crosshair first reaches it.
        score = state.annie.score or 0
        if score > self._score:
            if self._on_target_since is not None:  # remember what worked
                tried = int((now - self._on_target_since) / TRY_HEIGHT_FOR)
                self._height = (self._height + tried) % len(AIM_HEIGHTS)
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
        if self._on_target_since is not None:
            waited = now - self._on_target_since
            height = int(waited / TRY_HEIGHT_FOR)
        else:
            height = 0
        heights = BOSS_AIM_HEIGHTS if target.is_boss else AIM_HEIGHTS
        offset = heights[(self._height + height) % len(heights)]
        return Position(target.position.x, max(target.position.y + offset, 0))

    def _keep_spacing(self, state: GameState, now: float) -> set[Action]:
        """Step away from Clint so the two do not stand on top of each other."""
        annie, clint = state.annie.body, state.clint.body
        if clint is None or abs(annie.x - clint.x) >= MIN_SPACING:
            self._walk_side = 0
            return set()
        if not self._walk_side:
            self._walk_side = 1 if annie.x >= clint.x else -1
            self._walk_x, self._walk_since = annie.x, now
        elif annie.x != self._walk_x:
            self._walk_x, self._walk_since = annie.x, now
        elif now - self._walk_since > STUCK_AFTER:
            self._walk_side = -self._walk_side
            self._walk_since = now
        return {Action.RIGHT if self._walk_side > 0 else Action.LEFT}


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
