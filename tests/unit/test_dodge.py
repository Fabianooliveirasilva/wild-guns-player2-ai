from agents.annie.dodge import BOMB_THREATS, ROLL_FOR, Dodger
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
    assert actions == {Action.SHOOT}  # fire first, or JUMP is a plain jump
    assert dodger.decide(state(), start + 0.04) == {Action.SHOOT, Action.LEFT}
    assert dodger.decide(state(), start + 0.08) == {
        Action.SHOOT, Action.LEFT, Action.JUMP,
    }


def test_ignores_bullet_that_will_miss():
    assert fly(Dodger(), (32, 260))[0] is None


def test_ignores_static_effects():
    dodger = Dodger()
    for step in range(30):
        assert dodger.decide(state((30, 200, 130)), step / 60) is None


def test_roll_ends_by_itself():
    dodger = Dodger()
    _, start = fly(dodger, (32, 195))

    def moving(t):
        return state(annie=Position(ANNIE.x + int((t - start) * 120), ANNIE.y))

    assert dodger.decide(moving(start + 0.2), start + 0.2) == {Action.SHOOT, Action.RIGHT}
    end = start + ROLL_FOR + 0.01
    assert dodger.decide(moving(end), end) is None
    assert dodger.escapes == 1


def test_rolls_away_from_a_bomb_at_her_feet():
    dodger = Dodger()
    frame = state(hazards=(Position(180, 178),))
    dodger.decide(frame, 0)
    assert dodger.decide(frame, 0.08) == {Action.SHOOT, Action.RIGHT, Action.JUMP}


def test_does_not_roll_because_an_enemy_walks_up_to_her():
    dodger = Dodger()
    for frame in range(30):
        x = 130 + 2 * frame  # knife bandit: hit it, do not roll
        frame_state = GameState(
            annie=state().annie, bodies=(Projectile(12, Position(x, 110)),)
        )
        assert dodger.decide(frame_state, frame / 60) is None


def test_rolls_only_from_a_burst_of_fast_shots():
    for count, expected in ((2, False), (3, True)):
        dodger = Dodger()
        rolled = False
        for frame in range(20):
            shots = tuple(
                Projectile(50 + i, Position(60 + 6 * frame - 8 * i, 130 + 6 * i))
                for i in range(count)
            )
            frame_state = GameState(annie=state().annie, fast_shots=shots)
            rolled = rolled or dodger.decide(frame_state, frame / 60) is not None
        assert rolled is expected, count


def test_ignores_a_body_standing_near_her():
    dodger = Dodger()
    for frame in range(30):
        frame_state = GameState(
            annie=state().annie, bodies=(Projectile(12, Position(180, 110)),)
        )
        assert dodger.decide(frame_state, frame / 60) is None


def test_ignores_a_floor_explosive_far_away():
    assert Dodger().decide(state(hazards=(Position(100, 178),)), 0) is None


def test_learns_a_wall_and_jumps_the_other_way():
    dodger = Dodger()
    fly(dodger, (32, 195))  # dodges RIGHT but never moves: a wall
    for step in range(20):
        dodger.decide(state(), 0.5 + step / 60)
    actions, again = fly(dodger, (33, 195), start=2.0)
    assert dodger.decide(state(), again + 0.04) == {Action.SHOOT, Action.LEFT}


def test_uses_a_bomb_only_against_several_bullets():
    paths = [(32 + i, 200 + i) for i in range(BOMB_THREATS)]
    assert fly(Dodger(), *paths)[0] == {Action.BOMB}
    assert Action.BOMB not in fly(Dodger(), *paths, bombs=0)[0]


def test_cornered_rolls_instead_of_waiting_for_a_bomb():
    dodger = Dodger()
    dodger._walls[Action.RIGHT] = ANNIE.x  # right screen edge
    near = state(hazards=(Position(170, 178),))
    assert dodger.decide(near, 0) == {Action.SHOOT}  # starts rolling at once


def test_cornered_picks_up_a_bomb_under_her_feet():
    dodger = Dodger()
    dodger._walls[Action.RIGHT] = ANNIE.x
    at_feet = state(hazards=(Position(195, 178),))
    taps = [dodger.decide(at_feet, t) for t in (0.0, 0.07, 0.12, 0.17)]
    assert taps == [{Action.SHOOT}, set(), {Action.SHOOT}, set()]
    assert dodger.pickups == 1


def test_learns_the_wall_while_rolling():
    dodger = Dodger()
    dodger.decide(state(hazards=(Position(180, 178),)), 0)  # dodge right
    for step in range(30):  # she does not move: wall on the right
        dodger.decide(state(), 0.02 + step / 60)
    assert dodger._walls.get(Action.RIGHT) == ANNIE.x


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
