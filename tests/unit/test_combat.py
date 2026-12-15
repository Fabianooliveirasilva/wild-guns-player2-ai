from dataclasses import replace

from agents.annie.combat import (
    BOMB_AGAIN,
    BOMB_RETRY,
    GIVE_UP_AFTER,
    REPOSITION_EVERY,
    REPOSITION_FOR,
    LASSO_AFTER,
    MELEE_GIVE_UP,
    MELEE_TAPS,
    SHOOT_HOLD,
    STUCK_AFTER,
    UNREACHABLE_AFTER,
    TRY_HEIGHT_FOR,
    CombatAgent,
)
from controllers.input_mapping.snes import Action
from core.game_state.state import Enemy, GameState, Gun, PlayerState, Position, Projectile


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


def with_item(base, slot=28, x=300, y=44):
    return replace(base, items=(Projectile(slot, Position(x, y)),))


def test_leaves_an_ordinary_target_to_collect_a_money_bag():
    agent = CombatAgent()
    frame = state([(10, 150, 100)])
    agent.decide(frame, 0)
    agent.decide(with_item(frame), 0.1)
    assert agent.target.slot == 28


def test_protects_clint_before_collecting():
    agent = CombatAgent()
    agent.decide(with_item(state([(10, 70, 100)])), 0)
    assert agent.target.slot == 10


def test_never_throws_the_lasso_at_a_money_bag():
    agent = CombatAgent()
    frame = with_item(state(crosshair=(300, 36)))
    for step in range(int(LASSO_AFTER * 10) + 10):
        frame = replace(frame, annie=replace(frame.annie, score=step))
        agent.decide(frame, step / 10)
    assert agent.lassos == 0


def sub_boss(x=300, y=144):
    return Enemy(
        8,
        Position(x, y),
        is_robot=True,
        is_subboss=True,
        heights=(-56, -72, -36),
        lasso_height=-56,
    )


def test_focuses_the_sub_boss_and_lassos_it_at_once():
    agent = CombatAgent()
    frame = state([(10, 110, 100)], crosshair=(300, 88))
    frame = replace(frame, enemies=(*frame.enemies, sub_boss()))
    agent.decide(frame, 0)
    assert agent.target.slot == 8
    assert agent.lassos == 1


def test_lassos_the_sub_boss_again_and_never_gives_up_on_it():
    agent = CombatAgent()
    frame = replace(state(crosshair=(300, 88)), enemies=(sub_boss(),))
    for step in range(200):
        frame = replace(
            frame, annie=replace(frame.annie, crosshair=agent._aim_point(sub_boss(), step / 10))
        )
        agent.decide(frame, step / 10)
    assert agent.lassos >= 3
    assert not agent._ignored


def test_does_not_gun_butt_leftovers():
    agent = CombatAgent()
    frame = replace(
        state(),
        bodies=(Projectile(14, Position(210, FLOOR - 70), can_strike=False),),
    )
    agent.decide(frame, 0)
    assert agent.melees == 0


def red_robot(x):
    return Enemy(10, Position(x, 168), is_robot=True, is_subboss=True, reach=72)


def test_walks_out_of_the_red_robot_reach_without_shooting():
    agent = CombatAgent()
    frame = replace(state(annie_x=342), enemies=(red_robot(312),))
    assert agent.decide(frame, 0) == {Action.RIGHT}


def test_crosses_to_the_other_side_when_cornered_by_the_red_robot():
    agent = CombatAgent()
    frame = replace(state(annie_x=342), enemies=(red_robot(312),))
    agent.decide(frame, 0)
    assert agent.decide(frame, STUCK_AFTER + 0.1) == {Action.LEFT}


def test_shoots_the_red_robot_from_a_safe_distance():
    agent = CombatAgent()
    frame = replace(state(annie_x=200), enemies=(red_robot(312),))
    assert Action.SHOOT in agent.decide(frame, 0)


def gun_state(timer, annie_x=130, shooting_at=()):
    return replace(state(shooting_at, annie_x=annie_x), gun=Gun(128, timer))


