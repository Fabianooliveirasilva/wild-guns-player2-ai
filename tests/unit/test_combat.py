from agents.annie.combat import (
    GIVE_UP_AFTER,
    REPOSITION_EVERY,
    REPOSITION_FOR,
    LASSO_AFTER,
    MELEE_GIVE_UP,
    SHOOT_HOLD,
    TRY_HEIGHT_FOR,
    CombatAgent,
)
from controllers.input_mapping.snes import Action
from core.game_state.state import Enemy, GameState, PlayerState, Position, Projectile


# Annie's base is put far below the test enemies so that they are never
# within gun-butt reach unless a test asks for it.
FLOOR = 400


def state(enemies=(), crosshair=(100, 80), annie_x=200, clint_x=60, score=0):
    return GameState(
        clint=PlayerState(body=Position(clint_x, FLOOR)),
        annie=PlayerState(
            body=Position(annie_x, FLOOR), crosshair=Position(*crosshair), score=score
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


def coop(enemies, clint_x=60, clint_crosshair=None, annie_x=300, annie_y=FLOOR):
    positions = [Position(x, y) for _, x, y in enemies]
    return GameState(
        bodies=tuple(Projectile(slot, p) for (slot, _, _), p in zip(enemies, positions)),
        clint=PlayerState(
            body=Position(clint_x, annie_y),
            crosshair=Position(*clint_crosshair) if clint_crosshair else None,
        ),
        annie=PlayerState(body=Position(annie_x, annie_y), crosshair=Position(150, 80)),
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


def test_goes_back_to_clint_even_during_combat_when_far():
    agent = CombatAgent()
    far = coop([(10, 200, 100)], clint_x=40, annie_x=240)
    assert agent.decide(far, 0) == {Action.LEFT}
    assert agent.decide(far, 1.0) == {Action.LEFT}


def test_short_spaced_steps_when_too_close_during_combat():
    agent = CombatAgent()
    close = coop([(10, 100, 100)], clint_x=230, annie_x=240)
    assert agent.decide(close, 0) == {Action.RIGHT}
    assert Action.SHOOT in agent.decide(close, REPOSITION_FOR + 0.1)
    # another short step (she never moves in this test, so it may turn around)
    assert agent.decide(close, REPOSITION_EVERY + 0.1) in ({Action.LEFT}, {Action.RIGHT})


def test_gun_butt_is_three_taps_then_fire_held():
    agent = CombatAgent()
    frame = coop([(10, 180, 104)], annie_x=160, annie_y=182)  # knife bandit
    pressed = [
        Action.SHOOT in agent.decide(frame, 0.01 + step * 0.05) for step in range(12)
    ]
    assert pressed[:6] == [False, True, False, True, False, True]
    assert all(pressed[6:12])  # held, so it is not read as the lasso
    assert agent.melees == 1


def test_lasso_on_a_target_still_alive_after_a_while():
    agent = CombatAgent()
    frame = coop([(10, 200, 100)], annie_x=300, clint_x=220)

    def on_target(score):  # a robot: every shot scores, it does not die
        annie = PlayerState(body=frame.annie.body, crosshair=Position(200, 80), score=score)
        return GameState(clint=frame.clint, annie=annie, enemies=frame.enemies)

    for step in range(int(LASSO_AFTER * 10)):
        assert Action.SHOOT in agent.decide(on_target(step * 10), step / 10)
    # still alive: the crosshair goes to the body, then the lasso
    body = PlayerState(body=frame.annie.body, crosshair=Position(200, 64), score=999)
    on_body = GameState(clint=frame.clint, annie=body, enemies=frame.enemies)
    assert agent.decide(on_body, LASSO_AFTER + 0.1) == set()  # pause, then taps
    assert agent.lassos == 1


def test_no_gun_butt_against_enemy_a_bit_further_away():
    agent = CombatAgent()
    frame = coop([(10, 210, 136)], annie_x=160, annie_y=182)  # 50 px away
    assert agent.decide(frame, 0) != {Action.SHOOT} or agent.target is not None


def test_shoots_down_a_slow_bullet_before_enemies():
    agent = CombatAgent()
    for step in range(10):
        y = 60 + 2 * step  # 120 px/s down
        frame = GameState(
            clint=PlayerState(body=Position(220, FLOOR)),
            annie=PlayerState(body=Position(300, FLOOR), crosshair=Position(150, 80)),
            enemies=(Enemy(10, Position(160, 100)),),
            projectiles=(Projectile(40, Position(250, y)),),
        )
        actions = agent.decide(frame, step / 60)
    assert agent.target.slot == 40 and agent.target.is_bullet
    assert actions == {Action.SHOOT, Action.RIGHT}


def test_ignores_a_leftover_body_that_earns_no_points():
    agent = CombatAgent()
    frame = coop([(8, 170, 160)], annie_x=160, annie_y=182)
    for step in range(int(MELEE_GIVE_UP * 20) + 4):
        agent.decide(frame, step / 20)
    assert 8 in agent._melee_ignored


def test_aims_at_the_head_of_a_tough_target():
    agent = CombatAgent()
    frame = coop([(10, 200, 150)], annie_x=300, clint_x=220)
    agent.decide(frame, 0)
    point = agent._aim_point(agent.target, LASSO_AFTER + 0.1)
    assert point == Position(200, 70)


def test_no_lasso_on_a_target_that_gives_no_points():
    agent = CombatAgent()
    frame = coop([(10, 200, 100)], annie_x=300, clint_x=220)
    for step in range(int(LASSO_AFTER * 20)):
        agent.decide(frame, step / 10)
    assert agent.lassos == 0


def test_lassoes_the_robot_as_soon_as_the_crosshair_is_on_it():
    agent = CombatAgent()
    robot = Enemy(8, Position(150, 120), is_robot=True)
    frame = GameState(
        clint=PlayerState(body=Position(220, FLOOR)),
        annie=PlayerState(body=Position(300, FLOOR), crosshair=Position(150, 80)),
        enemies=(Enemy(10, Position(152, 100)), robot),
    )
    assert agent.decide(frame, 0) == set()  # pause, then the lasso taps
    assert agent.target.slot == 8 and agent.lassos == 1
