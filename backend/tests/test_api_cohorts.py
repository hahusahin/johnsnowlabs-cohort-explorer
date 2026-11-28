import copy
import json

import pytest

from tests.sample_cohorts import diabetes


def test_valid_definition_is_saved(client, db):
    response = client.post("/cohorts", json=diabetes())

    assert response.status_code == 201
    body = response.json()
    stored = db.execute("SELECT name, definition FROM cohorts WHERE id = %s", (body["id"],))
    name, definition = stored.fetchone()
    assert name == diabetes()["name"]
    assert definition == body["definition"]


def test_definition_is_stored_normalized(client):
    definition = diabetes()
    definition["criteria"][2]["test"] = " HbA1c "
    definition["criteria"][1]["ingredient"] = "Metformin"
    definition["index_event"]["codes"][0]["code"] = "e11"

    body = client.post("/cohorts", json=definition).json()

    assert body["definition"]["criteria"][2]["test"] == "hba1c"
    assert body["definition"]["criteria"][1]["ingredient"] == "metformin"
    assert body["definition"]["index_event"]["codes"][0]["code"] == "E11"


def _unknown_field(d):
    d["criteria"][1]["max_day"] = 90


def _unknown_operator(d):
    d["criteria"][2]["operator"] = "LIKE"


def _unknown_type(d):
    d["criteria"][0]["type"] = "weight_at_index"


def _inverted_window(d):
    d["criteria"][1]["min_days"], d["criteria"][1]["max_days"] = 90, 0


def _no_codes(d):
    d["index_event"]["codes"] = []


def _blank_name(d):
    d["name"] = "  "


@pytest.mark.parametrize(
    "break_it",
    [_unknown_field, _unknown_operator, _unknown_type, _inverted_window, _no_codes, _blank_name],
)
def test_invalid_definition_is_rejected_and_not_saved(client, db, break_it):
    definition = copy.deepcopy(diabetes())
    break_it(definition)

    response = client.post("/cohorts", json=definition)

    assert response.status_code == 422
    assert db.execute("SELECT count(*) FROM cohorts").fetchone()[0] == 0


def test_body_that_is_not_json_object_is_rejected(client):
    assert client.post("/cohorts", json=["not", "a", "cohort"]).status_code == 422


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_a_non_finite_lab_value_is_a_422_not_a_server_error(client, db, literal):
    body = json.dumps(diabetes()).replace("7.0", literal)
    response = client.post("/cohorts", content=body, headers={"Content-Type": "application/json"})

    assert response.status_code == 422
    assert db.execute("SELECT count(*) FROM cohorts").fetchone()[0] == 0


def test_huge_cohort_id_is_422_not_a_server_error(client):
    assert client.get("/cohorts/99999999999999999999/summary").status_code == 422
    assert client.get("/cohorts/0/summary").status_code == 422


def test_starting_the_app_creates_missing_tables(db, monkeypatch):
    from contextlib import nullcontext

    from fastapi.testclient import TestClient

    from app.main import create_app

    db.execute("DROP TABLE cohorts")
    monkeypatch.setattr("app.main.connect", lambda: nullcontext(db))

    with TestClient(create_app()):
        pass

    assert db.execute("SELECT to_regclass('cohorts')").fetchone()[0] is not None
