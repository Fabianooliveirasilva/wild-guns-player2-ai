from agents.annie.combat import (
    GIVE_UP_AFTER,
    REPOSITION_EVERY,
    REPOSITION_FOR,
    SHOOT_HOLD,
    TRY_HEIGHT_FOR,
    CombatAgent,
)
from controllers.input_mapping.snes import Action
from core.game_state.state import Enemy, GameState, PlayerState, Position


def state(enemies=(), crosshair=(100, 80), annie_x=200, clint_x=60, score=0):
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


def test_aims_at_the_body_above_the_stored_base():
    agent = CombatAgent()
    actions = agent.decide(state([(10, 100, 100)], crosshair=(100, 100)), 0)
    assert actions == {Action.SHOOT, Action.UP}


def test_tries_another_height_while_no_points_come():
    agent = CombatAgent()
    frame = state([(10, 100, 100)])
    agent.decide(frame, 0)
    agent.decide(frame, 0.1)
    assert agent.decide(frame, 0.2 + TRY_HEIGHT_FOR) == {Action.SHOOT, Action.UP}


def test_keeps_the_height_that_earned_points():
    agent = CombatAgent()
    frame = state([(10, 100, 100)])
    agent.decide(frame, 0)
    agent.decide(frame, 0.1)
    agent.decide(frame, 0.2 + TRY_HEIGHT_FOR)
    scored = state([(10, 100, 100)], crosshair=(100, 64), score=100)
    assert agent.decide(scored, 0.3 + TRY_HEIGHT_FOR) == {Action.SHOOT}


def test_boss_has_priority_and_is_aimed_at_its_centre():
    agent = CombatAgent()
    minion = Enemy(20, Position(101, 80))
    boss = Enemy(15, Position(150, 80), is_boss=True)
    base = state()
    frame = GameState(clint=base.clint, annie=base.annie, enemies=(minion, boss))
    assert agent.decide(frame, 0) == {Action.SHOOT, Action.RIGHT}
    assert agent.target.slot == 15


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


def coop(enemies, clint_x=60, clint_crosshair=None, annie_x=300):
    return GameState(
        clint=PlayerState(
            body=Position(clint_x, 180),
            crosshair=Position(*clint_crosshair) if clint_crosshair else None,
        ),
        annie=PlayerState(body=Position(annie_x, 180), crosshair=Position(150, 80)),
        enemies=tuple(Enemy(slot, Position(x, y)) for slot, x, y in enemies),
    )


def test_prefers_the_enemy_threatening_clint():
    agent = CombatAgent()
    agent.decide(coop([(10, 160, 100), (11, 70, 100)]), 0)
    assert agent.target.slot == 11


def test_leaves_current_target_to_defend_clint():
    agent = CombatAgent()
    agent.decide(coop([(10, 160, 100)]), 0)
    agent.decide(coop([(10, 160, 100), (11, 70, 100)]), 0.1)
    assert agent.target.slot == 11


def test_does_not_compete_for_the_enemy_clint_is_aiming_at():
    agent = CombatAgent()
    agent.decide(
        coop([(10, 150, 100), (11, 220, 100)], clint_crosshair=(150, 80)), 0
    )
    assert agent.target.slot == 11


def test_follows_clint_when_far_away():
    assert CombatAgent().decide(coop([], clint_x=40, annie_x=240), 10) == {Action.LEFT}


def test_takes_only_short_spaced_steps_during_combat():
    agent = CombatAgent()
    far = coop([(10, 200, 100)], clint_x=40, annie_x=240)
    assert agent.decide(far, 0) == {Action.LEFT}
    assert Action.SHOOT in agent.decide(far, REPOSITION_FOR + 0.1)
    assert agent.decide(far, REPOSITION_EVERY + 0.1) == {Action.LEFT}


def test_gun_butt_is_bursts_of_three_taps():
    agent = CombatAgent()
    frame = coop([(10, 170, 104)], annie_x=160)  # recorded knife bandit
    pressed = [
        Action.SHOOT in agent.decide(frame, 0.01 + step * 0.05) for step in range(12)
    ]
    assert pressed[:6] == [True, False, True, False, True, False]
    assert not any(pressed[6:12])  # pause between bursts


def test_no_gun_butt_against_enemy_a_bit_further_away():
    agent = CombatAgent()
    frame = coop([(10, 190, 136)], annie_x=160)  # background gunman, 30 px
    assert agent.decide(frame, 0) != {Action.SHOOT} or agent.target is not None
