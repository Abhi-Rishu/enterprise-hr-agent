import pytest

from pydantic import ValidationError

from backend.app.schemas.policy_answer import (
    PolicyAnswerDraft,
    PolicyEvidenceSelection,
)


def test_valid_policy_answer():

    result = PolicyAnswerDraft(
        sufficient_evidence=True,

        excerpts=[
            PolicyEvidenceSelection(
                source_id=1,

                quote=(
                    "Employees may request "
                    "remote working approval."
                ),
            )
        ],
    )

    assert result.sufficient_evidence is True

    assert len(result.excerpts) == 1

    assert result.excerpts[0].source_id == 1


def test_insufficient_evidence_answer():

    result = PolicyAnswerDraft(
        sufficient_evidence=False,

        excerpts=[],
    )

    assert result.sufficient_evidence is False

    assert result.excerpts == []


@pytest.mark.parametrize(
    "sufficient_evidence, excerpts",
    [
        (
            True,
            [],
        ),

        (
            False,
            [
                {
                    "source_id": 1,
                    "quote": "Policy excerpt.",
                }
            ],
        ),
    ],
)
def test_inconsistent_evidence_rejected(
    sufficient_evidence,
    excerpts,
):

    with pytest.raises(ValidationError):

        PolicyAnswerDraft(
            sufficient_evidence=(
                sufficient_evidence
            ),

            excerpts=excerpts,
        )


@pytest.mark.parametrize(
    "source_id",
    [0, 11],
)
def test_invalid_source_id_rejected(
    source_id,
):

    with pytest.raises(ValidationError):

        PolicyEvidenceSelection(
            source_id=source_id,

            quote="Policy source excerpt.",
        )