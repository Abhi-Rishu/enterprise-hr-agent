
from enum import Enum

from pydantic import BaseModel, Field


class AgentType(str, Enum):
    EMPLOYEE = "employee"
    ATTENDANCE = "attendance"
    PAYROLL = "payroll"
    HR_POLICY = "hr_policy"
    REPORTING = "reporting"
    LEAVE = "leave"
    GENERAL = "general"


class TokenUsage(BaseModel):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class LLMResponse(BaseModel):
    content: str
    model: str
    usage: TokenUsage = Field(
        default_factory=TokenUsage
    )


class IntentClassification(BaseModel):
    agent: AgentType = Field(
        description="The agent best suited to the request."
    )

    intent: str = Field(
        description="A concise description of the user intent."
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Estimated classification confidence."
    )

    requires_clarification: bool = Field(
        default=False
    )

    clarification_question: str | None = None
