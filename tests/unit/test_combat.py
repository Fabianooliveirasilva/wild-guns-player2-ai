from agents.annie.combat import GIVE_UP_AFTER, SHOOT_HOLD, TRY_HEIGHT_FOR, CombatAgent
from controllers.input_mapping.snes import Action
from core.game_state.state import Enemy, GameState, PlayerState, Position


def state(enemies=(), crosshair=(100, 100), annie_x=200, clint_x=60, score=0):
    return GameState(
        clint=PlayerState(body=Position(clint_x, 180)),
        annie=PlayerState(
            body=Position(annie_x, 180), crosshair=Position(*crosshair), score=score
        ),
        enemies=tuple(Enemy(slot, Position(x, y)) for slot, x, y in enemies),
    )


def test_unknown_state_releases_everything():
    assert CombatAgent().decide(GameState(), 0) == set()


def test_shoots_and_moves_crosshair_to_nearest_enemy():
    agent = CombatAgent()
    actions = agent.decide(state([(10, 250, 40), (11, 130, 101)]), 0)
    assert actions == {Action.SHOOT, Action.RIGHT}
    assert agent.target.slot == 11


def test_keeps_target_even_if_another_gets_closer():
    agent = CombatAgent()
    agent.decide(state([(10, 150, 100)]), 0)
    agent.decide(state([(10, 150, 100), (11, 101, 100)]), 0.1)
    assert agent.target.slot == 10


def test_ignores_enemy_off_screen():
    agent = CombatAgent()
    agent.decide(state([(10, 900, 100)]), 0)
    assert agent.target is None


def test_switches_from_target_that_earns_nothing():
    agent = CombatAgent()
    frame = state([(10, 100, 100), (11, 200, 100)])
    agent.decide(frame, 0)
    agent.decide(frame, 0.1)
    agent.decide(frame, 0.2 + GIVE_UP_AFTER)
    assert agent.target.slot == 11


def test_keeps_the_only_target_instead_of_standing_idle():
    agent = CombatAgent()
    frame = state([(10, 100, 100)])
    agent.decide(frame, 0)
    agent.decide(frame, 0.1)
    agent.decide(frame, 0.2 + GIVE_UP_AFTER)
    assert agent.target.slot == 10


def test_points_reset_the_give_up_timer():
    agent = CombatAgent()
    agent.decide(state([(10, 100, 100)]), 0)
    agent.decide(state([(10, 100, 100)]), 0.1)
    agent.decide(state([(10, 100, 100)], score=100), 0.2 + GIVE_UP_AFTER)
    assert agent.target.slot == 10


def test_aims_higher_when_shots_do_no_damage():
    agent = CombatAgent()
    frame = state([(10, 100, 100)])
    agent.decide(frame, 0)
    agent.decide(frame, 0.1)
    assert agent.decide(frame, 0.2 + TRY_HEIGHT_FOR) == {Action.SHOOT, Action.UP}


def test_keeps_shooting_briefly_to_avoid_throwing_the_lasso():
    agent = CombatAgent()
    agent.decide(state([(10, 100, 100)]), 0)
    assert agent.decide(state(), SHOOT_HOLD / 2) == {Action.SHOOT}
    assert Action.SHOOT not in agent.decide(state(), SHOOT_HOLD * 2)


def test_steps_away_from_clint_and_turns_at_the_edge():
    agent = CombatAgent()
    crowded = state(annie_x=240, clint_x=230)
    assert agent.decide(crowded, 0) == {Action.RIGHT}
    assert agent.decide(crowded, 1.0) == {Action.LEFT}


def test_stands_still_with_room_and_no_enemies():
    assert CombatAgent().decide(state(), 10) == set()
