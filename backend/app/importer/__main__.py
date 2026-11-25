"""Usage: python -m app.importer [--data-dir ../data]"""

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


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.importer")
    parser.add_argument("--data-dir", type=Path, default=Path("../data"))
    args = parser.parse_args()

    with connect() as conn:
        report = load_all(conn, args.data_dir, date.today())
        conn.commit()
    print(format_report(report))


if __name__ == "__main__":
    main()
