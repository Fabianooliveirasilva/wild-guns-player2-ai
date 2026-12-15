"""Annie's rules: pick a target that helps Clint, shoot it, stay near him.

While SHOOT is held the D-pad moves only the crosshair; when it is released
the D-pad also walks Annie, so the agent alternates between both modes.
Escaping bullets (dodge.py) comes before everything else.
"""

from __future__ import annotations

from dataclasses import dataclass

from agents.annie.dodge import Dodger, flying_threat
from controllers.input_mapping.snes import Action
from core.game_state.state import Enemy, GameState, Position, Projectile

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
# Tough targets (still alive after LASSO_AFTER) are usually big robots: try the
# head first, then lower, keeping whatever earns points.
ROBOT_HEIGHTS = (-80, -56, -36, -20)
# The turret robot is short: it spans ~50 px above its base (seen on screen).
TURRET_HEIGHTS = (-40, -24, -56)
ITEM_HEIGHTS = (-8, 0, -16)  # a bag is stored ~8 px below its centre
ROBOT_BONUS = 100  # target cost: deal with the turret robot first
ROBOT_LASSO_COOLDOWN = 6.0
# Dynamite lies ~2 s on the floor and starts exploding after ~1.7 s.
DYNAMITE_ON_FLOOR = 8  # pixels: this close to her base it has landed
DYNAMITE_FRESH = 1.1  # seconds after landing in which to go for it
DYNAMITE_RANGE = 130  # pixels she can cover in that time
DYNAMITE_TOUCH = 20
DYNAMITE_BLAST = 48
# Told by the player: press Y; if the stick is still there, press it twice.
# (start, end) in seconds of each press; SHOOT is released in between.
PICK_UP = ((0.08, 0.18), (0.5, 0.56), (0.62, 0.68))
PICK_UP_AGAIN = 0.9
# With the stick in hand (told by the player): release SHOOT, press it again.
AIM_STICK_FOR = 0.5  # seconds at most aiming before the throw
THROW_RELEASE = 0.15
THROW_PRESS = 0.15
HOLDING_FOR = 4.0  # seconds: give up if no throw was ever seen
BOMB_PRESS = 0.3  # a 0.1 s tap was once ignored by the game (recorded)
BOMB_RETRY = 1.5  # seconds before pressing again if no bomb was spent
BOMB_AGAIN = 10.0  # seconds before spending another on the same towers
# Told by the player: with a full stock the next bomb is wasted, so spend one
# when the screen is crowded (5 or more at once: ~5% of the time, recorded).
FULL_BOMBS = 5
CROWD = 5
ON_SCREEN_DX = 160
CORNER_CLEAR = 48  # a robot this close to her corner sends her across
CORNER_LEFT = 16  # pixels away from the corner that mean walking back
HOME_FAR = 12  # walk back to the home spot when farther than this
HOME_NEAR = 4  # ...until this close
CLAW_CLEAR = 44  # pixels to keep from the column of a raised claw
CLAW_RAISED = 110  # this far above her base it is about to come down
FLAME_CLEAR = 56  # pixels to keep from a flame resting on the floor
LASSO_HEIGHT = -36  # thrown at the body; at head height it passed over
TRY_HEIGHT_FOR = 0.6  # seconds
GIVE_UP_AFTER = 2.6  # seconds on target with no points: probably not an enemy
IGNORE_FOR = 4.0
UNREACHABLE_AFTER = 2.5  # seconds never on target: it is off the screen
# SHOOT taps, told by the player: 2-3 taps with an enemy beside her give the
# gun-butt blow (also while shooting); quick taps after a pause throw the
# lasso, which holds the target for a few seconds (for sub-bosses and robots).
TAP = 0.05  # seconds pressed, then the same released
# Many quick taps in a row throw the lasso, so the gun butt is 3 taps and then
# SHOOT held for a moment before the next 3.
MELEE_TAPS = 3
MELEE_HOLD = 0.35
LASSO_PAUSE = 0.2  # Y released first, so the taps are not plain shots
# Reach measured from the "gun raised" pose ($7E1104 = 0x0A) that appears when
# she is not shooting and an enemy comes closer than ~24 px.
MELEE_DX = 28  # the reach measured was ~24
MELEE_ABOVE = 90  # knife bandits are stored ~80 px above her base
MELEE_BELOW = 12
AIRBORNE_Y = 175  # her base is ~182 on the floor; no gun butt mid-jump
LASSO_TAPS = 6
LASSO_AFTER = 4.0  # seconds on a target that keeps giving points but lives
LASSO_COOLDOWN = 10.0
MELEE_GIVE_UP = 2.0  # seconds tapping without points, then shoot normally
MELEE_IGNORE_FOR = 3.0

