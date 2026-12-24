
from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.app.services.auth_service import (
    AuthenticatedPrincipal,
)


@dataclass(frozen=True, slots=True)
class AgentContext:
    """
    Trusted execution context for AI agents.

    Created by the backend after authentication.
    Never constructed from LLM-generated arguments.
    """

    db: Session
    principal: AuthenticatedPrincipal

    @property
    def employee_id(self) -> int | None:
        return self.principal.employee_id
