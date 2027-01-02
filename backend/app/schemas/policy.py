from datetime import date
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class PolicyManifestEntry(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    policy_code: str = Field(
        min_length=1,
        max_length=50,
        pattern=r"^[A-Z0-9]+(?:-[A-Z0-9]+)*$",
    )

    title: str = Field(
        min_length=1,
        max_length=255,
    )

    version_number: int = Field(
        gt=0,
        strict=True,
    )

    source_name: str = Field(
        min_length=1,
        max_length=255,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*\.md$",
    )

    effective_date: date

    required_permission: Literal[
        "policy:read:general",
        "policy:read:restricted",
    ]

    content_sha256: str = Field(
        pattern=r"^[0-9a-f]{64}$",
    )

    @model_validator(mode="after")
    def validate_source_name(self) -> Self:

        expected_filename = (
            self.policy_code.lower() + ".md"
        )

        if self.source_name != expected_filename:

            raise ValueError(
                "Source filename must match policy code."
            )

        return self


class PolicyManifest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    organization: Literal["Vertex"]

    synthetic: Literal[True]

    documents: list[PolicyManifestEntry] = Field(
        min_length=1,
        max_length=100,
    )

    @model_validator(mode="after")
    def validate_unique_documents(self) -> Self:

        versions = set()

        filenames = set()

        for document in self.documents:

            identity = (
                document.policy_code,
                document.version_number,
            )

            if identity in versions:

                raise ValueError(
                    "Duplicate policy version."
                )

            if document.source_name in filenames:

                raise ValueError(
                    "Duplicate policy filename."
                )

            versions.add(identity)

            filenames.add(
                document.source_name
            )

        return self


class PolicyChunk(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )

    chunk_index: int = Field(ge=0)

    section_title: str = Field(
        min_length=1,
        max_length=255,
    )

    content: str = Field(
        min_length=1,
        max_length=1000,
    )

    page_number: int | None = Field(
        default=None,
        gt=0,
    )


class PreparedPolicy(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    metadata: PolicyManifestEntry

    chunks: tuple[PolicyChunk, ...] = Field(
        min_length=1,
    )

class PolicyIngestionSummary(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    documents_inserted: int = Field(ge=0)

    documents_skipped: int = Field(ge=0)

    chunks_inserted: int = Field(ge=0)

    chunks_skipped: int = Field(ge=0)

    embedding_model: str

class PolicySearchQuery(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    query: str = Field(
        min_length=1,
        max_length=4000,
        strict=True,
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10,
        strict=True,
    )


class PolicySearchHit(BaseModel):

    policy_code: str
    title: str
    version_number: int

    effective_date: date

    source_name: str

    chunk_index: int

    section_title: str | None

    page_number: int | None

    content: str

    similarity_score: float = Field(
        ge=-1.0,
        le=1.0,
    )


class PolicySearchResponse(BaseModel):

    matches: list[PolicySearchHit]

    match_count: int = Field(ge=0)