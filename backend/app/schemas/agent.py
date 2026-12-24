
from enum import Enum

from pydantic import BaseModel, Field

from backend.app.schemas.ai import AgentType, TokenUsage


class AgentStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    LIMIT_REACHED = "limit_reached"


class ToolExecution(BaseModel):

    tool_name: str

    success: bool

    error_code: str | None = None


class AgentResponse(BaseModel):

    agent: AgentType

    status: AgentStatus

    answer: str

    tools_used: list[ToolExecution] = Field(
        default_factory=list
    )

    iterations: int = Field(
        default=0,
        ge=0
    )

    usage: TokenUsage = Field(
        default_factory=TokenUsage
    )
