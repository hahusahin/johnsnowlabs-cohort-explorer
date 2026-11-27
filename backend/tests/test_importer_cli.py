from datetime import date

import pytest

from app.importer.__main__ import build_parser


def test_as_of_defaults_to_none_so_the_caller_can_use_today():
    assert build_parser().parse_args([]).as_of is None


def test_as_of_is_parsed_as_a_date():
    assert build_parser().parse_args(["--as-of", "2026-11-25"]).as_of == date(2026, 11, 25)


def test_a_bad_as_of_is_a_usage_error():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--as-of", "25/11/2026"])
