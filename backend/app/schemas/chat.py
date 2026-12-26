from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from backend.app.schemas.ai import AgentType

from backend.app.schemas.supervisor import (
    SupervisorStatus,
)


class ChatRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    message: str = Field(
        strict=True,
        min_length=1,
        max_length=4000,
        description="Natural language HR question.",
    )


class ChatResponse(BaseModel):

    status: SupervisorStatus

    answer: str

    selected_agent: AgentType | None = None