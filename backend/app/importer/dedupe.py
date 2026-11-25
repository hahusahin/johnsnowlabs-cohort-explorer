from collections.abc import Callable, Hashable, Iterable
from typing import TypeVar

T = TypeVar("T")


def split_duplicates(rows: Iterable[T], key: Callable[[T], Hashable]) -> tuple[list[T], list[T]]:
    """Split rows into (kept, dropped). The first row of each key is kept, input order is preserved.

    The key is built by the caller from normalized values, so `E119` and `E11.9` collide.
    Rows that share patient, code and start date but differ in end date have different keys
    and both stay.
    """
    seen: set[Hashable] = set()
    kept: list[T] = []
    dropped: list[T] = []
    for row in rows:
        k = key(row)
        if k in seen:
            dropped.append(row)
        else:
            seen.add(k)
            kept.append(row)
    return kept, dropped
