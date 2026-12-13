"""Find RAM addresses by how their values change between snapshots."""

from __future__ import annotations

# Relation between two consecutive snapshots:
SAME = "="
UP = "+"
DOWN = "-"


def read_value(snapshot: bytes, offset: int, size: int) -> int:
    return int.from_bytes(snapshot[offset : offset + size], "little")


def search(
    snapshots: list[bytes],
    relations: list[str],
    size: int = 2,
    min_delta: int = 3,
    max_delta: int = 200,
    max_value: int = 511,
) -> list[int]:
    """Offsets whose value follows `relations` (one per consecutive pair).

    UP/DOWN require a change between min_delta and max_delta; values above
    max_value are rejected because on-screen coordinates are small.
    """
    if len(snapshots) != len(relations) + 1:
        raise ValueError("Need exactly one relation between each pair of snapshots")
    found = []
    for offset in range(len(snapshots[0]) - size + 1):
        values = [read_value(s, offset, size) for s in snapshots]
        if max(values) > max_value:
            continue
        if all(
            _matches(after - before, relation, min_delta, max_delta)
            for before, after, relation in zip(values, values[1:], relations)
        ):
            found.append(offset)
    return found


def _matches(delta: int, relation: str, min_delta: int, max_delta: int) -> bool:
    if relation == SAME:
        return delta == 0
    if relation == UP:
        return min_delta <= delta <= max_delta
    if relation == DOWN:
        return min_delta <= -delta <= max_delta
    raise ValueError(f"Unknown relation: {relation!r}")
