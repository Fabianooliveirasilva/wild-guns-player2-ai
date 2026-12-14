from agents.annie.dodge import BOMB_THREATS, JUMP_FOR, WALK_FOR, Dodger
from controllers.input_mapping.snes import Action
from core.game_state.state import GameState, PlayerState, Position, Projectile

ANNIE = Position(200, 180)


def state(*bullets, bombs=3, annie=ANNIE, hazards=()):
    return GameState(
        annie=PlayerState(body=annie, crosshair=Position(100, 80), bombs=bombs),
        projectiles=tuple(Projectile(slot, Position(x, y)) for slot, x, y in bullets),
        hazards=hazards,
    )


def fly(dodger, *paths, bombs=3, start=0.0):
    """Feed bullets moving at 60 px/s down until the dodger reacts."""
    for step, y in enumerate(range(100, 130, 2)):
        now = start + step / 30
        bullets = [(slot, x, y) for slot, x in paths]
        result = dodger.decide(state(*bullets, bombs=bombs), now)
        if result:
            return result, now
    return None, None


def test_dodges_away_from_a_bullet_aimed_at_her():
    dodger = Dodger()
    actions, start = fly(dodger, (32, 205))
    assert actions == {Action.LEFT}  # direction first
    assert dodger.decide(state(), start + 0.05) == {Action.JUMP, Action.LEFT}


def test_ignores_bullet_that_will_miss():
    assert fly(Dodger(), (32, 260))[0] is None


def test_ignores_static_effects():
    dodger = Dodger()
    for step in range(30):
        assert dodger.decide(state((30, 200, 130)), step / 60) is None


def test_bullet_dodge_ends_by_itself():
    dodger = Dodger()
    _, start = fly(dodger, (32, 195))

    def moving(t):
        return state(annie=Position(ANNIE.x + int((t - start) * 120), ANNIE.y))

    assert dodger.decide(moving(start + 0.2), start + 0.2) == {Action.RIGHT}
    assert dodger.decide(moving(start + JUMP_FOR + 0.01), start + JUMP_FOR + 0.01) is None
    assert dodger.escapes == 1


def test_walks_away_from_an_enemy_falling_on_her():
    # Recorded drop: about 5 px per frame down, drifting sideways; this one
    # lands just right of Annie, so she walks left.
    dodger = Dodger()
    for frame in range(30):
        x, y = 235 - frame, 17 + 5 * frame
        frame_state = GameState(
            annie=PlayerState(body=ANNIE, crosshair=Position(100, 80)),
            bodies=(Projectile(29, Position(x, y)),),
        )
        actions = dodger.decide(frame_state, frame / 60)
        if actions:
            assert actions == {Action.LEFT}
            assert y < ANNIE.y - 60  # still in the air when she starts
            return
    raise AssertionError("no escape")


def test_ignores_enemy_walking_on_the_floor():
    dodger = Dodger()
    for frame in range(30):
        frame_state = GameState(
            annie=PlayerState(body=ANNIE, crosshair=Position(100, 80)),
            bodies=(Projectile(29, Position(260 - 3 * frame, 180)),),
        )
        assert dodger.decide(frame_state, frame / 60) is None


def test_cornered_under_a_falling_enemy_walks_instead_of_jumping():
    dodger = Dodger()
    dodger._walls[Action.LEFT] = ANNIE.x  # left screen edge
    for frame in range(30):
        frame_state = GameState(
            annie=PlayerState(body=ANNIE, crosshair=Position(100, 80)),
            bodies=(Projectile(30, Position(210, 15 + 5 * frame)),),
        )
        actions = dodger.decide(frame_state, frame / 60)
        if actions:
            assert actions == {Action.RIGHT}
            return
    raise AssertionError("no escape")


def test_dodges_a_bomb_at_her_feet_with_direction_and_jump():
    dodger = Dodger()
    frame = state(hazards=(Position(180, 178),))

    def moving(t):  # she travels while dodging
        return state(annie=Position(ANNIE.x + int(t * 120), ANNIE.y))

    pattern = [dodger.decide(frame if t == 0 else moving(t), t) for t in (0, 0.05, 0.16, 0.5)]
    jump, run = {Action.JUMP, Action.RIGHT}, {Action.RIGHT}
    assert pattern == [run, jump, run, run]
    assert dodger.decide(moving(JUMP_FOR + 0.01), JUMP_FOR + 0.01) is None


def test_ignores_a_floor_explosive_far_away():
    assert Dodger().decide(state(hazards=(Position(100, 178),)), 0) is None


def test_learns_a_wall_and_jumps_the_other_way():
    dodger = Dodger()
    fly(dodger, (32, 195))  # dodges RIGHT but never moves: a wall
    for step in range(20):
        dodger.decide(state(), 0.5 + step / 60)
    actions, _ = fly(dodger, (33, 195), start=2.0)
    assert actions == {Action.LEFT}  # the other way


def test_uses_a_bomb_only_against_several_bullets():
    paths = [(32 + i, 200 + i) for i in range(BOMB_THREATS)]
    assert fly(Dodger(), *paths)[0] == {Action.BOMB}
    assert Action.BOMB not in fly(Dodger(), *paths, bombs=0)[0]


def test_cornered_waits_for_the_bomb_and_picks_it_up():
    dodger = Dodger()
    dodger._walls[Action.RIGHT] = ANNIE.x  # right screen edge
    rolling = state(hazards=(Position(170, 178),))
    assert dodger.decide(rolling, 0) == set()  # waits
    at_feet = state(hazards=(Position(195, 178),))
    taps = [dodger.decide(at_feet, t) for t in (0.5, 0.57, 0.62, 0.67)]
    assert taps == [{Action.SHOOT}, set(), {Action.SHOOT}, set()]
    assert dodger.pickups == 1


def test_learns_the_wall_while_jumping():
    dodger = Dodger()
    dodger.decide(state(hazards=(Position(180, 178),)), 0)  # dodge right
    for step in range(20):  # she does not move: wall on the right
        dodger.decide(state(), 0.02 + step / 60)
    assert dodger._walls.get(Action.RIGHT) == ANNIE.x


def test_dodges_a_fast_shot_coming_from_the_side():
    dodger = Dodger()
    for frame in range(20):
        x = 60 + 6 * frame  # 360 px/s towards her, at chest height
        frame_state = GameState(
            annie=PlayerState(body=ANNIE, crosshair=Position(100, 80)),
            fast_shots=(Projectile(50, Position(x, 140)),),
        )
        actions = dodger.decide(frame_state, frame / 60)
        if actions:
            assert actions == {Action.RIGHT}  # away from it
            assert x < ANNIE.x - 20
            return
    raise AssertionError("no escape")


def test_escapes_an_enemy_jumping_at_her_from_mid_height():
    dodger = Dodger()
    for frame in range(30):
        x, y = 150 + 2 * frame, 140 + frame  # jumps in from the left
        frame_state = GameState(
            annie=PlayerState(body=ANNIE, crosshair=Position(100, 80)),
            bodies=(Projectile(12, Position(x, y)),),
        )
        if dodger.decide(frame_state, frame / 60):
            assert x < ANNIE.x - 10
            return
    raise AssertionError("no escape")
