import socket
import threading

import pytest

from integrations.retroarch.nci_client import NciClient, parse_read_ram


@pytest.fixture
def server():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    yield sock
    sock.close()


def reply_once(server, reply: bytes):
    def run():
        _, address = server.recvfrom(1024)
        server.sendto(reply, address)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


def test_read_ram_round_trip(server):
    reply_once(server, b"READ_CORE_RAM 0 0a ff 00\n")
    client = NciClient(port=server.getsockname()[1], timeout=0.5)
    assert client.read_ram(0x0, 3) == bytes([0x0A, 0xFF, 0x00])
    client.close()


def test_timeout_returns_none(server):
    client = NciClient(port=server.getsockname()[1], timeout=0.05)
    assert client.status() is None
    client.close()


def test_late_reply_is_not_taken_as_next_answer(server):
    client = NciClient(port=server.getsockname()[1], timeout=0.05)
    assert client.status() is None
    _, address = server.recvfrom(1024)
    server.sendto(b"GET_STATUS PAUSED", address)  # arrives after the timeout

    reply_once(server, b"READ_CORE_RAM 10 01")
    assert client.read_ram(0x10, 1) == b"\x01"
    client.close()


@pytest.mark.parametrize(
    "reply",
    [
        None,
        "READ_CORE_RAM 0 -1",
        "READ_CORE_RAM 1 01",
        "GET_STATUS PLAYING",
        "",
    ],
)
def test_invalid_replies_return_none(reply):
    assert parse_read_ram(reply, 0x0) is None
