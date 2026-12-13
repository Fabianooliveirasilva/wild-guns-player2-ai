import pytest

from core.game_state.state import GameState, Position
from perception.reader import StateReader

START, LENGTH = 0x1600, 0x9B8


class FakeNci:
    def __init__(self, data):
        self.data = data

    def read_ram(self, offset, length):
        assert (offset, length) == (START, LENGTH)
        return self.data


def make_block(positions, lives=(2, 2), bombs=(3, 3)) -> bytes:
    """Values captured from a real frame checked against a screenshot."""
    block = bytearray(LENGTH)
    for slot, (x, y) in enumerate(positions):
        block[4 * slot + 1 : 4 * slot + 3] = x.to_bytes(2, "little")
        block[0x100 + 4 * slot + 1 : 0x100 + 4 * slot + 3] = y.to_bytes(2, "little")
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


def test_scrolled_stage_uses_16_bit_x():
    state = StateReader(FakeNci(make_block([(0, 0), (245, 180), (0, 0), (379, 98)]))).read()
    assert state.annie.crosshair == Position(379, 98)
    assert state.clint.body is None


@pytest.mark.parametrize("data", [None, b"\x00" * 10, bytes(LENGTH), b"\xff" * LENGTH])
def test_bad_or_empty_reads_are_unknown(data):
    state = StateReader(FakeNci(data)).read()
    assert not state.is_valid
    assert state.annie.body is None


def test_default_state_is_unknown():
    assert not GameState().is_valid
