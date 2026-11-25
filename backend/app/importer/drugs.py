"""Drug name to active ingredient mapping.

Names are matched whole (after trim and lower case), never by substring: "januvia" and
"janumet" both start with "janu" but contain different ingredients. A name we do not know is
reported, not guessed.
"""

from collections.abc import Iterable

INGREDIENTS: dict[str, tuple[str, ...]] = {
    "metformin 500 mg": ("metformin",),
    "metformin hcl er 750mg": ("metformin",),
    "metformin 1000 mg tab": ("metformin",),
    "glucophage": ("metformin",),
    "janumet 50/1000": ("sitagliptin", "metformin"),
    "januvia 100 mg": ("sitagliptin",),
    "insulin glargine 100 units/ml": ("insulin glargine",),
    "glipizide 5 mg": ("glipizide",),
    "lisinopril 10 mg": ("lisinopril",),
    "atorvastatin 20 mg": ("atorvastatin",),
    "sertraline 50 mg": ("sertraline",),
    "amlodipine 5 mg": ("amlodipine",),
    "albuterol inhaler": ("albuterol",),
}


def drug_ingredient_rows(drug_names: Iterable[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """Return ((drug_name, ingredient) rows, unmapped names) for the distinct names given.

    Rows keep the name as typed in the source, because medications.drug_name joins on it.
    """
    rows: list[tuple[str, str]] = []
    unmapped: list[str] = []
    for name in dict.fromkeys(drug_names):
        found = INGREDIENTS.get(name.strip().lower())
        if found is None:
            unmapped.append(name)
        else:
            rows.extend((name, ingredient) for ingredient in found)
    return rows, unmapped
