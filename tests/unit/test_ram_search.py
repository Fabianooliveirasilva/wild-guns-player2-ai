import pytest

from perception.ram_search import DOWN, SAME, UP, search


def snap(*values: int) -> bytes:
    return b"".join(v.to_bytes(2, "little") for v in values)


def test_finds_only_the_value_following_the_moves():
    # word 0 follows the moves, word 1 is constant, word 2 is a timer
    snapshots = [snap(100, 50, 10), snap(100, 50, 11), snap(130, 50, 12), snap(105, 50, 13)]
    assert search(snapshots, [SAME, UP, DOWN]) == [0]


def test_rejects_large_values_and_tiny_changes():
    assert search([snap(1000), snap(1020)], [UP]) == []
    assert search([snap(100), snap(101)], [UP]) == []


def test_relation_count_must_match():
    with pytest.raises(ValueError):
        search([snap(1)], [UP])
