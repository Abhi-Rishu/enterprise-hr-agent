from datetime import date
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class PolicyEvidenceSelection(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    source_id: int = Field(
        strict=True,
        ge=1,
        le=10,
        description=(
            "Identifier of a retrieved source."
        ),
    )

    quote: str = Field(
        min_length=1,
        max_length=1500,
        description=(
            "An exact excerpt copied from "
            "the selected source."
        ),
    )


class PolicyAnswerDraft(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    sufficient_evidence: bool = Field(
        strict=True,
        description=(
            "Whether the retrieved sources "
            "contain sufficient evidence "
            "to answer the question."
        ),
    )

    excerpts: list[PolicyEvidenceSelection] = Field(
        max_length=5,
        description=(
            "Relevant excerpts selected "
            "from the retrieved policy sources."
        ),
    )

    @model_validator(mode="after")
    def validate_evidence(self) -> Self:

        if (
            self.sufficient_evidence
            and not self.excerpts
        ):

            raise ValueError(
                "Sufficient evidence requires "
                "at least one excerpt."
            )

        if (
            not self.sufficient_evidence
            and self.excerpts
        ):

            raise ValueError(
                "Insufficient evidence must not "
                "contain selected excerpts."
            )

        return self


class PolicyCitation(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    source_id: int = Field(ge=1, le=10)

    policy_code: str

    title: str

    version_number: int = Field(gt=0)

    effective_date: date

    source_name: str

    chunk_index: int = Field(ge=0)

    section_title: str | None = None

    page_number: int | None = Field(
        default=None,
        gt=0,
    )

    quote: str = Field(
        min_length=1,
        max_length=1500,
    )