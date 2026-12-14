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


def test_walks_away_from_a_bullet_aimed_at_her():
    assert fly(Dodger(), (32, 205))[0] == {Action.LEFT}


def test_ignores_bullet_that_will_miss():
    assert fly(Dodger(), (32, 260))[0] is None


def test_ignores_static_effects():
    dodger = Dodger()
    for step in range(30):
        assert dodger.decide(state((30, 200, 130)), step / 60) is None


def test_escape_walk_ends_by_itself():
    dodger = Dodger()
    _, start = fly(dodger, (32, 195))
    assert dodger.decide(state(), start + 0.05) == {Action.RIGHT}
    assert dodger.decide(state(), start + WALK_FOR + 0.01) is None
    assert dodger.escapes == 1


def test_jumps_over_a_floor_explosive():
    dodger = Dodger()
    frame = state(hazards=(Position(180, 178),))
    assert dodger.decide(frame, 0) == {Action.JUMP, Action.RIGHT}
    assert dodger.decide(state(), JUMP_FOR / 2) == {Action.RIGHT}


def test_ignores_a_floor_explosive_far_away():
    assert Dodger().decide(state(hazards=(Position(100, 178),)), 0) is None


def test_learns_a_wall_and_jumps_the_other_way():
    dodger = Dodger()
    fly(dodger, (32, 195))
    for step in range(20):
        dodger.decide(state(), 0.5 + step / 60)
    actions, _ = fly(dodger, (33, 195), start=2.0)
    assert actions == {Action.RIGHT}
    for step in range(12):
        dodger.decide(state((33, 195, 120)), 2.3 + step / 60)
    actions, _ = fly(dodger, (34, 195), start=4.0)
    assert actions == {Action.JUMP, Action.LEFT}


def test_uses_a_bomb_only_against_several_bullets():
    paths = [(32 + i, 200 + i) for i in range(BOMB_THREATS)]
    assert fly(Dodger(), *paths)[0] == {Action.BOMB}
    assert Action.BOMB not in fly(Dodger(), *paths, bombs=0)[0]