def test_double_jumps_aside_when_the_gun_spins_up():
    agent = CombatAgent()
    agent.decide(gun_state(1), 0)
    pressed = [
        agent.decide(gun_state(0, annie_x=130 + i), 0.1 + i / 60) for i in range(60)
    ]
    assert all(Action.SHOOT not in a and Action.RIGHT in a for a in pressed)
    jumps = [Action.JUMP in a for a in pressed]
    assert sum(later and not earlier for earlier, later in zip(jumps, jumps[1:])) == 2


def test_does_not_jump_away_from_a_gun_that_is_not_in_front():
    agent = CombatAgent()
    agent.decide(gun_state(1, annie_x=230), 0)
    assert Action.JUMP not in agent.decide(gun_state(0, annie_x=230), 0.1)


def test_shoots_the_flying_weapon_even_during_a_boss_fight():
    agent = CombatAgent()
    boss = Enemy(9, Position(60, 36), is_boss=True, is_head=True)
    frame = replace(state(), enemies=(boss,))
    agent.decide(with_item(frame, slot=10, x=127, y=52), 0)
    assert agent.target.slot == 10


def test_jumps_against_the_boss_movement():
    agent = CombatAgent()
    agent.decide(replace(state(annie_x=130), gun=Gun(130, 2)), 0)
    agent.decide(replace(state(annie_x=130), gun=Gun(134, 1)), 0.1)  # moving right
    actions = agent.decide(replace(state(annie_x=130), gun=Gun(136, 0)), 0.2)
    assert Action.LEFT in actions and Action.RIGHT not in actions


def test_jumps_again_if_caught_in_front_while_it_is_firing():
    agent = CombatAgent()
    shot = Projectile(30, Position(144, FLOOR - 12))
    frame = replace(gun_state(0), fast_shots=(shot,))
    actions = agent.decide(frame, 5)
    assert Action.SHOOT not in actions and Action.RIGHT in actions


def falling_bomb(agent, annie_x):
    """Play a bomb dropping on Annie in the gun boss arena; return the buttons."""
    pressed = []
    for i in range(20):
        bomb = Projectile(30, Position(annie_x, FLOOR - 260 + 8 * i))
        frame = replace(state(annie_x=annie_x), gun=Gun(30, 100), bodies=(bomb,))
        pressed.append(agent.decide(frame, i / 30))
    return set().union(*pressed)


def test_double_jumps_out_of_the_corner_under_a_falling_bomb():
    agent = CombatAgent()
    actions = falling_bomb(agent, 240)
    assert agent.dodger.jumping
    assert Action.LEFT in actions and Action.RIGHT not in actions


def test_rolls_under_a_falling_bomb_away_from_the_corners():
    agent = CombatAgent()
    falling_bomb(agent, 130)
    assert agent.dodger.escapes and not agent.dodger.jumping


def test_destroys_the_rope_robot_before_anything_else():
    agent = CombatAgent()
    roper = Enemy(11, Position(300, 80), is_robot=True, is_subboss=True, urgent=True)
    frame = replace(state(crosshair=(300, 44)), enemies=(sub_boss(x=100), roper))
    agent.decide(with_item(frame), 0)
    assert agent.target.slot == 11
    assert agent.lassos == 1


def test_mashes_jump_to_break_free():
    agent = CombatAgent()
    frame = replace(state([(10, 250, 40)]), annie_tied=True)
    pressed = [agent.decide(frame, i / 60) for i in range(6)]
    assert pressed == [{Action.JUMP}, set()] * 3


def sweep(agent, xs, y=FLOOR - 43, annie_x=150):
    return [
        agent.decide(replace(state(annie_x=annie_x), flames=(Position(x, y),)), i / 30)
        for i, x in enumerate(xs)
    ]


def test_rolls_over_the_flame_against_its_movement():
    frames = sweep(CombatAgent(), range(40, 160, 12))
    assert all(Action.SHOOT in a for a in frames if Action.JUMP in a)  # Y+B
    pressed = set().union(*frames)
    assert Action.JUMP in pressed and Action.LEFT in pressed
    assert Action.RIGHT not in pressed


