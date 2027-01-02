from langchain_core.tools import BaseTool, tool

from backend.app.agents.context import AgentContext

from backend.app.schemas.policy import (
    PolicySearchQuery,
)

from backend.app.services.policy_retrieval_service import (
    policy_retrieval_service,
)


def build_policy_tools(
    context: AgentContext,
) -> list[BaseTool]:

    """
    Build read-only HR policy tools bound
    to a trusted authenticated context.
    """

    @tool
    def search_hr_policies(
        query: str,
        top_k: int = 5,
    ) -> dict:

        """
        Search relevant authorized HR policy
        documents using semantic vector retrieval.

        Returns policy excerpts, source metadata,
        document versions and similarity scores.
        """

        filters = PolicySearchQuery(
            query=query,
            top_k=top_k,
        )

        result = policy_retrieval_service.search(
            db=context.db,

            principal=context.principal,

            filters=filters,
        )

        return result.model_dump(
            mode="json"
        )

    return [
        search_hr_policies,
    ]