# Cooperation (pixels). Target costs are added to the crosshair distance.
THREAT_DX = 40  # an enemy this close to Clint's column threatens him
THREAT_BONUS = 120
BULLET_BONUS = 160  # shooting down a slow bullet comes first (player advice)
CLAIMED_DX, CLAIMED_ABOVE, CLAIMED_BELOW = 24, 80, 16  # Clint's crosshair on it
CLAIMED_PENALTY = 120
MIN_SPACING = 56  # between Annie and Clint
MAX_SPACING = 140
REPOSITION_EVERY = 3.0  # seconds between steps taken during combat
REPOSITION_FOR = 0.35
STUCK_AFTER = 0.5  # seconds walking without moving: screen edge


@dataclass(frozen=True)
class Tuning:
    """What the user can adjust."""

    cooperation: float = 1.0  # scales threat/claim priorities (0 = lone wolf)
    max_spacing: int = MAX_SPACING
    reaction: float = 0.0  # seconds before aiming at a newly chosen target


COOPERATION_TUNING = {"baixa": (0.0, 220), "normal": (1.0, MAX_SPACING), "alta": (1.5, 100)}
REACTION_SECONDS = {"facil": 0.45, "normal": 0.2, "maxima": 0.0}


def tuning_from(cooperation: str, difficulty: str) -> Tuning:
    scale, spacing = COOPERATION_TUNING[cooperation]
    return Tuning(scale, spacing, REACTION_SECONDS[difficulty])


