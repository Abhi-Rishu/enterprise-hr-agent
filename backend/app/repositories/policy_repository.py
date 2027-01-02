from datetime import datetime, timezone

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.app.models.document import (
    HRDocument,
    DocumentEmbedding,
)
from backend.app.models.role import Permission

from backend.app.schemas.policy import (
    PreparedPolicy,
    PolicySearchHit,
)


INGESTION_LOCK_KEY = 684211201


class PolicyRepository:

    @staticmethod
    def acquire_ingestion_lock(
        db: Session,
    ) -> bool:

        return db.execute(
            text(
                "SELECT pg_try_advisory_xact_lock(:key)"
            ),
            {
                "key": INGESTION_LOCK_KEY,
            },
        ).scalar_one()

    @staticmethod
    def get_permission_ids(
        db: Session,
        codes: set[str],
    ) -> dict[str, int]:

        statement = (
            select(
                Permission.code,
                Permission.id,
            )
            .where(
                Permission.code.in_(codes)
            )
        )

        rows = db.execute(
            statement
        ).all()

        return {
            row.code: row.id
            for row in rows
        }

    @staticmethod
    def get_document(
        db: Session,
        policy_code: str,
        version_number: int,
    ) -> HRDocument | None:

        statement = (
            select(HRDocument)
            .where(
                HRDocument.policy_code == policy_code,
                HRDocument.version_number
                == version_number,
            )
        )

        return db.execute(
            statement
        ).scalar_one_or_none()

    @staticmethod
    def get_document_chunks(
        db: Session,
        document_id: int,
        embedding_model: str,
    ):

        statement = (
            select(
                DocumentEmbedding.chunk_index,
                DocumentEmbedding.content,
                DocumentEmbedding.section_title,
                DocumentEmbedding.page_number,
            )
            .where(
                DocumentEmbedding.document_id
                == document_id,

                DocumentEmbedding.embedding_model
                == embedding_model,
            )
            .order_by(
                DocumentEmbedding.chunk_index
            )
        )

        return db.execute(
            statement
        ).all()

    @staticmethod
    def insert_document(
        db: Session,
        policy: PreparedPolicy,
        permission_id: int,
    ) -> HRDocument:

        metadata = policy.metadata

        document = HRDocument(
            policy_code=metadata.policy_code,
            title=metadata.title,
            version_number=metadata.version_number,
            source_name=metadata.source_name,

            source_locator=(
                "data/hr_policies/"
                f"{metadata.source_name}"
            ),

            content_sha256=metadata.content_sha256,

            required_permission_id=permission_id,

            effective_date=metadata.effective_date,

            status="draft",
            published_at=None,
        )

        db.add(document)

        db.flush()

        return document

    @staticmethod
    def insert_embeddings(
        db: Session,
        document_id: int,
        policy: PreparedPolicy,
        vectors: list[list[float]],
        embedding_model: str,
    ) -> None:

        if len(vectors) != len(policy.chunks):

            raise ValueError(
                "Embedding and chunk counts must match."
            )

        records = [

            DocumentEmbedding(
                document_id=document_id,

                chunk_index=chunk.chunk_index,

                content=chunk.content,

                section_title=chunk.section_title,

                page_number=chunk.page_number,

                embedding_model=embedding_model,

                embedding=vector,
            )

            for chunk, vector in zip(
                policy.chunks,
                vectors,
                strict=True,
            )
        ]

        db.add_all(records)

        db.flush()

    @staticmethod
    def publish_document(
        db: Session,
        document: HRDocument,
    ) -> None:

        document.status = "published"

        document.published_at = (
            datetime.now(timezone.utc)
        )

        db.flush()

    @staticmethod
    def search(
        db: Session,
        query_vector: list[float],
        embedding_model: str,
        allowed_permissions: frozenset[str],
        top_k: int,
        min_similarity: float,
    ) -> list[PolicySearchHit]:

        if not allowed_permissions:

            return []

        # Select current published document versions.
        # This happens independently of user permissions
        # and embedding availability to prevent fallback
        # to an older, less-restricted policy version.

        latest_versions = (
            select(
                HRDocument.id.label("document_id"),

                func.row_number().over(
                    partition_by=HRDocument.policy_code,

                    order_by=(
                        HRDocument.version_number.desc()
                    ),
                ).label("version_rank"),
            )
            .where(
                HRDocument.status == "published",

                HRDocument.published_at.is_not(None),

                HRDocument.published_at <= func.statement_timestamp(),

                HRDocument.effective_date
                <= func.current_date(),
            )
            .subquery()
        )

        distance = (
            DocumentEmbedding.embedding.cosine_distance(
                query_vector
            )
        )

        similarity = (
            1.0 - distance
        ).label("similarity_score")

        statement = (
            select(
                HRDocument.policy_code,
                HRDocument.title,
                HRDocument.version_number,
                HRDocument.effective_date,
                HRDocument.source_name,

                DocumentEmbedding.chunk_index,
                DocumentEmbedding.section_title,
                DocumentEmbedding.page_number,
                DocumentEmbedding.content,

                similarity,
            )
            .select_from(DocumentEmbedding)
            .join(
                HRDocument,

                DocumentEmbedding.document_id
                == HRDocument.id,
            )
            .join(
                latest_versions,

                latest_versions.c.document_id
                == HRDocument.id,
            )
            .join(
                Permission,

                HRDocument.required_permission_id
                == Permission.id,
            )
            .where(
                latest_versions.c.version_rank == 1,

                Permission.code.in_(
                    allowed_permissions
                ),

                DocumentEmbedding.embedding_model
                == embedding_model,

                distance <= (
                    1.0 - min_similarity
                ),
            )
            .order_by(
                distance.asc(),
                DocumentEmbedding.id.asc(),
            )
            .limit(top_k)
        )

        rows = (
            db.execute(statement)
            .mappings()
            .all()
        )

        results = []

        for row in rows:

            values = dict(row)

            values["similarity_score"] = max(
                -1.0,

                min(
                    1.0,
                    float(
                        values["similarity_score"]
                    ),
                ),
            )

            results.append(
                PolicySearchHit(
                    **values
                )
            )

        return results