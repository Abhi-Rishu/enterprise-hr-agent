from enum import Enum

from pydantic import BaseModel, Field

from backend.app.core.llm_errors import LLMFailure

from backend.app.schemas.ai import AgentType
from backend.app.schemas.agent import AgentResponse


class SupervisorStatus(str, Enum):

    SUCCESS = "success"

    FAILED = "failed"

    LIMIT_REACHED = "limit_reached"

    CLARIFICATION_REQUIRED = "clarification_required"

    UNSUPPORTED = "unsupported"


class SupervisorResponse(BaseModel):

    status: SupervisorStatus

    answer: str

    selected_agent: AgentType | None = None

    agent_response: AgentResponse | None = None

    llm_failure: LLMFailure | None = Field(
        default=None,
        exclude=True,
        repr=False,
    )