from sqlalchemy.orm import Session

from backend.app.repositories.policy_repository import (
    PolicyRepository,
)

from backend.app.schemas.policy import (
    PolicyIngestionSummary,
    PreparedPolicy,
)

from backend.app.services.embedding_service import (
    EmbeddingService,
    embedding_service,
)


class PolicyIngestionError(RuntimeError):

    """Raised when policy ingestion cannot proceed safely."""


class PolicyIngestionService:

    def __init__(
        self,
        embeddings: EmbeddingService = embedding_service,
    ):

        self.embeddings = embeddings

    @staticmethod
    def validate_documents(
        documents: list[PreparedPolicy],
    ) -> None:

        if not documents:

            raise PolicyIngestionError(
                "No policy documents were supplied."
            )

        seen = set()

        for policy in documents:

            identity = (
                policy.metadata.policy_code,
                policy.metadata.version_number,
            )

            if identity in seen:

                raise PolicyIngestionError(
                    "Duplicate policy version supplied."
                )

            seen.add(identity)

            indices = [
                chunk.chunk_index
                for chunk in policy.chunks
            ]

            expected_indices = list(
                range(len(policy.chunks))
            )

            if indices != expected_indices:

                raise PolicyIngestionError(
                    "Invalid policy chunk sequence."
                )

    @staticmethod
    def verify_existing_document(
        db: Session,
        existing,
        policy: PreparedPolicy,
        permission_id: int,
        model_key: str,
    ) -> None:

        metadata = policy.metadata

        expected_locator = (
            "data/hr_policies/"
            f"{metadata.source_name}"
        )

        if (
            existing.content_sha256
            != metadata.content_sha256

            or existing.title != metadata.title

            or existing.source_name
            != metadata.source_name

            or existing.source_locator
            != expected_locator

            or existing.required_permission_id
            != permission_id

            or existing.effective_date
            != metadata.effective_date
        ):

            raise PolicyIngestionError(
                f"Existing policy version conflicts with "
                f"the supplied document: "
                f"{metadata.policy_code}."
            )

        if (
            existing.status != "published"
            or existing.published_at is None
        ):

            raise PolicyIngestionError(
                "Existing policy is not published. "
                "Manual review is required."
            )

        stored_chunks = (
            PolicyRepository.get_document_chunks(
                db=db,
                document_id=existing.id,
                embedding_model=model_key,
            )
        )

        actual = [

            (
                chunk.chunk_index,
                chunk.content,
                chunk.section_title,
                chunk.page_number,
            )

            for chunk in stored_chunks
        ]

        expected = [

            (
                chunk.chunk_index,
                chunk.content,
                chunk.section_title,
                chunk.page_number,
            )

            for chunk in policy.chunks
        ]

        if actual != expected:

            raise PolicyIngestionError(
                "Existing policy embeddings are incomplete "
                "or incompatible with the current model."
            )

    def generate_vectors(
        self,
        documents: list[PreparedPolicy],
    ) -> list[list[float]]:

        embedding_inputs = [

            (
                policy.metadata.title,

                (
                    f"{chunk.section_title}\n"
                    f"{chunk.content}"
                ),
            )

            for policy in documents
            for chunk in policy.chunks
        ]

        if not embedding_inputs:

            return []

        vectors = (
            self.embeddings.embed_documents(
                embedding_inputs
            )
        )

        if len(vectors) != len(embedding_inputs):

            raise PolicyIngestionError(
                "Unexpected number of generated embeddings."
            )

        return [

            EmbeddingService.normalize_vector(vector)

            for vector in vectors
        ]

    def ingest(
        self,
        db: Session,
        documents: list[PreparedPolicy],
    ) -> PolicyIngestionSummary:

        self.validate_documents(documents)

        model_key = self.embeddings.model_key

        documents_inserted = 0
        documents_skipped = 0

        chunks_inserted = 0
        chunks_skipped = 0

        # The service owns the transaction.
        # Supply a fresh Session without an active transaction.

        with db.begin():

            if not PolicyRepository.acquire_ingestion_lock(
                db
            ):

                raise PolicyIngestionError(
                    "Another policy ingestion is running."
                )

            required_codes = {

                policy.metadata.required_permission

                for policy in documents
            }

            permission_ids = (
                PolicyRepository.get_permission_ids(
                    db=db,
                    codes=required_codes,
                )
            )

            if not required_codes.issubset(
                permission_ids
            ):

                raise PolicyIngestionError(
                    "Required policy permissions are missing."
                )

            pending = []

            # Validate all existing documents before
            # generating any new embeddings.

            for policy in documents:

                metadata = policy.metadata

                permission_id = permission_ids[
                    metadata.required_permission
                ]

                existing = (
                    PolicyRepository.get_document(
                        db=db,

                        policy_code=metadata.policy_code,

                        version_number=(
                            metadata.version_number
                        ),
                    )
                )

                if existing is not None:

                    self.verify_existing_document(
                        db=db,
                        existing=existing,
                        policy=policy,
                        permission_id=permission_id,
                        model_key=model_key,
                    )

                    documents_skipped += 1

                    chunks_skipped += len(
                        policy.chunks
                    )

                else:

                    pending.append(policy)

            # Only new documents are sent to Gemini.

            vectors = self.generate_vectors(
                pending
            )

            offset = 0

            for policy in pending:

                chunk_count = len(
                    policy.chunks
                )

                document_vectors = vectors[
                    offset:offset + chunk_count
                ]

                permission_id = permission_ids[
                    policy.metadata.required_permission
                ]

                document = (
                    PolicyRepository.insert_document(
                        db=db,
                        policy=policy,
                        permission_id=permission_id,
                    )
                )

                PolicyRepository.insert_embeddings(
                    db=db,
                    document_id=document.id,
                    policy=policy,
                    vectors=document_vectors,
                    embedding_model=model_key,
                )

                PolicyRepository.publish_document(
                    db=db,
                    document=document,
                )

                offset += chunk_count

                documents_inserted += 1

                chunks_inserted += chunk_count

        return PolicyIngestionSummary(
            documents_inserted=documents_inserted,

            documents_skipped=documents_skipped,

            chunks_inserted=chunks_inserted,

            chunks_skipped=chunks_skipped,

            embedding_model=model_key,
        )


policy_ingestion_service = (
    PolicyIngestionService()
)