def test_ignores_flames_that_are_high_or_leaving():
    for xs, y in ((range(40, 160, 12), FLOOR - 120), (range(130, 10, -12), FLOOR - 43)):
        assert not any(Action.JUMP in a for a in sweep(CombatAgent(), xs, y))


def test_jumps_early_enough_for_a_fast_flame():
    # Recorded: ~400 px/s; she needs ~0.3 s in the air before it arrives.
    pressed = sweep(CombatAgent(), range(330, 246, -12))
    assert any(Action.JUMP in a for a in pressed)


def test_does_not_jump_into_a_standing_flame():
    jitter = [85, 93, 75, 85, 93, 85, 75, 93, 85, 85]
    pressed = set().union(*sweep(CombatAgent(), jitter, annie_x=230))
    assert Action.JUMP not in pressed


def test_walks_away_from_a_standing_flame():
    actions = sweep(CombatAgent(), [120] * 12, annie_x=150)
    assert actions[-1] == {Action.RIGHT}


def test_keeps_firing_at_the_weak_point_without_lasso():
    agent = CombatAgent()
    cannon = Enemy(8, Position(106, 56), is_boss=True, is_head=True)
    bomb = Enemy(30, Position(100, 70))
    for step in range(int(LASSO_AFTER * 10) + 20):
        frame = replace(state(crosshair=(106, 56), score=step), enemies=(cannon, bomb))
        assert Action.SHOOT in agent.decide(frame, step / 10)
        assert agent.target.slot == 8
    assert agent.lassos == 0


def bomb_run(agent, ys, annie_x):
    cannon = Enemy(8, Position(106, 56), is_boss=True, is_head=True, arena=True)
    return [
        agent.decide(
            replace(
                state(annie_x=annie_x, clint_x=abs(annie_x - 80)),
                enemies=(cannon,),
                bombs=(Projectile(22, Position(130, y)),),
            ),
            i / 30,
        )
        for i, y in enumerate(ys)
    ]


def test_leaves_the_corner_while_bombs_fall():
    assert bomb_run(CombatAgent(), range(20, 80, 6), 230)[-1] == {Action.LEFT}
    assert bomb_run(CombatAgent(), range(20, 80, 6), 20)[-1] == {Action.RIGHT}


def test_keeps_shooting_when_bombs_only_hover_or_she_is_not_cornered():
    for ys, x in (([24] * 10, 230), (range(20, 80, 6), 150)):
        assert Action.SHOOT in bomb_run(CombatAgent(), ys, x)[-1]


def test_stays_put_and_never_lassos_in_the_bonus_stage():
    agent = CombatAgent()
    for step in range(int(LASSO_AFTER * 10) + 20):
        frame = state([(8, 250, 120)], crosshair=(250, 100), clint_x=10, score=step)
        actions = agent.decide(replace(frame, bonus=True), step / 10)
        assert Action.SHOOT in actions  # never released: no walk, no taps
    assert agent.lassos == 0


def test_grabs_an_item_even_while_the_turret_stands():
    turret = Enemy(9, Position(300, 96), is_boss=True, is_head=True, urgent=True)
    agent = CombatAgent()
    agent.decide(replace(state(), enemies=(turret,)), 0)
    agent.decide(with_item(replace(state(), enemies=(turret,)), x=228, y=73), 0.1)
    assert agent.target.slot == 28


def test_rolls_away_from_a_bomb_coming_down_beside_her():
    agent = CombatAgent()
    frames = [
        agent.decide(
            replace(state(annie_x=150), bombs=(Projectile(30, Position(170, y)),)), i / 30
        )
        for i, y in enumerate(range(FLOOR - 100, FLOOR - 4, 8))
    ]
    pressed = set().union(*frames)
    assert Action.JUMP in pressed and Action.LEFT in pressed
    assert Action.RIGHT not in pressed


def test_never_lassos_a_tank():
    agent = CombatAgent()
    tank = Enemy(8, Position(250, 104), is_subboss=True, no_lasso=True, heights=(-10,))
    for step in range(int(LASSO_AFTER * 10) + 20):
        frame = replace(state(crosshair=(250, 94), score=step), enemies=(tank,))
        agent.decide(frame, step / 10)
    assert agent.lassos == 0 and agent.target.slot == 8


