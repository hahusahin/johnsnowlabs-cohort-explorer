def diabetes(**changes):
    """The first cohort from the task, as the JSON a user would send."""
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