class CombatAgent:
    def __init__(self, tuning: Tuning = Tuning()) -> None:
        self.tuning = tuning
        self.target: Enemy | None = None
        self.dodger = Dodger()
        self._taps_start = float("-inf")
        self._taps_end = float("-inf")
        self._last_lasso = float("-inf")
        self._target_since = 0.0
        self._target_score = 0
        self.melees = 0
        self._melee_slot: int | None = None
        self._melee_start = 0.0
        self._melee_score = 0
        self._melee_ignored: dict[int, float] = {}
        self.lassos = 0
        self._lassoed: dict[int, float] = {}
        self._score = 0
        self._height = 0  # index in the aim heights; kept while it earns points
        self._reached_at = float("-inf")  # last time the crosshair got there
        self._on_target_since: float | None = None
        self._ignored: dict[int, float] = {}
        self._last_target_time = float("-inf")
        self._last_step = float("-inf")  # start of the last combat step
        self._walk_side = 0
        self._walk_x: int | None = None
        self._walk_since = 0.0
        self._retreat_side = 0
        self._retreat_x = 0
        self._retreat_since = 0.0
        self._mash = False
        self._homing = False
        self._corner_side = 0
        self._corner_x: int | None = None
        self._corner_at = 0
        self._corner_since = 0.0
        self._bomb_start = float("-inf")
        self._bombs_before: int | None = None
        self._landed: dict[int, float] = {}
        self._kick_start: float | None = None
        self._picked_at = float("-inf")
        self._aimed_at: float | None = None

    def decide(self, state: GameState, now: float) -> set[Action]:
        if not state.is_valid:
            self.target = None
            return set()
        if state.annie_tied:  # she cannot act; mashing JUMP breaks free sooner
            self._mash = not self._mash
            return {Action.JUMP} if self._mash else set()
        self._mash = False
        if state.vulcan:
            return self._vulcan_fire(state, now)
        if self._spend_bomb(state, now):
            return {Action.BOMB}
        escape = self.dodger.decide(state, now)
        if escape is not None:
            return escape
        self._watch_dynamite(state, now)
        retreat = self._retreat(state, now)
        if retreat is None and self.dodger.bombs_falling:
            retreat = self.dodger.open_side(state)  # no room in a corner
        if retreat is None:
            retreat = self._go_home(state) or self._go_to_corner(state, now)
        if retreat is not None:
            return {retreat}  # walking needs SHOOT released
        throw = self._throw(state, now)
        if throw is not None:
            return throw
        kick = self._kick_back(state, now)
        if kick is not None:
            return kick
        if now < self._taps_end:
            return self._tap_buttons(now)
        if self._melee(state, now):
            return gun_butt(now - self._melee_start)
        self.target = self._select_target(state, now)
        # Following Clint would walk under a shooter or out of the safe spot.
        shooters = any(e.reach or e.corner for e in state.enemies) or flying_threat(state)
        stay = state.bonus or state.home is not None or shooters
        walk = None if stay else self._walk_direction(state, now)
        if walk and self._far_from_clint(state):
            return {walk}  # dodges pushed her away (often into a corner): go back
        if self.target:
            self._last_target_time = now
            if walk and self._stepping(now):
                return {walk}
            if now - self._target_since < self.tuning.reaction:
                return {Action.SHOOT}  # still "noticing" the new target
            # The throw roots her for ~0.9 s; a claw lands in a third of that.
            throwing = not (state.bonus or state.claws) and self._lasso_ready(now)
            point = self._aim_point(self.target, now)
            if throwing and not self.target.is_boss:
                height = self.target.lasso_height
                if height is None:
                    height = LASSO_HEIGHT
                point = Position(
                    self.target.position.x,
                    max(self.target.position.y + height, 0),
                )
            directions = aim(state.annie.crosshair, point)
            if not directions and throwing:
                self._last_lasso = now
                self._lassoed[self.target.slot] = now
                self.lassos += 1
                return self._start_taps(now, LASSO_TAPS, pause=LASSO_PAUSE)
            return {Action.SHOOT} | directions
        if now - self._last_target_time < SHOOT_HOLD:
            return {Action.SHOOT}
        return {walk} if walk else set()

    def _vulcan_fire(self, state: GameState, now: float) -> set[Action]:
        """Invulnerable with the V gun: never let go of the trigger."""
        self.dodger.incoming = []
        self.target = self._select_target(state, now)
        if self.target is None:
            return {Action.SHOOT}
        point = self._aim_point(self.target, now)
        return {Action.SHOOT} | aim(state.annie.crosshair, point)

    def _throw(self, state: GameState, now: float) -> set[Action] | None:
        """Buttons while a stick of dynamite is in her hand."""
        if state.picking_up:
            self._picked_at = now
            self._aimed_at = None
            return set()  # released, ready to press again
        if state.throwing or now - self._picked_at > HOLDING_FOR:
            self._picked_at = float("-inf")
            return None
        self.target = self._select_target(state, now)
        point = self.target and self._aim_point(self.target, now)
        if self._aimed_at is None:
            moves = aim(state.annie.crosshair, point) if point else set()
            if moves and now - self._picked_at < AIM_STICK_FOR:
                return {Action.SHOOT} | moves
            self._aimed_at = now
        phase = (now - self._aimed_at) % (THROW_RELEASE + THROW_PRESS)
        return set() if phase < THROW_RELEASE else {Action.SHOOT}

    def _spend_bomb(self, state: GameState, now: float) -> bool:
        """Whether to hold BOMB: two towers, or a crowd with a full stock."""
        if now - self._bomb_start < BOMB_PRESS:
            return True
        towers = sum(e.bomb_pair for e in state.enemies)
        spent = state.annie.bombs != self._bombs_before
        wait = BOMB_AGAIN if spent else BOMB_RETRY
        x = state.annie.body.x
        crowded = (
            not state.bonus
            and (state.annie.bombs or 0) >= FULL_BOMBS
            and sum(abs(e.position.x - x) < ON_SCREEN_DX for e in state.enemies) >= CROWD
        )
        worth_it = towers >= 2 or crowded
        if not worth_it or not state.annie.bombs or now - self._bomb_start < wait:
            return False
        self._bomb_start, self._bombs_before = now, state.annie.bombs
        return True

    def _watch_dynamite(self, state: GameState, now: float) -> None:
        """Remember when each stick landed."""
        floor = state.annie.body.y - DYNAMITE_ON_FLOOR
        self._landed = {
            d.slot: self._landed.get(d.slot, now)
            for d in state.dynamite
            if d.position.y >= floor
        }

    def _kick_back(self, state: GameState, now: float) -> set[Action] | None:
        """Walk to a freshly landed stick and tap SHOOT to throw it back."""
        x = state.annie.body.x
        near = [
            d.position.x
            for d in state.dynamite
            if now - self._landed.get(d.slot, float("-inf")) < DYNAMITE_FRESH
            and abs(d.position.x - x) <= DYNAMITE_RANGE
        ]
        if not near:
            return None
        stick = min(near, key=lambda at: abs(at - x))
        if abs(stick - x) > DYNAMITE_TOUCH:
            self._kick_start = None
            return {Action.RIGHT if stick > x else Action.LEFT}
        if self._kick_start is None:
            self._kick_start = now
        elapsed = (now - self._kick_start) % PICK_UP_AGAIN
        pressed = any(start <= elapsed < end for start, end in PICK_UP)
        return {Action.SHOOT} if pressed else set()

    def _go_home(self, state: GameState) -> Action | None:
        if state.home is None:
            return None
        gap = state.home - state.annie.body.x
        self._homing = abs(gap) > (HOME_NEAR if self._homing else HOME_FAR)
        if not self._homing:
            return None
        return Action.RIGHT if gap > 0 else Action.LEFT

    def _go_to_corner(self, state: GameState, now: float) -> Action | None:
        """Walk away from the robots until the screen edge stops her.

        The camera position is unknown, so the corner is wherever she can
        no longer advance."""
        robots = [e.position.x for e in state.enemies if e.corner]
        if not robots:
            self._corner_side = 0
            return None
        x = state.annie.body.x
        crowded = self._corner_x is not None and any(
            abs(at - x) < CORNER_CLEAR for at in robots
        )
        if not self._corner_side or crowded:
            away = 1 if x >= sum(robots) / len(robots) else -1
            self._corner_side = -self._corner_side if crowded else away
            self._corner_x = None
            self._corner_at, self._corner_since = x, now
        if self._corner_x is not None:
            if abs(x - self._corner_x) <= CORNER_LEFT:
                return None
            self._corner_x = None  # a dodge took her out of it
            self._corner_at, self._corner_since = x, now
        if x != self._corner_at:
            self._corner_at, self._corner_since = x, now
        elif now - self._corner_since > STUCK_AFTER:
            self._corner_x = x
            return None
        return Action.RIGHT if self._corner_side > 0 else Action.LEFT

    def _retreat(self, state: GameState, now: float) -> Action | None:
        """Step away from a red robot or a resting flame, crossing if cornered."""
        annie = state.annie.body
        dangers = [(e.position.x, e.reach) for e in state.enemies]
        dangers += [
            (c.position.x, CLAW_CLEAR)
            for c in state.claws
            # With a safe corner to hold, only a diving claw moves her.
            if annie.y - c.position.y >= CLAW_RAISED and state.home is None
        ]
        dangers += [
            (d.position.x, DYNAMITE_BLAST)
            for d in state.dynamite
            if now - self._landed.get(d.slot, now) >= DYNAMITE_FRESH
        ]
        if self.dodger.flame_still:
            dangers += [(p.x, FLAME_CLEAR) for p in state.flames]
        near = [x for x, reach in dangers if abs(x - annie.x) < reach]
        if not near:
            self._retreat_side = 0
            return None
        if not self._retreat_side:
            danger = min(near, key=lambda x: abs(x - annie.x))
            self._retreat_side = 1 if annie.x >= danger else -1
            self._retreat_x, self._retreat_since = annie.x, now
        elif annie.x != self._retreat_x:
            self._retreat_x, self._retreat_since = annie.x, now
        elif now - self._retreat_since > STUCK_AFTER:
            self._retreat_side = -self._retreat_side
            self._retreat_since = now
        return Action.RIGHT if self._retreat_side > 0 else Action.LEFT

    def _start_taps(self, now: float, taps: int, pause: float) -> set[Action]:
        self._taps_start = now + pause
        self._taps_end = now + pause + 2 * TAP * taps
        return self._tap_buttons(now)

    def _tap_buttons(self, now: float) -> set[Action]:
        """Optionally release SHOOT, then tap it; no directions (they walk)."""
        elapsed = now - self._taps_start
        pressed = elapsed >= 0 and int(elapsed / TAP) % 2 == 0
        return {Action.SHOOT} if pressed else set()

    def _lasso_ready(self, now: float) -> bool:
        if self.target is None or self.target.is_item or self.target.no_lasso:
            return False
        if self.target.is_head:  # only the weak points the player said to tie
            if self.target.lasso_height is None:
                return False
            return now - self._last_lasso >= ROBOT_LASSO_COOLDOWN
        if self.target.lasso_only:
            return self._due(self.target, now)
        if self.target.is_robot:  # as soon as the crosshair is on it
            return now - self._last_lasso >= ROBOT_LASSO_COOLDOWN
        if now - self._last_lasso < LASSO_COOLDOWN:
            return False
        if self.target.is_bullet:
            return False
        # Robots and bosses: still alive after a while, and really being hit.
        return now - self._target_since >= LASSO_AFTER and (
            self._score > self._target_score
        )

    def _melee(self, state: GameState, now: float) -> bool:
        """Whether to keep tapping SHOOT at an enemy that is close."""
        body = self._enemy_beside(state, now)
        if body is None or state.annie.body.y < AIRBORNE_Y:
            self._melee_slot = None
            return False
        score = state.annie.score or 0
        if body.slot != self._melee_slot:
            self._melee_slot, self._melee_start = body.slot, now
            self._melee_score, self.melees = score, self.melees + 1
        elif score > self._melee_score:
            self._melee_score, self._melee_start = score, now
        elif now - self._melee_start > MELEE_GIVE_UP:
            self._melee_ignored[body.slot] = now + MELEE_IGNORE_FOR
            return False
        return True

    def _enemy_beside(self, state: GameState, now: float) -> Projectile | None:
        """A body within reach. Knife bandits next to her have an inactive
        animation counter, so they are not in state.enemies (recorded)."""
        annie = state.annie.body
        for body in state.bodies:
            reach_x, reach_up = body.reach or (MELEE_DX, MELEE_ABOVE)
            if (
                body.can_strike
                and self._melee_ignored.get(body.slot, 0) <= now
                and abs(body.position.x - annie.x) <= reach_x
                and -MELEE_BELOW <= annie.y - body.position.y <= reach_up
            ):
                return body
        return None

    def _due(self, enemy: Enemy, now: float) -> bool:
        """Whether a lasso-only enemy has slipped out of its last lasso."""
        last = self._lassoed.get(enemy.slot, float("-inf"))
        return now - last >= ROBOT_LASSO_COOLDOWN

    def _select_target(self, state: GameState, now: float) -> Enemy | None:
        bullets = [
            Enemy(b.slot, b.position, is_bullet=True) for b in self.dodger.incoming
        ]
        items = [Enemy(i.slot, i.position, is_item=True) for i in state.items]
        on_screen = {
            enemy.slot: enemy
            for enemy in (*state.enemies, *bullets, *items)
            if abs(enemy.position.x - state.annie.body.x) < MAX_TARGET_DX
        }
        # Given-up targets are only a last resort: a boss can be invulnerable
        # for a while, and standing idle is worse than trying again.
        candidates = {
            slot: enemy
            for slot, enemy in on_screen.items()
            if self._ignored.get(slot, 0) <= now
        } or on_screen
        if not state.vulcan:
            due = {
                s: e for s, e in candidates.items() if e.lasso_only and self._due(e, now)
            }
            rest = {s: e for s, e in candidates.items() if not e.lasso_only}
            candidates = due or rest or candidates
        previous = self.target
        current = candidates.get(previous.slot) if previous else None
        bosses = {s: e for s, e in candidates.items() if e.is_boss or e.is_subboss}
        # Money bags and flying weapons vanish quickly: take them first when
        # nothing is urgent, even in a boss fight.
        urgent = {s: e for s, e in bosses.items() if e.urgent}
        if urgent:
            bosses = urgent
            current = current if current and current.urgent else None
        collect = any(e.is_item for e in candidates.values()) and not any(
            (e.urgent and not e.is_head) or e.is_bullet  # the turret can wait
            or (e.slot not in bosses and threatens(e, state.clint.body))
            for e in candidates.values()
        )
        if collect:
            candidates = {s: e for s, e in candidates.items() if e.is_item}
            current = current if current and current.is_item else None
        elif bosses:  # minions and orbs keep coming; the boss ends the fight
            candidates = bosses
            current = (
                current if current and (current.is_boss or current.is_subboss) else None
            )
        elif current and not current.is_bullet and any(
            e.is_bullet for e in candidates.values()
        ):
            current = None  # shoot the bullet down first
        elif current and not threatens(current, state.clint.body):
            if any(threatens(e, state.clint.body) for e in candidates.values()):
                current = None  # go help Clint
        if current is None:
            self._target_since = now
            self._target_score = state.annie.score or 0
            self._on_target_since = None
            self._height = 0
            self._score = state.annie.score or 0
            return min(
                candidates.values(),
                key=lambda e: cost(e, state, self.tuning.cooperation),
                default=None,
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
                self._on_target_since = self._reached_at = now
            elif (
                not (current.is_boss or current.is_subboss)
                and now - max(self._target_since, self._reached_at) > UNREACHABLE_AFTER
            ):
                self._ignored[current.slot] = now + IGNORE_FOR
                self.target = None
                return self._select_target(state, now)
        elif not (current.is_subboss or current.is_head) and now - self._on_target_since > GIVE_UP_AFTER:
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
        if target.is_bullet:
            return target.position
        tough = now - self._target_since >= LASSO_AFTER
        heights = BOSS_AIM_HEIGHTS if target.is_boss else AIM_HEIGHTS
        if target.is_head:
            heights = target.heights or (0,)
        elif target.is_item:
            heights = ITEM_HEIGHTS
        elif target.heights:
            heights = target.heights
        elif target.is_robot:
            heights = TURRET_HEIGHTS
        elif tough and not target.is_boss:
            heights = ROBOT_HEIGHTS
        offset = heights[(self._height + tried) % len(heights)]
        x = target.position.x
        if target.sweep:  # several weak spots side by side
            x += target.sweep[int(now / TRY_HEIGHT_FOR) % len(target.sweep)]
        return Position(x, max(target.position.y + offset, 0))

    def _walk_direction(self, state: GameState, now: float) -> Action | None:
        """Where to step to keep a comfortable distance from Clint, if needed."""
        annie, clint = state.annie.body, state.clint.body
        if clint is None or MIN_SPACING <= abs(annie.x - clint.x) <= self.tuning.max_spacing:
            self._walk_side = 0
            return None
        if abs(annie.x - clint.x) > self.tuning.max_spacing:  # follow him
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

    def _far_from_clint(self, state: GameState) -> bool:
        clint = state.clint.body
        return (
            clint is not None
            and abs(state.annie.body.x - clint.x) > self.tuning.max_spacing
        )

    def _stepping(self, now: float) -> bool:
        """During combat, walk only in short, spaced steps."""
        if now - self._last_step >= REPOSITION_EVERY:
            self._last_step = now
        return now - self._last_step < REPOSITION_FOR


def gun_butt(elapsed: float) -> set[Action]:
    """A few SHOOT taps, then hold: many taps in a row throw the lasso."""
    phase = elapsed % (2 * TAP * MELEE_TAPS + MELEE_HOLD)
    released = phase < 2 * TAP * MELEE_TAPS and int(phase / TAP) % 2 == 0
    return set() if released else {Action.SHOOT}


def threatens(enemy: Enemy, clint: Position | None) -> bool:
    if clint is None or enemy.is_item:
        return False
    return abs(enemy.position.x - clint.x) < THREAT_DX


def claimed(enemy: Enemy, crosshair: Position | None) -> bool:
    """Whether Clint's crosshair is already on this enemy."""
    if crosshair is None:
        return False
    above = enemy.position.y - crosshair.y
    return (
        abs(enemy.position.x - crosshair.x) <= CLAIMED_DX
        and -CLAIMED_BELOW <= above <= CLAIMED_ABOVE
    )


def cost(enemy: Enemy, state: GameState, cooperation: float = 1.0) -> float:
    value = distance(state.annie.crosshair, enemy.position)
    if threatens(enemy, state.clint.body):
        value -= THREAT_BONUS * cooperation
    if claimed(enemy, state.clint.crosshair):
        value += CLAIMED_PENALTY * cooperation
    if enemy.is_bullet:
        value -= BULLET_BONUS
    if enemy.is_robot:
        value -= ROBOT_BONUS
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