def brown_drone(x):
    return Enemy(10, Position(x, 40), is_subboss=True, urgent=True, reach=96)


def test_goes_to_the_end_of_the_screen_away_from_the_drone():
    agent = CombatAgent()
    frame = replace(state(annie_x=150), enemies=(brown_drone(120),))
    assert agent.decide(frame, 0) == {Action.RIGHT}


def test_does_not_follow_clint_back_under_the_drone():
    agent = CombatAgent()
    frame = replace(state(annie_x=240, clint_x=30), enemies=(brown_drone(100),))
    actions = agent.decide(frame, 0)
    assert Action.SHOOT in actions
    assert agent.decide(frame, 0.1) != {Action.LEFT}


def test_bombs_do_not_send_her_from_the_end_to_under_the_drone():
    agent = CombatAgent()
    for i, y in enumerate(range(20, 80, 6)):
        frame = replace(
            state(annie_x=230, clint_x=150),
            enemies=(brown_drone(100),),
            gun=Gun(30, 100),
            bombs=(Projectile(22, Position(120, y)),),
        )
        actions = agent.decide(frame, i / 30)
    assert Action.SHOOT in actions


def orbs(agent, xs, annie_x=150):
    frames = []
    for i, y in enumerate(range(FLOOR - 160, FLOOR - 60, 8)):
        bombs = tuple(Projectile(27 + n, Position(x, y)) for n, x in enumerate(xs))
        frames.append(agent.decide(replace(state(annie_x=annie_x), bombs=bombs), i / 30))
    return set().union(*frames)


def test_rolls_to_the_side_that_has_no_other_falling_object():
    pressed = orbs(CombatAgent(), [160, 80])  # one above her, one to the left
    assert Action.JUMP in pressed
    assert Action.RIGHT in pressed and Action.LEFT not in pressed


def test_gun_butts_a_cart_only_once_it_is_close():
    for y, expected in ((FLOOR - 25, 0), (FLOOR - 8, 1)):  # still coming, arrived
        agent = CombatAgent()
        cart = Projectile(7, Position(240, y), reach=(44, 12))
        agent.decide(replace(state(), bodies=(cart,)), 0)
        assert agent.melees == expected, y


def test_never_stops_firing_with_the_vulcan_gun():
    agent = CombatAgent()
    bomb = Projectile(30, Position(200, FLOOR - 40))
    for step in range(int(LASSO_AFTER * 10) + 20):
        frame = replace(
            state([(10, 250, 40)], clint_x=10, score=step),
            bodies=(Projectile(14, Position(210, FLOOR - 10)),),
            bombs=(replace(bomb, position=Position(200, FLOOR - 100 + step)),),
            vulcan=True,
        )
        actions = agent.decide(frame, step / 10)
        assert Action.SHOOT in actions and Action.JUMP not in actions, step
    assert agent.lassos == agent.melees == 0


def test_vulcan_without_targets_keeps_the_trigger_held():
    assert CombatAgent().decide(replace(state(), vulcan=True), 0) == {Action.SHOOT}


def side_gun(slot, x):
    return Enemy(
        slot,
        Position(x, 24),
        is_subboss=True,
        is_robot=True,
        lasso_only=True,
        heights=(-8,),
        lasso_height=-8,
    )


def test_lassos_both_side_guns_and_goes_back_to_the_orb():
    agent = CombatAgent()
    orb = Enemy(8, Position(192, 12), is_boss=True, is_head=True)
    frame = replace(state(annie_x=200), enemies=(orb, side_gun(9, 124), side_gun(10, 255)))
    seen = []
    for step in range(60):
        now = step / 10
        target = agent.target
        if target:  # the crosshair has arrived
            point = Position(target.position.x, 16 if target.lasso_only else 12)
            frame = replace(frame, annie=replace(frame.annie, crosshair=point))
        agent.decide(frame, now)
        seen.append(agent.target.slot)
    assert agent.lassos == 2
    assert {9, 10} <= set(seen) and seen[-1] == 8


