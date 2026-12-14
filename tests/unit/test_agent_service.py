import time

import pytest

from agents.annie.combat import tuning_from
from core.configuration.settings import Settings
from services.agent_service import AgentService, describe_emulator

PLAYING = "GET_STATUS PLAYING super_nes,Wild Guns (USA),crc32=85d8d14"


class FakeNci:
    def __init__(self, status=PLAYING, fail=False):
        self.reply, self.fail = status, fail

    def status(self):
        return self.reply

    def read_ram(self, offset, length):
        if self.fail:
            raise RuntimeError("boom")
        return bytes(length)

    def close(self):
        pass


class FakePad:
    def __init__(self):
        self.held, self.released = frozenset(), False

    def set_buttons(self, buttons):
        self.held = frozenset(buttons)
        return 0

    def release_all(self):
        self.held = frozenset()
        self.released = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release_all()


def wait_until(condition, seconds=2.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return
        time.sleep(0.01)
    raise AssertionError("timed out")


@pytest.fixture
def make_service():
    services = []

    def make(nci=None, pad=None):
        pad = pad or FakePad()
        service = AgentService(Settings(), nci or FakeNci(), lambda: pad)
        services.append(service)
        return service, pad

    yield make
    for service in services:
        service.shutdown()


def test_start_and_stop_releases_buttons(make_service):
    service, pad = make_service()
    service.start()
    wait_until(lambda: service.snapshot().active)
    service.stop()
    wait_until(lambda: not service.snapshot().active)
    assert pad.released and pad.held == frozenset()


def test_shutdown_releases_buttons(make_service):
    service, pad = make_service()
    service.start()
    wait_until(lambda: service.snapshot().active)
    service.shutdown()
    assert pad.released


def test_errors_stop_the_agent_and_are_shown(make_service):
    service, pad = make_service(nci=FakeNci(fail=True))
    service.start()
    wait_until(lambda: service.snapshot().error)
    assert "boom" in service.snapshot().error
    assert not service.snapshot().active and pad.released


@pytest.mark.parametrize(
    "status, playing",
    [
        (PLAYING, True),
        (PLAYING.replace("PLAYING", "PAUSED"), False),
        ("GET_STATUS PLAYING nes,Other Game,crc32=0", False),
        (None, False),
    ],
)
def test_emulator_status(status, playing):
    assert describe_emulator(status)[1] is playing


def test_settings_change_the_tuning():
    low, high = tuning_from("baixa", "facil"), tuning_from("alta", "maxima")
    assert low.cooperation < high.cooperation and low.max_spacing > high.max_spacing
    assert low.reaction > high.reaction == 0
