from typing import get_args

import pytest
from psycopg import sql

from app.cohorts.allowlist import INDEX_SOURCES, OPERATORS
from app.cohorts.definition import IndexEvent, LatestLab


def literal_values(model, field) -> set[str]:
    return set(get_args(model.model_fields[field].annotation))


def test_every_operator_the_model_accepts_has_sql():
    assert set(OPERATORS) == literal_values(LatestLab, "operator")


def test_every_index_source_the_model_accepts_has_a_table():
    assert set(INDEX_SOURCES) == literal_values(IndexEvent, "source")


@pytest.mark.parametrize("bad", ["LIKE", "> 0 OR 1=1", "", "!="])
def test_an_unlisted_operator_is_a_key_error(bad):
    with pytest.raises(KeyError):
        OPERATORS[bad]


def test_unlisted_source_is_a_key_error():
    with pytest.raises(KeyError):
        INDEX_SOURCES["patients; DROP TABLE x"]


def test_operators_are_fixed_sql_fragments():
    assert all(isinstance(fragment, sql.SQL) for fragment in OPERATORS.values())