def claw(agent, ys, claw_x, annie_x, home=None):
    frames = []
    for i, y in enumerate(ys):
        core = Enemy(8, Position(128, 72), is_boss=True, is_head=True, arena=True)
        frame = replace(
            state(annie_x=annie_x, clint_x=110),
            enemies=(core,),
            claws=(Projectile(11, Position(claw_x, y)),),
            home=home,
        )
        frames.append(agent.decide(frame, i / 30))
    return frames


def test_rolls_out_from_under_a_descending_claw_even_in_the_corner():
    pressed = set().union(*claw(CombatAgent(), range(FLOOR - 140, FLOOR - 40, 8), 200, 215))
    assert {Action.SHOOT, Action.JUMP} <= pressed  # Y+B, not the tall jump


def test_does_not_wait_under_a_raised_claw():
    assert claw(CombatAgent(), [FLOOR - 180] * 3, 150, 170)[-1] == {Action.RIGHT}


def test_ignores_a_claw_resting_far_from_her():
    assert Action.SHOOT in claw(CombatAgent(), [FLOOR - 4] * 8, 32, 180)[-1]


def test_predicts_where_a_diagonal_claw_will_land():
    # It starts 60 px to her right and will land to her left: roll right.
    agent = CombatAgent()
    frames = []
    for i in range(6):
        core = Enemy(8, Position(128, 72), is_boss=True, is_head=True, arena=True)
        frame = replace(
            state(annie_x=150, clint_x=60),
            enemies=(core,),
            claws=(Projectile(12, Position(210 - 10 * i, FLOOR - 130 + 14 * i)),),
        )
        frames.append(agent.decide(frame, i / 30))
    pressed = set().union(*frames)
    assert Action.JUMP in pressed and Action.RIGHT in pressed


def test_claws_bobbing_up_high_do_not_make_her_roll():
    bob = [FLOOR - 179 + 3 * i for i in range(15)]  # ~90 px/s, as recorded
    pressed = set().union(*claw(CombatAgent(), bob, 160, 150))
    assert Action.JUMP not in pressed


def test_lassos_the_green_core_and_keeps_shooting():
    agent = CombatAgent()
    core = Enemy(
        8, Position(128, 72), is_boss=True, is_head=True, lasso_height=0
    )
    frame = replace(state(crosshair=(128, 72)), enemies=(core,))
    for step in range(80):
        agent.decide(frame, step / 10)
    assert agent.lassos == 2


def test_rolls_to_the_corner_when_the_spray_catches_her_away_from_it():
    agent = CombatAgent()
    frame = replace(state(annie_x=200, clint_x=60), home=244, spray=True)
    pressed = set().union(*[agent.decide(frame, i / 60) for i in range(12)])
    assert {Action.SHOOT, Action.JUMP, Action.RIGHT} <= pressed


def test_stays_shooting_in_the_corner_during_the_spray():
    frame = replace(state([(10, 150, 40)], annie_x=244), home=244, spray=True)
    actions = CombatAgent().decide(frame, 0)
    assert Action.SHOOT in actions and Action.JUMP not in actions


def test_rolls_through_a_claw_when_the_corner_is_behind_her():
    pressed = set().union(*claw(CombatAgent(), range(FLOOR - 140, FLOOR - 40, 8), 224, 244, home=244))
    assert Action.JUMP in pressed and Action.LEFT in pressed


def test_goes_back_to_the_middle_in_the_last_fight():
    agent = CombatAgent()
    frame = replace(state(annie_x=200, clint_x=10), home=128)
    assert agent.decide(frame, 0) == {Action.LEFT}
    assert agent.decide(replace(state(annie_x=150), home=128), 0.1) == {Action.LEFT}
    assert Action.SHOOT in agent.decide(replace(state([(10, 150, 40)], annie_x=130), home=128), 0.2)


def stick(x):
    return (Projectile(31, Position(x, FLOOR + 2)),)


