"""Cohort definition: the JSON a user sends, validated into typed models.

Validation is the first of three guards (then the allowlist, then SQL parameters).
Nothing here knows about diabetes: a disease, drug or lab test is only a value.
"""

from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.importer.clean import normalize_icd10, normalize_test_name

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _Strict(BaseModel):
    """Unknown fields are errors, so a typo like `max_day` cannot silently change a cohort."""

    model_config = ConfigDict(extra="forbid")


class CodeMatch(_Strict):
    system: Literal["ICD10", "SNOMED"]
    code: Name
    include_subcodes: bool = False

    @model_validator(mode="after")
    def _normalize(self) -> Self:
        if self.system == "ICD10":
            self.code = normalize_icd10(self.code)
        elif self.include_subcodes:
            raise ValueError("include_subcodes is only defined for ICD10 codes")
        return self


class IndexEvent(_Strict):
    """The event every other criterion is measured from, one date per patient."""

    source: Literal["conditions"]
    codes: Annotated[list[CodeMatch], Field(min_length=1)]
    pick: Literal["first"]


class AgeAtIndex(_Strict):
    type: Literal["age_at_index"]
    min: Annotated[int, Field(ge=0, le=150)]
    max: Annotated[int, Field(ge=0, le=150)]

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.min > self.max:
            raise ValueError("min must not be greater than max")
        return self


class DrugStartAfterIndex(_Strict):
    """A start of the ingredient, `min_days..max_days` after the index date (both inclusive)."""

    type: Literal["drug_start_after_index"]
    ingredient: Name
    min_days: int
    max_days: int

    @field_validator("ingredient")
    @classmethod
    def _lower(cls, value: str) -> str:
        return value.lower()

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.min_days > self.max_days:
            raise ValueError("min_days must not be greater than max_days")
        return self


class LatestLab(_Strict):
    type: Literal["latest_lab"]
    test: Name
    operator: Literal[">", ">=", "<", "<=", "="]
    value: Annotated[float, Field(allow_inf_nan=False)]

    @field_validator("test")
    @classmethod
    def _standard_name(cls, value: str) -> str:
        return normalize_test_name(value)


Criterion = Annotated[AgeAtIndex | DrugStartAfterIndex | LatestLab, Field(discriminator="type")]


class CohortDefinition(_Strict):
    """A patient is in the cohort when they have an index event and meet every criterion."""

    name: Name
    index_event: IndexEvent
    criteria: list[Criterion] = []
