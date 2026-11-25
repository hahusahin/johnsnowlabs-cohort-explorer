from app.importer.clean import normalize_icd10
from app.importer.dedupe import split_duplicates


def condition_key(row):
    patient, code, start, end = row
    return (patient, normalize_icd10(code), start, end)


def test_exact_duplicate_is_dropped_and_first_is_kept():
    rows = [("P1", "E11.9", "2020-01-01", None), ("P1", "E11.9", "2020-01-01", None)]
    kept, dropped = split_duplicates(rows, condition_key)
    assert kept == [rows[0]]
    assert dropped == [rows[1]]


def test_rows_that_differ_only_in_spelling_are_duplicates_after_normalizing():
    rows = [("P1", "E11.9", "2020-01-01", None), ("P1", "e119", "2020-01-01", None)]
    kept, dropped = split_duplicates(rows, condition_key)
    assert len(kept) == 1
    assert dropped == [rows[1]]


def test_conflicting_rows_with_a_different_end_date_both_stay():
    rows = [("P1", "E11.9", "2020-01-01", None), ("P1", "E11.9", "2020-01-01", "2021-01-01")]
    kept, dropped = split_duplicates(rows, condition_key)
    assert kept == rows
    assert dropped == []


def test_order_of_kept_rows_is_the_input_order():
    rows = [("P2", "I10", "2020-01-01", None), ("P1", "I10", "2020-01-01", None)]
    kept, _ = split_duplicates(rows, condition_key)
    assert kept == rows


def test_no_rows():
    assert split_duplicates([], condition_key) == ([], [])