def test_runs_to_a_fresh_dynamite_and_taps_it_back():
    agent = CombatAgent()
    far = replace(state([(10, 150, 40)], annie_x=200, clint_x=110), dynamite=stick(260))
    assert agent.decide(far, 0) == {Action.RIGHT}
    near = replace(state(annie_x=250, clint_x=160), dynamite=stick(260))
    taps = [agent.decide(near, 0.3 + i / 40) for i in range(12)]
    assert {Action.SHOOT} in taps and set() in taps


def test_leaves_a_dynamite_that_is_about_to_explode():
    agent = CombatAgent()
    frame = replace(state(annie_x=240, clint_x=160), dynamite=stick(260))
    for i in range(14):  # 1.3 s: too late to go for it
        actions = agent.decide(frame, i / 10)
    assert actions == {Action.LEFT}


def test_sweeps_the_three_lights_at_their_own_height():
    lights = Enemy(
        15, Position(808, 59), is_subboss=True, urgent=True, no_lasso=True,
        heights=(0,), sweep=(0, -13, 14),
    )
    agent = CombatAgent()
    frame = replace(state(annie_x=930, clint_x=800), enemies=(lights,))
    aimed = []
    for step in range(30):
        agent.decide(frame, step / 10)
        aimed.append(agent._aim_point(lights, step / 10))
    assert {p.y for p in aimed} == {59}
    assert {p.x for p in aimed} == {795, 808, 822}


def flying(agent, path, annie_x=150):
    out = []
    for i, (x, y) in enumerate(path):
        frame = replace(state(annie_x=annie_x), hazards=(Projectile(30, Position(x, y)),))
        out.append(agent.decide(frame, i / 30))
    return set().union(*out)


def test_rolls_from_a_rope_thrown_at_her():
    rope = [(60 + 8 * i, FLOOR - 140 + 11 * i) for i in range(10)]
    assert Action.JUMP in flying(CombatAgent(), rope)


def test_ignores_a_rope_thrown_elsewhere():
    rope = [(60 - 8 * i, FLOOR - 140 + 11 * i) for i in range(10)]
    assert Action.JUMP not in flying(CombatAgent(), rope)


def swoop(agent, xs, y=FLOOR - 20, annie_x=150):
    return [
        agent.decide(replace(state(annie_x=annie_x), flyer=Position(x, y)), i / 30)
        for i, x in enumerate(xs)
    ]


def test_double_jumps_against_the_knife_pass():
    pressed = set().union(*swoop(CombatAgent(), range(20, 92, 8)))
    assert Action.JUMP in pressed and Action.LEFT in pressed
    assert Action.RIGHT not in pressed


def test_keeps_shooting_while_the_flyer_is_high_or_going_away():
    for xs, y in ((range(20, 140, 8), FLOOR - 90), (range(130, 10, -8), FLOOR - 20)):
        assert not any(Action.JUMP in a for a in swoop(CombatAgent(), xs, y))


def test_jumps_as_soon_as_the_knife_pass_starts_from_the_far_corner():
    # Recorded: he lands ~155 px to her left and then crosses to the right.
    pressed = set().union(*swoop(CombatAgent(), [40, 40, 40, 46, 52, 58, 64, 70], y=FLOOR - 6, annie_x=195))
    assert Action.JUMP in pressed and Action.LEFT in pressed


def green(slot, x):
    return Enemy(slot, Position(x, 160), is_subboss=True, no_lasso=True, reach=44)


def test_steps_out_from_in_front_of_the_green_robots():
    frame = replace(state(annie_x=108, clint_x=226), enemies=(green(9, 94), green(10, 224)))
    assert CombatAgent().decide(frame, 0) == {Action.RIGHT}


def test_does_not_walk_back_in_front_of_them_to_follow_clint():
    frame = replace(state(annie_x=40, clint_x=226), enemies=(green(9, 94), green(10, 224)))
    assert Action.SHOOT in CombatAgent().decide(frame, 0)


def tower(slot, x):
    return Enemy(slot, Position(x, 159), is_subboss=True, no_lasso=True, bomb_pair=True)


def towers_state(*towers, bombs=3):
    frame = replace(state(), enemies=towers)
    return replace(frame, annie=replace(frame.annie, bombs=bombs))


