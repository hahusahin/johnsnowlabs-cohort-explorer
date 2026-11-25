from datetime import date
from decimal import Decimal

import pytest

from app.importer.clean import (
    Reject,
    normalize_icd10,
    normalize_test_name,
    parse_date,
    parse_lab_value,
)


class TestParseDate:
    def test_iso(self):
        assert parse_date("2021-10-28") == date(2021, 10, 28)

    def test_slash_dates_are_month_first(self):
        assert parse_date("03/22/2022") == date(2022, 3, 22)

    def test_slash_date_with_day_above_12_is_not_swapped(self):
        assert parse_date("01/13/2020") == date(2020, 1, 13)

    def test_empty_is_none(self):
        assert parse_date("") is None

    def test_impossible_date_is_rejected(self):
        with pytest.raises(Reject) as err:
            parse_date("13/13/2020")
        assert err.value.reason == "BAD_DATE"

    def test_garbage_is_rejected(self):
        with pytest.raises(Reject):
            parse_date("yesterday")


class TestNormalizeIcd10:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("E11.9", "E11.9"),
            ("e11.9", "E11.9"),
            ("E119", "E11.9"),
            ("E11", "E11"),
            ("E11.22", "E11.22"),
            ("E1122", "E11.22"),
            (" e11.65 ", "E11.65"),
        ],
    )
    def test_formats(self, raw, expected):
        assert normalize_icd10(raw) == expected

    def test_decoys_stay_different_from_e11(self):
        assert not normalize_icd10("E10.9").startswith("E11")
        assert not normalize_icd10("E13.9").startswith("E11")


class TestNormalizeTestName:
    @pytest.mark.parametrize("raw", ["HbA1c", "Hemoglobin A1c", "HBA1C ", "Glycated haemoglobin"])
    def test_all_hba1c_spellings_share_one_name(self, raw):
        assert normalize_test_name(raw) == "hba1c"

    def test_other_tests_are_only_trimmed_and_lowercased(self):
        assert normalize_test_name("Glucose, fasting") == "glucose, fasting"


class TestParseLabValue:
    def test_percent_value_is_kept(self):
        assert parse_lab_value("hba1c", "7.3", "%") == (Decimal("7.3"), None, "%")

    def test_mmol_per_mol_is_converted_to_percent(self):
        assert parse_lab_value("hba1c", "64", "mmol/mol") == (Decimal("8.0"), None, "%")

    def test_conversion_is_rounded_to_one_decimal(self):
        # 53 mmol/mol is 6.9995 before rounding; 7.0 is not above 7.0
        assert parse_lab_value("hba1c", "53", "mmol/mol")[0] == Decimal("7.0")
        # 54 mmol/mol is 7.091 before rounding
        assert parse_lab_value("hba1c", "54", "mmol/mol")[0] == Decimal("7.1")

    def test_less_than_percent_is_a_real_result(self):
        assert parse_lab_value("hba1c", "<5.0", "%") == (Decimal("5.0"), "<", "%")

    def test_less_than_mmol_per_mol_is_inconsistent(self):
        with pytest.raises(Reject) as err:
            parse_lab_value("hba1c", "<5.0", "mmol/mol")
        assert err.value.reason == "INCONSISTENT_UNIT"

    @pytest.mark.parametrize("raw", ["pending", ""])
    def test_no_result_is_rejected(self, raw):
        with pytest.raises(Reject) as err:
            parse_lab_value("hba1c", raw, "%")
        assert err.value.reason == "NO_RESULT"

    def test_other_tests_keep_their_unit(self):
        assert parse_lab_value("creatinine", "0.9", "mg/dL") == (Decimal("0.9"), None, "mg/dL")
