"""The only place where names from a cohort definition become SQL.

Values from a definition are never put into SQL text (they are query parameters). Names
(operators, tables, columns) come from the dictionaries below, built from constants in this
file. A key that is not listed raises KeyError, so a new option must be added here on purpose.
"""

from dataclasses import dataclass

from psycopg import sql

OPERATORS: dict[str, sql.SQL] = {
    ">": sql.SQL(">"),
    ">=": sql.SQL(">="),
    "<": sql.SQL("<"),
    "<=": sql.SQL("<="),
    "=": sql.SQL("="),
}


@dataclass(frozen=True)
class IndexSource:
    table: sql.Identifier
    code: sql.Identifier
    system: sql.Identifier
    date: sql.Identifier


INDEX_SOURCES: dict[str, IndexSource] = {
    "conditions": IndexSource(
        table=sql.Identifier("conditions"),
        code=sql.Identifier("code"),
        system=sql.Identifier("code_system"),
        date=sql.Identifier("start_date"),
    ),
}