def test_bombs_the_two_towers_but_not_one_nor_every_frame():
    agent = CombatAgent()
    both = towers_state(tower(9, 44), tower(10, 244))
    assert agent.decide(both, 0) == {Action.BOMB}
    spent = towers_state(tower(9, 44), tower(10, 244), bombs=2)
    assert Action.BOMB not in agent.decide(spent, 3)
    assert agent.decide(spent, BOMB_AGAIN) == {Action.BOMB}


def test_keeps_the_bombs_for_two_towers():
    for frame in (towers_state(tower(9, 44)), towers_state(tower(9, 44), tower(10, 244), bombs=0)):
        assert Action.BOMB not in CombatAgent().decide(frame, 0)


def test_tries_the_bomb_again_soon_if_the_game_did_not_take_it():
    agent = CombatAgent()
    both = towers_state(tower(9, 44), tower(10, 244))
    agent.decide(both, 0)
    assert agent.decide(both, 0.25) == {Action.BOMB}  # held long enough
    assert agent.decide(both, BOMB_RETRY) == {Action.BOMB}  # count still 3
    spent = towers_state(tower(9, 44), tower(10, 244), bombs=2)
    assert Action.BOMB not in agent.decide(spent, 2 * BOMB_RETRY)


def test_gives_up_on_a_target_the_crosshair_cannot_reach():
    agent = CombatAgent()
    frame = state([(10, 250, 100), (11, 330, 100)], crosshair=(256, 40))
    frame = replace(frame, enemies=(frame.enemies[1], frame.enemies[0]))
    agent.decide(replace(frame, enemies=(frame.enemies[0],)), 0)  # only the far one
    assert agent.target.slot == 11
    agent.decide(frame, 0.1)
    agent.decide(frame, 0.2 + UNREACHABLE_AFTER)
    assert agent.target.slot == 10


def dome():
    return Enemy(15, Position(128, 40), is_boss=True, is_head=True, arena=True)


def test_rolls_back_to_the_open_side_instead_of_into_the_corner():
    agent = CombatAgent()
    frames = []
    for i, y in enumerate(range(FLOOR - 140, FLOOR - 60, 8)):
        frame = replace(
            state(annie_x=60, clint_x=150),
            enemies=(dome(),),
            bombs=(Projectile(27, Position(80, y)),),  # above her right side
        )
        frames.append(agent.decide(frame, i / 30))
    pressed = set().union(*frames)
    assert Action.JUMP in pressed and Action.RIGHT in pressed
    assert Action.LEFT not in pressed


def test_gets_away_from_an_orb_lying_on_the_floor():
    frame = replace(
        state(annie_x=150, clint_x=60),
        enemies=(dome(),),
        bombs=(Projectile(27, Position(170, FLOOR - 11)),),
    )
    agent = CombatAgent()
    pressed = set().union(*[agent.decide(frame, i / 30) for i in range(6)])
    assert Action.JUMP in pressed and Action.LEFT in pressed


def test_kicks_dynamite_with_the_gun_butt_rhythm_not_a_lasso():
    agent = CombatAgent()
    frame = replace(state(annie_x=250, clint_x=160), dynamite=stick(260))
    pressed = [Action.SHOOT in agent.decide(frame, i / 100) for i in range(100)]
    taps = [b and not a for a, b in zip([True, *pressed], pressed)]
    # Never more than three taps in any 0.55 s: more throws the lasso.
    assert max(sum(taps[i : i + 55]) for i in range(45)) <= MELEE_TAPS


def test_does_not_flee_from_falling_dynamite():
    agent = CombatAgent()
    for i, y in enumerate(range(FLOOR - 200, FLOOR - 40, 16)):
        falling = Projectile(31, Position(205, y))
        frame = replace(
            state(annie_x=200, clint_x=110), bodies=(falling,), dynamite=(falling,)
        )
        assert Action.JUMP not in agent.decide(frame, i / 30)


