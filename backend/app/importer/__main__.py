"""Usage: python -m app.importer [--data-dir ../data] [--as-of YYYY-MM-DD]"""

import argparse
from datetime import date
from pathlib import Path

from app.db import connect
from app.importer.load import ImportReport, load_all


def format_report(report: ImportReport) -> str:
    lines = []
    for name, table in report.tables.items():
        rejected = sum(table.rejected.values())
        lines.append(f"{name}: read {table.read}, accepted {table.accepted}, rejected {rejected}")
        for reason, count in sorted(table.rejected.items()):
            lines.append(f"    {reason}: {count}")
    if report.unmapped_drugs:
        lines.append(f"drug names without an ingredient mapping: {report.unmapped_drugs}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.importer")
    parser.add_argument("--data-dir", type=Path, default=Path("../data"))
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=None,
        help="the date after which an event counts as in the future (default: today). "
        "Pass it to get the same database from the same files on any day.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    as_of = args.as_of or date.today()

    with connect() as conn:
        report = load_all(conn, args.data_dir, as_of)
        conn.commit()
    print(f"as of {as_of} (events after this date are rejected as FUTURE_DATE)")
    print(format_report(report))


if __name__ == "__main__":
    main()
