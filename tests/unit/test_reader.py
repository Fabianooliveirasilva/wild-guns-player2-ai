import pytest

from core.game_state.state import GameState, Position
from perception.reader import StateReader

START, LENGTH = 0x1000, 0xFD8
X, Y, HP = 0x1600 - START, 0x1700 - START, 0x1402 - START
CATEGORY = 0x1002 - START


class FakeNci:
    def __init__(self, data):
        self.data = data

    def read_ram(self, offset, length):
        assert (offset, length) == (START, LENGTH)
        return self.data


def put(block, offset, value):
    block[offset : offset + 2] = value.to_bytes(2, "little")


def set_position(block, slot, x, y):
    put(block, X + 4 * slot + 1, x)
    put(block, Y + 4 * slot + 1, y)


def make_block(positions, lives=(2, 2), bombs=(3, 3)) -> bytes:
    """Values captured from a real frame checked against a screenshot."""
    block = bytearray(LENGTH)
    for slot in range(64):
        put(block, HP + 4 * slot, 0xFFFF)
    for slot, (x, y) in enumerate(positions):
        set_position(block, slot, x, y)
    block[0x1FA0 - START], block[0x1FA4 - START] = bombs
    block[0x1FB2 - START], block[0x1FB6 - START] = lives
    return bytes(block)


FRAME = [(24, 180), (200, 180), (36, 108), (160, 84)]


def test_parses_players_and_crosshairs():
    state = StateReader(FakeNci(make_block(FRAME))).read()
    assert state.clint.body == Position(24, 180)
    assert state.annie.body == Position(200, 180)
    assert state.clint.crosshair == Position(36, 108)
    assert state.annie.crosshair == Position(160, 84)
    assert (state.annie.lives, state.annie.bombs) == (2, 3)
    assert state.is_valid


def test_vertically_scrolled_stage_is_valid():
    state = StateReader(FakeNci(make_block([(55, 692), (180, 692), (60, 600), (160, 610)]))).read()
    assert state.is_valid
    assert state.annie.body == Position(180, 692)


def test_the_turret_robot_is_recognised():
    block = bytearray(make_block(FRAME))
    for slot, kind in ((8, 0x8E), (9, 0x3C)):
        set_position(block, slot, 200, 160)
        put(block, HP + 4 * slot, 3)
        block[CATEGORY + 4 * slot] = 0x24
        block[CATEGORY - 2 + 4 * slot] = kind
    enemies = StateReader(FakeNci(bytes(block))).read().enemies
    assert [e.is_robot for e in enemies] == [True, False]


def test_score_is_stored_divided_by_ten():
    block = bytearray(make_block(FRAME))
    block[0x1FD4 - START : 0x1FD7 - START] = (16758).to_bytes(3, "little")
    assert StateReader(FakeNci(bytes(block))).read().annie.score == 167580


def test_scrolled_stage_uses_16_bit_x():
    state = StateReader(FakeNci(make_block([(0, 0), (245, 180), (0, 0), (379, 98)]))).read()
    assert state.annie.crosshair == Position(379, 98)
    assert state.clint.body is None


@pytest.mark.parametrize("data", [None, b"\x00" * 10, bytes(LENGTH), b"\xff" * LENGTH])
def test_bad_or_empty_reads_are_unknown(data):
    state = StateReader(FakeNci(data)).read()
    assert not state.is_valid
    assert state.annie.body is None


def test_enemies_are_live_non_effect_objects():
    block = bytearray(make_block(FRAME))
    objects = [
        # slot, x, hp, category
        (8, 210, 2, 0x24),  # drone
        (13, 234, 0xFFFF, 0x07),  # free entry
        (15, 90, 0, 0x04),  # stale dead enemy
        (19, 275, 1, 0x07),  # robot
        (30, 100, 2, 0x1F),  # effect
        (32, 120, 4, 0x1E),  # projectile
        (40, 60, 1, 0x0F),  # effect
        (41, 120, 0xFFFF, 0x34),  # boss dome
        (42, 130, 3, 0x03),  # knife bandit running on the floor
    ]
    for slot, x, hp, category in objects:
        set_position(block, slot, x, 96)
        put(block, HP + 4 * slot, hp)
        block[CATEGORY + 4 * slot] = category
    enemies = StateReader(FakeNci(bytes(block))).read().enemies
    assert [e.is_boss for e in enemies] == [False, False, True, False]
    bodies = StateReader(FakeNci(bytes(block))).read().bodies
    assert [b.slot for b in bodies] == [8, 13, 15, 19, 42]  # all but effects/boss
    assert [(e.slot, e.position) for e in enemies] == [
        (8, Position(210, 96)),
        (19, Position(275, 96)),
        (41, Position(120, 96)),
        (42, Position(130, 96)),
    ]


