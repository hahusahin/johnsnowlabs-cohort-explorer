"""Compile a validated cohort definition into one parameterised SQL statement.

The result is a CTE chain ending in `members(patient_id, index_date)`: the patients who have an
index event and meet every criterion. Callers append their own SELECT (list, summary, ...).

Values never enter the SQL text: each one becomes a named placeholder. Names (operators, tables,
columns) come from `allowlist`. Each criterion type compiles to one boolean predicate over `i`
(the index event) and `p` (the patient); adding a type means one model and one function here.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from psycopg import sql

from app.cohorts.allowlist import INDEX_SOURCES, OPERATORS
from app.cohorts.definition import (
    AgeAtIndex,
    CodeMatch,
    CohortDefinition,
    DrugStartAfterIndex,
    IndexEvent,
    LatestLab,
)


@dataclass(frozen=True)
class CompiledCohort:
    ctes: sql.Composable
    params: dict[str, Any]

    def query(self, select: sql.Composable) -> sql.Composed:
        """`select` may read from the `members` CTE; run it with `self.params`."""
        return sql.SQL("WITH {ctes} {select}").format(ctes=self.ctes, select=select)


class _Params:
    def __init__(self) -> None:
        self.values: dict[str, Any] = {}

    def add(self, value: Any) -> sql.Placeholder:
        name = f"p{len(self.values)}"
        self.values[name] = value
        return sql.Placeholder(name)


def _code_match(match: CodeMatch, source, params: _Params) -> sql.Composable:
    system = sql.SQL("c.{} = {}").format(source.system, params.add(match.system))
    code = sql.SQL("c.{} = {}").format(source.code, params.add(match.code))
    if match.include_subcodes:
        code = sql.SQL("({} OR starts_with(c.{}, {}))").format(
            code, source.code, params.add(match.code + ".")
        )
    return sql.SQL("({} AND {})").format(system, code)


def _index_events(event: IndexEvent, params: _Params) -> sql.Composable:
    source = INDEX_SOURCES[event.source]
    matches = sql.SQL(" OR ").join(_code_match(m, source, params) for m in event.codes)
    return sql.SQL(
        "index_events AS (\n"
        "    SELECT c.patient_id, MIN(c.{date}) AS index_date\n"
        "    FROM {table} c\n"
        "    WHERE {matches}\n"
        "    GROUP BY c.patient_id\n"
        ")"
    ).format(date=source.date, table=source.table, matches=matches)


def _age_at_index(c: AgeAtIndex, params: _Params) -> sql.Composable:
    return sql.SQL("extract(year FROM age(i.index_date, p.birth_date)) BETWEEN {} AND {}").format(
        params.add(c.min), params.add(c.max)
    )


def _drug_start_after_index(c: DrugStartAfterIndex, params: _Params) -> sql.Composable:
    return sql.SQL(
        "EXISTS (\n"
        "    SELECT 1 FROM medications m\n"
        "    JOIN drug_ingredients di ON di.drug_name = m.drug_name\n"
        "    WHERE m.patient_id = i.patient_id AND di.ingredient = {ingredient}\n"
        "      AND m.start_date - i.index_date BETWEEN {low} AND {high}\n"
        ")"
    ).format(
        ingredient=params.add(c.ingredient),
        low=params.add(c.min_days),
        high=params.add(c.max_days),
    )


def _latest_lab(c: LatestLab, params: _Params) -> sql.Composable:
    """Latest result date wins; several results on that day: the highest value. No result: NULL.

    A qualified result ("<5.0", stored as 5.0 with qualifier "<") only says the true value is
    below the bound. It can satisfy `<` and `<=` when the bound itself does; for every other
    comparison the truth is unknown, so it is NULL (not a member).
    """
    bounded = (
        sql.SQL("l.value <= {}").format(params.add(Decimal(str(c.value))))
        if c.operator in ("<", "<=")
        else sql.SQL("NULL")
    )
    return sql.SQL(
        "(\n"
        "    SELECT CASE WHEN l.qualifier IS NULL\n"
        "                THEN l.value {operator} {value} ELSE {bounded} END\n"
        "    FROM lab_results l\n"
        "    WHERE l.patient_id = i.patient_id AND l.test_name = {test}\n"
        "    ORDER BY l.result_date DESC, l.value DESC LIMIT 1\n"
        ")"
    ).format(
        test=params.add(c.test),
        operator=OPERATORS[c.operator],
        value=params.add(Decimal(str(c.value))),
        bounded=bounded,
    )


CRITERION_COMPILERS: dict[type, Callable[[Any, _Params], sql.Composable]] = {
    AgeAtIndex: _age_at_index,
    DrugStartAfterIndex: _drug_start_after_index,
    LatestLab: _latest_lab,
}


def compile_cohort(definition: CohortDefinition) -> CompiledCohort:
    params = _Params()
    index_events = _index_events(definition.index_event, params)
    predicates = [
        sql.SQL("({})").format(CRITERION_COMPILERS[type(c)](c, params)) for c in definition.criteria
    ]
    where = sql.SQL(" AND ").join(predicates) if predicates else sql.SQL("TRUE")
    members = sql.SQL(
        "members AS (\n"
        "    SELECT i.patient_id, i.index_date\n"
        "    FROM index_events i\n"
        "    JOIN patients p ON p.patient_id = i.patient_id\n"
        "    WHERE {where}\n"
        ")"
    ).format(where=where)
    return CompiledCohort(sql.SQL(", ").join([index_events, members]), params.values)
