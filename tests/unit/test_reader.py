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