def test_default_state_is_unknown():
    assert not GameState().is_valid


def test_money_bags_are_items_and_not_bullets():
    block = bytearray(make_block(FRAME))
    objects = [
        # slot, counter, category (values recorded in game, type 0x2A)
        (28, 0x4D, 0x1E),  # bag in a window
        (30, 0x1B, 0x1F),  # the same, blinking
        (29, 0xFFFF, 0x1F),  # "500" left after collecting it
    ]
    for slot, counter, category in objects:
        set_position(block, slot, 208, 44)
        put(block, HP + 4 * slot, counter)
        block[CATEGORY + 4 * slot] = category
        block[CATEGORY - 2 + 4 * slot] = 0x2A
    state = StateReader(FakeNci(bytes(block))).read()
    assert [i.slot for i in state.items] == [28, 30]
    assert state.projectiles == ()


def test_tall_robot_is_a_sub_boss():
    block = bytearray(make_block(FRAME))
    set_position(block, 8, 198, 144)
    put(block, HP + 4 * 8, 6)
    block[CATEGORY + 4 * 8] = 0x24
    block[CATEGORY - 2 + 4 * 8] = 0x86
    (robot,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert robot.is_robot and robot.is_subboss


def test_only_living_bodies_and_knife_bandits_can_be_gun_butted():
    block = bytearray(make_block(FRAME))
    for slot, counter, category in (
        (14, 0xFFFF, 0x04),  # leftover of a dead enemy
        (15, 0xFFFF, 0x03),  # knife bandit beside her
        (16, 3, 0x07),
    ):
        set_position(block, slot, 200, 104)
        put(block, HP + 4 * slot, counter)
        block[CATEGORY + 4 * slot] = category
    bodies = StateReader(FakeNci(bytes(block))).read().bodies
    assert [b.can_strike for b in bodies] == [False, True, True]


def test_red_robot_is_a_sub_boss_to_keep_away_from():
    block = bytearray(make_block(FRAME))
    set_position(block, 10, 312, 168)
    put(block, HP + 4 * 10, 0x17)
    block[CATEGORY + 4 * 10] = 0x24
    block[CATEGORY - 2 + 4 * 10] = 0x8C
    (robot,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert robot.is_subboss and robot.reach > 0


def add_object(block, slot, x, y, category, kind, counter=0xFFFF):
    set_position(block, slot, x, y)
    put(block, HP + 4 * slot, counter)
    block[CATEGORY + 4 * slot] = category
    block[CATEGORY - 2 + 4 * slot] = kind


def test_gun_boss_is_targeted_at_its_head_and_reports_its_gun():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 128, 80, 0x34, 0x9E)  # body
    add_object(block, 9, 129, 36, 0x1F, 0x9C)  # head
    put(block, 0x1D00 - START + 4 * 8, 5)
    state = StateReader(FakeNci(bytes(block))).read()
    (head,) = state.enemies
    assert head.is_head and head.is_boss and head.position == Position(129, 36)
    assert (state.gun.x, state.gun.timer) == (128, 5)


def test_flying_weapon_is_an_item_and_not_an_enemy():
    block = bytearray(make_block(FRAME))
    add_object(block, 10, 127, 52, 0x16, 0x7A, counter=2)
    add_object(block, 11, 146, 87, 0x1F, 0x7A, counter=2)  # already shot
    state = StateReader(FakeNci(bytes(block))).read()
    assert [i.slot for i in state.items] == [10]
    assert state.enemies == () and state.bodies == ()


def test_rope_throwing_robot_is_urgent():
    block = bytearray(make_block(FRAME))
    add_object(block, 11, 288, 80, 0x24, 0xA0, counter=4)
    (robot,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert robot.urgent and robot.is_subboss and robot.is_robot


@pytest.mark.parametrize("category", [0x24, 0x25])
def test_gunslinger_boss_is_a_sub_boss_aimed_at_its_own_height(category):
    block = bytearray(make_block(FRAME))
    add_object(block, 12, 400, 148, category, 0x66, counter=5)
    state = StateReader(FakeNci(bytes(block))).read()
    (boss,) = state.enemies
    assert boss.is_subboss and not boss.urgent
    assert (boss.heights[0], boss.lasso_height) == (-24, -24)
    assert not any(b.can_strike for b in state.bodies)


def test_golden_drone_is_a_sub_boss():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 198, 39, 0x34, 0xAE, counter=1)
    (drone,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert drone.is_subboss and drone.is_robot and drone.heights[0] == 0


def test_knows_when_annie_is_tied_up():
    block = bytearray(make_block(FRAME))
    assert not StateReader(FakeNci(bytes(block))).read().annie_tied
    block[0x1104 - START] = 0x1C  # recorded while caught by a net
    assert StateReader(FakeNci(bytes(block))).read().annie_tied


def test_flames_are_not_targets():
    block = bytearray(make_block(FRAME))
    add_object(block, 13, 75, 137, 0x07, 0xBC, counter=1)
    state = StateReader(FakeNci(bytes(block))).read()
    assert state.flames == (Position(75, 137),)
    assert state.enemies == () and state.bodies == ()


def test_cannon_tip_is_the_weak_point_to_aim_at():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 106, 56, 0x36, 0xBE, counter=4)
    (cannon,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert cannon.is_head and cannon.is_boss and cannon.position == Position(106, 56)


def test_reports_bombs():
    block = bytearray(make_block(FRAME))
    add_object(block, 22, 130, 24, 0x07, 0x42)
    assert [b.slot for b in StateReader(FakeNci(bytes(block))).read().bombs] == [22]


def test_bonus_stage_has_only_targets_and_bags():
    block = bytearray(make_block(FRAME))
    block[0x1004 - START] = 0x04  # Annie's type there (0x06 in normal stages)
    add_object(block, 8, 64, 120, 0x01, 0x20, counter=1)  # target
    add_object(block, 56, 182, 118, 0x01, 0x10, counter=1)  # her own shot
    add_object(block, 10, 100, 120, 0x01, 0x2A, counter=1)  # money bag
    state = StateReader(FakeNci(bytes(block))).read()
    assert state.bonus
    assert [e.slot for e in state.enemies] == [8]
    assert [i.slot for i in state.items] == [10]
    assert state.bodies == state.projectiles == state.fast_shots == ()


def test_machine_gun_turret_is_an_urgent_weak_point():
    block = bytearray(make_block(FRAME))
    add_object(block, 9, 288, 96, 0x26, 0xC0, counter=0x49)
    (turret,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert turret.urgent and turret.is_head and turret.position == Position(288, 96)


def test_small_tank_is_focused_without_lasso_or_gun_butt():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 90, 104, 0x04, 0xC4, counter=1)
    add_object(block, 30, 196, 100, 0x07, 0xC8)
    state = StateReader(FakeNci(bytes(block))).read()
    tank = next(e for e in state.enemies if e.slot == 8)
    assert tank.is_subboss and tank.no_lasso and not tank.is_robot
    assert not next(b for b in state.bodies if b.slot == 8).can_strike
    assert [b.slot for b in state.bombs] == [30]


def test_brown_drone_gets_the_lasso_first():
    block = bytearray(make_block(FRAME))
    add_object(block, 10, 195, 17, 0x24, 0xC6, counter=3)
    (drone,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert drone.is_subboss and drone.is_robot and drone.urgent
    assert not drone.no_lasso


@pytest.mark.parametrize("category", [0x24, 0x27])
def test_brown_drone_must_be_kept_at_a_distance(category):
    block = bytearray(make_block(FRAME))
    add_object(block, 10, 160, 32, category, 0xC6, counter=3)
    (drone,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert drone.urgent and drone.reach >= 88


@pytest.mark.parametrize("category", [0x24, 0x25, 0x27])
def test_blue_suit_is_a_sub_boss_that_waits_for_the_drone(category):
    block = bytearray(make_block(FRAME))
    add_object(block, 7, 180, 108, category, 0x64, counter=0x20)
    (boss,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert boss.is_subboss and boss.is_robot and not boss.urgent
    assert boss.heights[0] == -30


def test_blue_dome_is_a_weak_point():
    block = bytearray(make_block(FRAME))
    add_object(block, 15, 128, 586, 0x34, 0xDE)
    (dome,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert dome.is_head and dome.is_boss and not dome.urgent


def test_big_ship_is_a_target_even_though_it_looks_inactive():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 180, 32, 0x24, 0xE2)  # counter 0xFFFF, as recorded
    (ship,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert ship.is_subboss and ship.is_robot and not ship.no_lasso


def test_cart_has_its_own_gun_butt_reach():
    block = bytearray(make_block(FRAME))
    add_object(block, 7, 115, 172, 0x03, 0x62, counter=0x43)
    (cart,) = StateReader(FakeNci(bytes(block))).read().bodies
    assert cart.can_strike and cart.reach == (44, 12)


def test_knows_when_annie_has_the_vulcan_gun():
    block = bytearray(make_block(FRAME))
    assert not StateReader(FakeNci(bytes(block))).read().vulcan
    block[0x1FAC - START] = 0x16  # HUD icon recorded while it showed V GUN
    assert StateReader(FakeNci(bytes(block))).read().vulcan


def test_final_boss_orb_is_a_weak_point_even_though_it_looks_inactive():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 192, 12, 0x26, 0xEA)
    (orb,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert orb.is_head and orb.is_boss and not orb.arena


def test_green_core_is_a_weak_point_despite_its_category():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 128, 72, 0x1F, 0xFE)
    add_object(block, 11, 32, 176, 0x1F, 0xFA)
    state = StateReader(FakeNci(bytes(block))).read()
    (core,) = state.enemies
    assert core.is_head and core.arena and core.position == Position(128, 72)
    assert [c.slot for c in state.claws] == [11]


def test_green_core_can_be_lassoed():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 128, 72, 0x76, 0xFE)
    (core,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert core.lasso_height == 0


def test_last_boss_spray_is_not_rolled_like_ordinary_bullets():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 128, 72, 0x34, 0xFE)
    add_object(block, 32, 116, 84, 0x1E, 0x58)
    state = StateReader(FakeNci(bytes(block))).read()
    assert state.home == 244 and state.spray and state.projectiles == ()  # her side


def test_mining_bonus_targets_rocks_but_not_their_fragments():
    block = bytearray(make_block(FRAME))
    block[0x1004 - START] = 0x04
    add_object(block, 8, 163, 48, 0x00, 0x2A)  # falling rock, counter 0xFFFF
    add_object(block, 9, 128, 43, 0x01, 0x2C)
    add_object(block, 10, 100, 60, 0x00, 0x62)  # anything else alive, e.g. the miner
    add_object(block, 27, 147, 54, 0x01, 0x56, counter=1)  # rock fragment
    add_object(block, 28, 142, 48, 0x1F, 0x32, counter=1)  # leftover of the stage
    state = StateReader(FakeNci(bytes(block))).read()
    assert [i.slot for i in state.items] == [8]
    assert [e.slot for e in state.enemies] == [9, 10]


def test_lever_man_comes_before_the_rocket_launchers():
    block = bytearray(make_block(FRAME))
    add_object(block, 10, 250, 148, 0x26, 0x06, counter=1)
    add_object(block, 27, 219, 148, 0x06, 0x08, counter=4)
    man, launcher = StateReader(FakeNci(bytes(block))).read().enemies
    assert man.urgent and man.no_lasso
    assert launcher.is_subboss and launcher.no_lasso and not launcher.urgent


def test_train_turret_comes_before_its_rocket_launcher():
    block = bytearray(make_block(FRAME))
    add_object(block, 10, 424, 72, 0x26, 0x12, counter=0x27)
    add_object(block, 11, 472, 56, 0x26, 0x10, counter=0x0F)
    launcher, turret = StateReader(FakeNci(bytes(block))).read().enemies
    assert turret.urgent and turret.is_subboss and turret.no_lasso
    assert launcher.is_subboss and not launcher.urgent
    assert (turret.heights[0], launcher.heights[0]) == (0, 0)


def test_man_on_the_side_of_the_train_is_the_priority():
    block = bytearray(make_block(FRAME))
    add_object(block, 12, 443, 107, 0x24, 0x16, counter=6)
    (man,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert man.urgent and man.no_lasso and man.heights[0] == -20


def test_reports_dynamite():
    block = bytearray(make_block(FRAME))
    add_object(block, 31, 500, 182, 0x07, 0x46)
    assert [d.position for d in StateReader(FakeNci(bytes(block))).read().dynamite] == [Position(500, 182)]


def test_train_lights_and_the_ropes_they_throw():
    block = bytearray(make_block(FRAME))
    add_object(block, 15, 808, 59, 0x26, 0x14, counter=10)
    add_object(block, 28, 830, 80, 0x07, 0x3C, counter=3)
    add_object(block, 29, 700, 90, 0x1F, 0x58, counter=3)
    state = StateReader(FakeNci(bytes(block))).read()
    lights = next(e for e in state.enemies if e.slot == 15)
    assert lights.urgent and lights.heights == (0,) and lights.sweep == (0, -13, 14)
    assert [h.slot for h in state.hazards] == [28, 29]


def test_flying_boss_is_the_priority_and_reports_where_it_is():
    block = bytearray(make_block(FRAME))
    add_object(block, 7, 1146, 99, 0x1F, 0x1E, counter=1)
    state = StateReader(FakeNci(bytes(block))).read()
    (boss,) = state.enemies
    assert boss.urgent and boss.heights == (-20, -36, -4)
    assert state.flyer == Position(1146, 99)


def test_green_robots_must_be_kept_at_a_distance():
    block = bytearray(make_block(FRAME))
    add_object(block, 9, 94, 160, 0x24, 0x24, counter=2)
    (robot,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert robot.is_subboss and robot.no_lasso and robot.reach == 44
    assert not robot.urgent


def test_vault_core_is_a_weak_point():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 144, 40, 0x26, 0x26)  # counter 0xFFFF, as recorded
    (core,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert core.is_head and core.arena and core.position == Position(144, 40)


@pytest.mark.parametrize("category", [0x4E, 0x24])
def test_red_captain_is_lassoed_and_can_be_gun_butted(category):
    block = bytearray(make_block(FRAME))
    add_object(block, 7, 150, 114, category, 0x2E, counter=0x27)
    add_object(block, 9, 160, 100, 0x1F, 0x2E, counter=3)  # an effect, same type
    state = StateReader(FakeNci(bytes(block))).read()
    (captain,) = state.enemies
    assert captain.slot == 7 and captain.urgent and captain.is_robot
    assert captain.lasso_height == -28 and not captain.no_lasso
    (body,) = [b for b in state.bodies if b.slot == 7]
    assert body.can_strike and body.reach == (36, 30)


def test_side_towers_are_worth_a_bomb_and_kept_at_a_distance():
    block = bytearray(make_block(FRAME))
    add_object(block, 9, 44, 159, 0x24, 0x22, counter=21)
    add_object(block, 10, 244, 159, 0x24, 0x22, counter=21)
    towers = StateReader(FakeNci(bytes(block))).read().enemies
    assert [(t.bomb_pair, t.reach, t.urgent) for t in towers] == [(True, 44, False)] * 2


def test_only_a_knife_bandit_can_be_gun_butted_high_above():
    block = bytearray(make_block(FRAME))
    add_object(block, 11, 200, 104, 0x04, 0xAC, counter=1)  # drone overhead
    add_object(block, 12, 200, 104, 0x03, 0x00, counter=1)  # knife bandit
    drone, knife = StateReader(FakeNci(bytes(block))).read().bodies
    assert knife.reach is None  # the long reach measured for the bandit
    assert drone.reach[1] < 180 - 104


def test_drones_have_their_own_aim_height():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 103, 39, 0x04, 0xAC, counter=1)
    (drone,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert drone.heights[0] == -6 and not drone.is_subboss


def test_tall_robot_must_be_kept_at_a_distance():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 126, 156, 0x24, 0x86, counter=1)
    (robot,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert robot.reach == 64


def test_reports_picking_up_and_throwing_a_stick():
    for value, picking, throwing in ((0x16, True, False), (0x18, False, True)):
        block = bytearray(make_block(FRAME))
        block[0x1104 - START] = value
        state = StateReader(FakeNci(bytes(block))).read()
        assert (state.picking_up, state.throwing) == (picking, throwing)


def test_side_guns_hang_below_their_stored_position():
    block = bytearray(make_block(FRAME))
    add_object(block, 9, 128, 23, 0x24, 0xEC, counter=6)
    (gun,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert (gun.heights[0], gun.lasso_height, gun.lasso_only) == (42, 42, True)


def test_gold_robots_send_her_to_the_corner():
    block = bytearray(make_block(FRAME))
    add_object(block, 8, 212, 168, 0x24, 0x30, counter=14)
    (robot,) = StateReader(FakeNci(bytes(block))).read().enemies
    assert robot.corner and robot.is_subboss and robot.no_lasso


def test_falling_missiles_count_as_bombs():
    block = bytearray(make_block(FRAME))
    add_object(block, 25, 133, 97, 0x07, 0x40)
    assert [b.slot for b in StateReader(FakeNci(bytes(block))).read().bombs] == [25]