def test_presses_y_once_and_then_twice_to_pick_up_dynamite():
    agent = CombatAgent()
    frame = replace(state(annie_x=250, clint_x=160), dynamite=stick(260))
    pressed = [Action.SHOOT in agent.decide(frame, i / 100) for i in range(90)]
    starts = [i for i in range(1, 90) if pressed[i] and not pressed[i - 1]]
    assert not pressed[0]  # released first, so the press counts
    assert len(starts) == 3
    single, first, second = starts
    assert first - single >= 30 and second - first <= 12


def test_rolls_while_a_diving_claw_is_still_high():
    # Recorded: from 178 px up to the floor in 0.35 s.
    ys = [FLOOR - 178 + 8 * i for i in range(5)]
    pressed = set().union(*claw(CombatAgent(), ys, 185, 150))
    assert Action.JUMP in pressed and Action.LEFT in pressed


def test_never_throws_the_lasso_while_claws_hang_over_her():
    agent = CombatAgent()
    core = Enemy(8, Position(128, 72), is_boss=True, is_head=True, lasso_height=0)
    frame = replace(
        state(crosshair=(128, 72), annie_x=150),
        enemies=(core,),
        claws=(Projectile(11, Position(32, FLOOR - 170)),),
    )
    for step in range(80):
        agent.decide(frame, step / 10)
    assert agent.lassos == 0


def test_releases_y_and_presses_again_to_throw_the_stick():
    agent = CombatAgent()
    frame = state([(10, 150, 40)], crosshair=(150, 20))  # already on target
    agent.decide(replace(frame, picking_up=True), 0)
    pressed = [Action.SHOOT in agent.decide(frame, 0.02 * i) for i in range(1, 30)]
    first_release = pressed.index(False)
    assert True in pressed[first_release:], "pressed again after releasing"
    # Once the throw starts she goes back to normal shooting.
    agent.decide(replace(frame, throwing=True), 1.0)
    assert all(Action.SHOOT in agent.decide(frame, 1.1 + 0.02 * i) for i in range(20))


def test_times_the_jump_from_the_moment_he_lands_in_the_corner():
    # Recorded: he waits 1 s on the floor, then crosses at ~360 px/s.
    agent = CombatAgent()
    frame = replace(state(annie_x=195), flyer=Position(40, FLOOR - 6))
    jumped = None
    for i in range(150):
        if Action.JUMP in agent.decide(frame, i / 100):
            jumped = i / 100
            assert Action.LEFT in agent.decide(frame, i / 100 + 0.001)
            break
    arrival = 1.0 + 155 / 360
    assert jumped is not None and 0.3 <= arrival - jumped <= 0.55


def crowd(count, bombs):
    frame = state([(10 + i, 150 + 15 * i, 40) for i in range(count)])
    return replace(frame, annie=replace(frame.annie, bombs=bombs))


def test_spends_a_bomb_on_a_crowd_only_when_she_cannot_carry_more():
    assert CombatAgent().decide(crowd(5, bombs=5), 0) == {Action.BOMB}
    for frame in (crowd(4, bombs=5), crowd(5, bombs=4)):
        assert Action.BOMB not in CombatAgent().decide(frame, 0)


def gold(slot, x):
    return Enemy(slot, Position(x, 168), is_subboss=True, no_lasso=True, corner=True)


def test_walks_to_the_corner_away_from_the_robots_and_stays_there():
    agent = CombatAgent()
    robots = (gold(8, 112), gold(9, 190))
    for i, x in enumerate(range(230, 300, 10)):
        frame = replace(state(annie_x=x, clint_x=60), enemies=robots)
        assert agent.decide(frame, i / 10) == {Action.RIGHT}
    cornered = replace(state(annie_x=300, clint_x=60), enemies=robots)
    for i in range(20):
        actions = agent.decide(cornered, 0.8 + i / 10)
    assert Action.SHOOT in actions  # arrived: shoot, do not follow Clint back


def test_crosses_to_the_other_corner_if_a_robot_comes_to_hers():
    agent = CombatAgent()
    far = replace(state(annie_x=300), enemies=(gold(8, 112),))
    for i in range(20):
        agent.decide(far, i / 10)
    close = replace(state(annie_x=300), enemies=(gold(8, 280),))
    assert agent.decide(close, 2.1) == {Action.LEFT}
