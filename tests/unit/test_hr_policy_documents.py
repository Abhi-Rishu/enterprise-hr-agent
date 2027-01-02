import hashlib
import json

import pytest

from scripts.generate_hr_policies import (
    GENERAL_PERMISSION,
    RESTRICTED_PERMISSION,
    generate_policy_files,
)


def test_generates_all_policy_documents(
    tmp_path,
):

    documents = generate_policy_files(
        tmp_path
    )

    assert len(documents) == 12

    assert len(
        list(tmp_path.glob("*.md"))
    ) == 12

    assert (
        tmp_path / "manifest.json"
    ).exists()

    policy_codes = {
        document["policy_code"]
        for document in documents
    }

    assert len(policy_codes) == 12

    manifest = json.loads(
        (
            tmp_path / "manifest.json"
        ).read_text(encoding="utf-8")
    )

    assert manifest["synthetic"] is True

    assert manifest["documents"] == documents


def test_document_permission_classification(
    tmp_path,
):

    documents = generate_policy_files(
        tmp_path
    )

    general = [
        document
        for document in documents
        if (
            document["required_permission"]
            == GENERAL_PERMISSION
        )
    ]

    restricted = [
        document
        for document in documents
        if (
            document["required_permission"]
            == RESTRICTED_PERMISSION
        )
    ]

    assert len(general) == 11

    assert len(restricted) == 1

    assert (
        restricted[0]["policy_code"]
        == "HR-PERFORMANCE"
    )


def test_document_integrity_and_structure(
    tmp_path,
):

    documents = generate_policy_files(
        tmp_path
    )

    for document in documents:

        path = (
            tmp_path
            / document["source_name"]
        )

        content = path.read_bytes()

        checksum = hashlib.sha256(
            content
        ).hexdigest()

        assert (
            checksum
            == document["content_sha256"]
        )

        text = content.decode("utf-8")

        assert text.startswith("# ")

        assert "\n## " in text

        assert "Fictional Vertex" in text

        assert document["version_number"] == 1


def test_generation_is_idempotent(
    tmp_path,
):

    first = generate_policy_files(
        tmp_path
    )

    second = generate_policy_files(
        tmp_path
    )

    assert first == second

    assert len(
        list(tmp_path.glob("*.md"))
    ) == 12


def test_modified_document_is_not_overwritten(
    tmp_path,
):

    generate_policy_files(
        tmp_path
    )

    document = (
        tmp_path / "hr-wfh.md"
    )

    document.write_text(
        "Modified policy content.",
        encoding="utf-8",
    )

    with pytest.raises(FileExistsError):

        generate_policy_files(
            tmp_path
        )

    assert document.read_text(
        encoding="utf-8"
    ) == "Modified policy content."