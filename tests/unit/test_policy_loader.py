import json

import pytest

from scripts.generate_hr_policies import (
    generate_policy_files,
)

from backend.app.services.policy_loader import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    PolicyLoadError,
    load_manifest,
    parse_policy_sections,
    prepare_policy_documents,
    split_section,
)


@pytest.fixture
def corpus(tmp_path):

    generate_policy_files(
        tmp_path
    )

    return tmp_path


def update_manifest(
    directory,
    operation,
):

    path = directory / "manifest.json"

    manifest = json.loads(
        path.read_text(
            encoding="utf-8"
        )
    )

    operation(manifest)

    path.write_text(
        json.dumps(
            manifest,
            indent=4,
        ),
        encoding="utf-8",
    )


def test_prepare_all_documents(corpus):

    documents = prepare_policy_documents(
        corpus
    )

    assert len(documents) == 12

    total_chunks = sum(
        len(document.chunks)
        for document in documents
    )

    assert total_chunks == 50

    for document in documents:

        indices = [
            chunk.chunk_index
            for chunk in document.chunks
        ]

        assert indices == list(
            range(
                len(document.chunks)
            )
        )

        for chunk in document.chunks:

            assert chunk.content

            assert (
                len(chunk.content)
                <= CHUNK_SIZE
            )

            assert chunk.section_title

            assert chunk.page_number is None


def test_document_integrity_failure(corpus):

    path = corpus / "hr-wfh.md"

    path.write_text(
        "Tampered policy content.",
        encoding="utf-8",
    )

    with pytest.raises(
        PolicyLoadError,
        match="integrity check failed",
    ):

        prepare_policy_documents(
            corpus
        )


def test_missing_document(corpus):

    (
        corpus / "hr-wfh.md"
    ).unlink()

    with pytest.raises(
        PolicyLoadError,
        match="document not found",
    ):

        prepare_policy_documents(
            corpus
        )


def test_manifest_path_traversal(corpus):

    def modify(manifest):

        manifest["documents"][0][
            "source_name"
        ] = "../outside.md"

    update_manifest(
        corpus,
        modify,
    )

    with pytest.raises(PolicyLoadError):

        load_manifest(corpus)


def test_invalid_permission(corpus):

    def modify(manifest):

        manifest["documents"][0][
            "required_permission"
        ] = "policy:read:unknown"

    update_manifest(
        corpus,
        modify,
    )

    with pytest.raises(PolicyLoadError):

        load_manifest(corpus)


def test_duplicate_policy_version(corpus):

    def modify(manifest):

        manifest["documents"].append(
            manifest["documents"][0]
        )

    update_manifest(
        corpus,
        modify,
    )

    with pytest.raises(PolicyLoadError):

        load_manifest(corpus)


def test_document_title_mismatch(corpus):

    def modify(manifest):

        manifest["documents"][0][
            "title"
        ] = "Incorrect Policy Title"

    update_manifest(
        corpus,
        modify,
    )

    with pytest.raises(
        PolicyLoadError,
        match="title does not match",
    ):

        prepare_policy_documents(
            corpus
        )


def test_empty_policy_section():

    content = (
        "# Test Policy\n\n"
        "## Empty Section\n\n"
        "## Valid Section\n\n"
        "Valid policy content."
    )

    with pytest.raises(
        PolicyLoadError,
        match="section cannot be empty",
    ):

        parse_policy_sections(
            document=content,
            expected_title="Test Policy",
        )


def test_duplicate_section_titles():

    content = (
        "# Test Policy\n\n"
        "## Eligibility\n\n"
        "First section.\n\n"
        "## Eligibility\n\n"
        "Second section."
    )

    with pytest.raises(
        PolicyLoadError,
        match="Duplicate policy section",
    ):

        parse_policy_sections(
            document=content,
            expected_title="Test Policy",
        )


def test_long_section_chunking():

    content = "A" * 2600

    chunks = split_section(
        content
    )

    assert len(chunks) > 1

    assert all(
        len(chunk) <= CHUNK_SIZE
        for chunk in chunks
    )

    for previous, current in zip(
        chunks,
        chunks[1:],
    ):

        assert (
            previous[-CHUNK_OVERLAP:]
            == current[:CHUNK_OVERLAP]
        )

    reconstructed = chunks[0]

    for chunk in chunks[1:]:

        reconstructed += (
            chunk[CHUNK_OVERLAP:]
        )

    assert reconstructed == content