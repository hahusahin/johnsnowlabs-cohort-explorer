from app.importer.drugs import drug_ingredient_rows

SOURCE_NAMES = [
    "Januvia 100 mg",
    "Insulin glargine 100 units/mL",
    "Glipizide 5 mg",
    "Lisinopril 10 mg",
    "Atorvastatin 20 mg",
    "Sertraline 50 mg",
    "Amlodipine 5 mg",
    "Albuterol inhaler",
    "Metformin 500 mg",
    "metformin hcl ER 750mg",
    "Glucophage",
    "METFORMIN 1000 MG TAB",
    "Janumet 50/1000",
]


def ingredients(name):
    rows, _ = drug_ingredient_rows([name])
    return {ingredient for _, ingredient in rows}


def test_every_drug_name_in_the_source_data_is_mapped():
    _, unmapped = drug_ingredient_rows(SOURCE_NAMES)
    assert unmapped == []


def test_all_metformin_spellings_and_the_brand_map_to_metformin():
    for name in [
        "Metformin 500 mg",
        "metformin hcl ER 750mg",
        "METFORMIN 1000 MG TAB",
        "Glucophage",
    ]:
        assert ingredients(name) == {"metformin"}


def test_combination_drug_maps_to_both_ingredients():
    assert ingredients("Janumet 50/1000") == {"sitagliptin", "metformin"}


def test_sitagliptin_alone_is_not_metformin():
    assert ingredients("Januvia 100 mg") == {"sitagliptin"}


def test_rows_keep_the_name_as_typed_in_the_source():
    rows, _ = drug_ingredient_rows(["METFORMIN 1000 MG TAB"])
    assert rows == [("METFORMIN 1000 MG TAB", "metformin")]


def test_case_and_surrounding_spaces_do_not_matter_for_lookup():
    assert ingredients("  glucophage ") == {"metformin"}


def test_unknown_name_is_reported_not_guessed():
    rows, unmapped = drug_ingredient_rows(["Metformin 850 mg"])
    assert rows == []
    assert unmapped == ["Metformin 850 mg"]


def test_repeated_names_give_one_row_per_ingredient():
    rows, _ = drug_ingredient_rows(["Glucophage", "Glucophage"])
    assert rows == [("Glucophage", "metformin")]
