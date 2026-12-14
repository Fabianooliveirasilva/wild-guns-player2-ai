import socket

import pytest

from controllers.input_mapping.snes import Action, Button, to_buttons
from controllers.virtual_gamepad.remote_pad import (
    CLEAR_ALL_PACKET,
    PACKET,
    RemotePad,
    encode,
)


@pytest.fixture
def receiver():
    """Fake RetroArch Player 2 socket; base_port is chosen so P2 lands on it."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    sock.settimeout(0.5)
    yield sock
    sock.close()


@pytest.fixture
def pad(receiver):
    p2_port = receiver.getsockname()[1]
    with RemotePad(base_port=p2_port - 1) as pad:
        yield pad


def received(sock):
    packets = []
    sock.settimeout(0.05)
    try:
        while True:
            packets.append(sock.recvfrom(64)[0])
    except socket.timeout:
        return packets


def test_packet_matches_retroarch_remote_message_layout():
    assert PACKET.size == 20
    assert encode(Button.Y, True) == PACKET.pack(0, 1, 0, 1, 1)
    assert encode(Button.RIGHT, False) == PACKET.pack(0, 1, 0, 7, 0)


def test_player_1_is_refused():
    with pytest.raises(ValueError):
        RemotePad(user_index=0)


def test_only_changes_are_sent(pad, receiver):
    pad.set_buttons({Button.Y, Button.LEFT})
    pad.set_buttons({Button.Y, Button.LEFT})
    pad.set_buttons({Button.Y})

    assert received(receiver) == [
        encode(Button.Y, True),
        encode(Button.LEFT, True),
        encode(Button.LEFT, False),
    ]
    assert pad.held == {Button.Y}


def test_releases_directions_before_shoot(pad, receiver):
    pad.set_buttons({Button.Y, Button.RIGHT})
    received(receiver)
    pad.set_buttons(set())
    assert received(receiver) == [encode(Button.RIGHT, False), encode(Button.Y, False)]


def test_release_all_sends_clear_packet(pad, receiver):
    pad.set_buttons({Button.B})
    received(receiver)
    pad.release_all()
    assert received(receiver) == [CLEAR_ALL_PACKET]
    assert pad.held == set()


def test_close_releases_buttons(receiver):
    pad = RemotePad(base_port=receiver.getsockname()[1] - 1)
    pad.set_buttons({Button.Y})
    received(receiver)
    pad.close()
    assert received(receiver) == [CLEAR_ALL_PACKET]


def test_send_failure_does_not_raise():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.close()
    RemotePad(sock=sock).set_buttons({Button.Y})


def test_actions_map_to_wild_guns_default_buttons():
    assert to_buttons({Action.SHOOT, Action.JUMP, Action.BOMB}) == {
        Button.Y,
        Button.B,
        Button.X,  # confirmed by the player; RetroPad A spent no bomb
    }
