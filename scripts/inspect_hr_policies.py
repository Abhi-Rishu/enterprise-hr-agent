from pathlib import Path

from backend.app.services.policy_loader import (
    prepare_policy_documents,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

POLICY_DIRECTORY = (
    PROJECT_ROOT / "data" / "hr_policies"
)


def main():

    print("=" * 70)
    print("WorkforceIQ AI - Policy Ingestion Preparation")
    print("=" * 70)

    documents = prepare_policy_documents(
        POLICY_DIRECTORY
    )

    total_chunks = 0

    general_documents = 0

    restricted_documents = 0

    for document in documents:

        metadata = document.metadata

        chunk_count = len(
            document.chunks
        )

        total_chunks += chunk_count

        if (
            metadata.required_permission
            == "policy:read:general"
        ):

            general_documents += 1

        else:

            restricted_documents += 1

        print(
            f"\n{metadata.policy_code} "
            f"| Version {metadata.version_number}"
        )

        print(
            f"Permission: {metadata.required_permission}"
        )

        print(f"Chunks: {chunk_count}")

        for chunk in document.chunks:

            print(
                f"  - Chunk {chunk.chunk_index}"
                f" | {len(chunk.content)} characters"
            )

    print("\n" + "=" * 70)
    print("DOCUMENT PREPARATION SUMMARY")
    print("=" * 70)

    print(f"Documents: {len(documents)}")
    print(f"General documents: {general_documents}")
    print(f"Restricted documents: {restricted_documents}")
    print(f"Total chunks: {total_chunks}")
    print("Gemini API calls: 0")
    print("Database writes: 0")

    print(
        "\nAll policies prepared successfully."
    )


if __name__ == "__main__":

    main()