import argparse

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from backend.migration_config import (
    get_migration_url,
)

from backend.app.services.policy_loader import (
    prepare_policy_documents,
)

from backend.app.services.policy_ingestion_service import (
    policy_ingestion_service,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

POLICY_DIRECTORY = (
    PROJECT_ROOT / "data" / "hr_policies"
)


def guard_local_database(url) -> None:

    allowed_addresses = {
        ("db", 5432),
        ("127.0.0.1", 5432),
        ("127.0.0.1", 5433),
        ("localhost", 5432),
        ("localhost", 5433),
    }

    if (
        (url.host, url.port or 5432)
        not in allowed_addresses

        or url.database != "workforceiq"

        or url.username != "workforceiq_admin"
    ):

        raise RuntimeError(
            "Policy ingestion is restricted to the "
            "local WorkforceIQ development database."
        )


def parse_arguments():

    parser = argparse.ArgumentParser(
        description=(
            "Ingest synthetic WorkforceIQ HR policies."
        )
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Generate embeddings and write to PostgreSQL.",
    )

    return parser.parse_args()


def main():

    args = parse_arguments()

    print("=" * 70)
    print("WorkforceIQ AI - HR Policy Ingestion")
    print("=" * 70)

    documents = prepare_policy_documents(
        POLICY_DIRECTORY
    )

    total_chunks = sum(
        len(policy.chunks)
        for policy in documents
    )

    print(f"Prepared documents: {len(documents)}")

    print(f"Prepared chunks: {total_chunks}")

    if not args.apply:

        print("\nDRY RUN COMPLETE")

        print("Database writes: 0")
        print("Gemini API calls: 0")

        print(
            "\nUse --apply to execute ingestion."
        )

        return

    url = get_migration_url()

    guard_local_database(url)

    engine = create_engine(
        url,
        poolclass=NullPool,
    )

    try:

        with Session(engine) as db:

            summary = (
                policy_ingestion_service.ingest(
                    db=db,
                    documents=documents,
                )
            )

        print("\n" + "=" * 70)
        print("INGESTION SUMMARY")
        print("=" * 70)

        print(
            f"Documents inserted: "
            f"{summary.documents_inserted}"
        )

        print(
            f"Documents skipped: "
            f"{summary.documents_skipped}"
        )

        print(
            f"Chunks inserted: "
            f"{summary.chunks_inserted}"
        )

        print(
            f"Chunks skipped: "
            f"{summary.chunks_skipped}"
        )

        print(
            f"Embedding model: "
            f"{summary.embedding_model}"
        )

        print(
            "\nPolicy ingestion completed successfully."
        )

    finally:

        engine.dispose()


if __name__ == "__main__":

    main()