from sqlalchemy.orm import Session

from backend.app.core.authorization import (
    AuthorizationDenied,
)

from backend.app.core.config import settings

from backend.app.core.permissions import (
    PermissionCode,
)

from backend.app.repositories.policy_repository import (
    PolicyRepository,
)

from backend.app.schemas.policy import (
    PolicySearchQuery,
    PolicySearchResponse,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)

from backend.app.services.embedding_service import (
    EmbeddingService,
    embedding_service,
)


POLICY_PERMISSIONS = frozenset({

    PermissionCode.POLICY_READ_GENERAL.value,

    PermissionCode.POLICY_READ_RESTRICTED.value,
})


class PolicyRetrievalService:

    def __init__(
        self,
        embeddings: EmbeddingService = embedding_service,
    ):

        self.embeddings = embeddings

    @staticmethod
    def get_allowed_permissions(
        principal: AuthenticatedPrincipal,
    ) -> frozenset[str]:

        allowed = POLICY_PERMISSIONS.intersection(
            principal.permissions
        )

        if not allowed:

            raise AuthorizationDenied(
                "Access denied."
            )

        return allowed

    def search(
        self,
        db: Session,
        principal: AuthenticatedPrincipal,
        filters: PolicySearchQuery,
    ) -> PolicySearchResponse:

        # Authorize before contacting the embedding API.

        allowed_permissions = (
            self.get_allowed_permissions(
                principal
            )
        )

        query_vector = (
            self.embeddings.embed_query(
                filters.query
            )
        )

        matches = PolicyRepository.search(
            db=db,

            query_vector=query_vector,

            embedding_model=(
                self.embeddings.model_key
            ),

            allowed_permissions=(
                allowed_permissions
            ),

            top_k=filters.top_k,

            min_similarity=(
                settings.policy_min_similarity
            ),
        )

        return PolicySearchResponse(
            matches=matches,

            match_count=len(matches),
        )


policy_retrieval_service = (
    PolicyRetrievalService()
)