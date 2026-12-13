"""SNES buttons (libretro RETRO_DEVICE_ID_JOYPAD_* ids) and Wild Guns actions."""

from enum import Enum, IntEnum


class Button(IntEnum):
    B = 0
    Y = 1
    SELECT = 2
    START = 3
    UP = 4
    DOWN = 5
    LEFT = 6
    RIGHT = 7
    A = 8
    X = 9
    L = 10
    R = 11


class Action(Enum):
    """Wild Guns default controls (docs/TECHNICAL_RESEARCH.md, section 3).

    While SHOOT is held, directions move the crosshair instead of the character.
    """

    SHOOT = Button.Y
    JUMP = Button.B
    BOMB = Button.X
    UP = Button.UP
    DOWN = Button.DOWN
    LEFT = Button.LEFT
    RIGHT = Button.RIGHT


def to_buttons(actions: set[Action]) -> set[Button]:
    return {action.value for action in actions}
