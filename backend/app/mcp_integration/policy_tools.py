from mcp.server import MCPServer

from backend.app.mcp_integration.executor import (
    execute_read_operation,
)

from backend.app.mcp_integration.schemas import (
    MCPToolResponse,
)

from backend.app.schemas.policy import (
    PolicySearchQuery,
)

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)

from backend.app.services.policy_retrieval_service import (
    policy_retrieval_service,
)


def register_policy_tools(
    server: MCPServer,
    principal: AuthenticatedPrincipal,
) -> None:

    """
    Register read-only HR policy retrieval tools
    bound to a trusted authenticated principal.
    """

    @server.tool()
    def search_hr_policies(
        filters: PolicySearchQuery,
    ) -> MCPToolResponse:

        """
        Search authorized HR policy documents
        using semantic vector retrieval.

        Returns matching policy excerpts,
        source metadata, document versions
        and similarity scores.
        """

        return execute_read_operation(
            lambda db: policy_retrieval_service.search(
                db=db,

                principal=principal,

                filters=filters,
            )
        )