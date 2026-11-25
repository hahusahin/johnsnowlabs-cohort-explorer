import csv
from collections.abc import Iterator
from pathlib import Path


def read_csv(path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    """Yield (line number, row). The header is line 1, the first data row is line 2.

    `newline=""` lets the csv module handle CRLF itself; `utf-8-sig` drops a byte order mark.
    """
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            yield reader.line_num, row
