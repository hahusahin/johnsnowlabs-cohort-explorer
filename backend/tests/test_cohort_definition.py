import pytest
from pydantic import ValidationError

from app.cohorts.definition import CohortDefinition


def diabetes(**changes):
    definition = {
        "name": "T2D + metformin + HbA1c > 7",
        "index_event": {
            "source": "conditions",
            "codes": [
                {"system": "ICD10", "code": "E11", "include_subcodes": True},
                {"system": "SNOMED", "code": "44054006"},
            ],
            "pick": "first",
        },
        "criteria": [
            {"type": "age_at_index", "min": 40, "max": 65},
            {
                "type": "drug_start_after_index",
                "ingredient": "metformin",
                "min_days": 0,
                "max_days": 90,
            },
            {"type": "latest_lab", "test": "hba1c", "operator": ">", "value": 7.0},
        ],
    }
    definition.update(changes)
    return definition


def errors_of(definition) -> list[dict]:
    with pytest.raises(ValidationError) as info:
        CohortDefinition.model_validate(definition)
    return info.value.errors()


def locations_of(definition) -> list[tuple]:
    return [e["loc"] for e in errors_of(definition)]


def test_diabetes_cohort_is_valid():
    cohort = CohortDefinition.model_validate(diabetes())
    assert [c.type for c in cohort.criteria] == [
        "age_at_index",
        "drug_start_after_index",
        "latest_lab",
    ]


def test_a_different_disease_drug_lab_and_window_is_valid_without_code_changes():
    cohort = CohortDefinition.model_validate(
        diabetes(
            name="Hypertension",
            index_event={
                "source": "conditions",
                "codes": [{"system": "ICD10", "code": "I10"}],
                "pick": "first",
            },
            criteria=[
                {
                    "type": "drug_start_after_index",
                    "ingredient": "Lisinopril",
                    "min_days": 0,
                    "max_days": 180,
                },
                {"type": "latest_lab", "test": "creatinine", "operator": "<", "value": 1.3},
            ],
        )
    )
    assert cohort.criteria[0].ingredient == "lisinopril"


def test_cohort_with_only_an_index_event_is_valid():
    assert CohortDefinition.model_validate(diabetes(criteria=[])).criteria == []


def test_unknown_field_in_a_criterion_is_rejected():
    definition = diabetes()
    definition["criteria"][1]["max_day"] = 90
    assert ("criteria", 1, "drug_start_after_index", "max_day") in locations_of(definition)


def test_unknown_top_level_field_is_rejected():
    assert ("sql",) in locations_of(diabetes(sql="DROP TABLE patients"))


def test_unknown_operator_is_rejected():
    definition = diabetes()
    definition["criteria"][2]["operator"] = "LIKE"
    assert ("criteria", 2, "latest_lab", "operator") in locations_of(definition)


def test_unknown_criterion_type_is_rejected():
    definition = diabetes()
    definition["criteria"].append({"type": "eye_colour"})
    assert locations_of(definition)


def test_unknown_code_system_and_source_are_rejected():
    definition = diabetes()
    definition["index_event"]["codes"][0]["system"] = "LOINC"
    definition["index_event"]["source"] = "patients; DROP TABLE x"
    locations = locations_of(definition)
    assert ("index_event", "codes", 0, "system") in locations
    assert ("index_event", "source") in locations


def test_index_event_needs_at_least_one_code():
    definition = diabetes()
    definition["index_event"]["codes"] = []
    assert ("index_event", "codes") in locations_of(definition)


@pytest.mark.parametrize("bad", ["", "   "])
def test_blank_names_are_rejected(bad):
    assert ("name",) in locations_of(diabetes(name=bad))


def test_reversed_bounds_are_rejected():
    definition = diabetes()
    definition["criteria"][0].update(min=65, max=40)
    definition["criteria"][1].update(min_days=90, max_days=0)
    messages = [e["msg"] for e in errors_of(definition)]
    assert sum("must not be greater" in m for m in messages) == 2


@pytest.mark.parametrize("age", [-1, 151])
def test_age_out_of_range_is_rejected(age):
    definition = diabetes()
    definition["criteria"][0].update(min=age, max=age)
    assert locations_of(definition)


def test_wrong_types_are_rejected_not_coerced():
    definition = diabetes()
    definition["criteria"][2]["value"] = "high"
    assert ("criteria", 2, "latest_lab", "value") in locations_of(definition)


def test_codes_and_names_are_normalized_like_the_import():
    definition = diabetes()
    definition["index_event"]["codes"][0]["code"] = " e119 "
    definition["criteria"][2]["test"] = "Glycated haemoglobin"
    cohort = CohortDefinition.model_validate(definition)
    assert cohort.index_event.codes[0].code == "E11.9"
    assert cohort.criteria[2].test == "hba1c"


def test_snomed_code_is_not_reformatted():
    cohort = CohortDefinition.model_validate(diabetes())
    assert cohort.index_event.codes[1].code == "44054006"
